"""Stage 2's deadline/finally control pattern, scoped to CPU file preparation."""
import asyncio
from datetime import datetime
import threading
import time
from . import core as c


def validate_result(value,plan,key):
    c.require(value.get('schema')=='longcat.stage3.models-result.v1' and value.get('plan_fingerprint')==plan['fingerprint'] and
              value.get('claim_key')==key and value.get('image_id')==plan['image_id'] and value.get('manifest_sha256')==plan['manifest_sha256'] and
              value.get('commit_confirmed') is True and str(value.get('task_id','')).startswith('ta-') and
              str(value.get('volume_id','')).startswith('vo-'),'MODEL_RESULT_BINDING_REQUIRED')
    verification=value['verification'];spec=c.read(c.PROJECT/c.MANIFEST)
    c.require(verification.get('verified') is True and verification.get('files')==40 and verification.get('bytes')==plan['bytes'] and
              verification.get('manifest_fingerprint')==c.fp(spec) and
              verification.get('entries')==[{k:f[k] for k in ['destination','sha256','bytes']} for f in spec['files']],
              'EVERY_ORIGINAL_MODEL_FILE_MUST_VERIFY')


async def run(plan,auth,backend):
    c.validate(plan,auth);key,expiry=c.claim(plan,auth)
    directory=c.owned(c.ROOT/'outputs'/key);directory.mkdir(parents=True,exist_ok=False)
    c.atomic(directory/'plan.json',plan);c.atomic(directory/'authorization.local.json',auth)
    loop,task=asyncio.get_running_loop(),asyncio.current_task();active=threading.Event();active.set();expired=threading.Event()
    end=min(expiry,time.time()+plan['profile']['deadline_s'])
    def cancel():
        if active.is_set():expired.set();loop.call_soon_threadsafe(lambda:task.cancel() if active.is_set() else None)
    timer=threading.Timer(max(0,end-time.time()),cancel);timer.daemon=True;timer.start();started=time.monotonic()
    result=dict(execution='FAILED',models='NOT_VERIFIED',cleanup='UNCONFIRMED',billing='UNVERIFIED',
                invoice_settlement='UNVERIFIED',progression='BLOCKED',production_approval='UNREVIEWED')
    value=None
    try:
        await backend.start(plan,key,end);c.atomic(directory/'resource.json',backend.identity())
        value=await backend.work(plan,key,end)
        c.require(not expired.is_set() and time.time()<end,'LATE_MODEL_RESULT_REJECTED')
        c.atomic(directory/'remote-result.json',value);validate_result(value,plan,key)
        result.update(execution='COMPLETED',models='VERIFIED')
    except asyncio.CancelledError:result['execution']='TIMED_OUT' if expired.is_set() else 'CANCELLED'
    except Exception:result['execution']='TIMED_OUT' if expired.is_set() else 'FAILED'
    finally:
        active.clear();timer.cancel();stopped=False
        try:await asyncio.wait_for(backend.stop(),plan['profile']['cleanup_s']);stopped=True
        except (Exception,asyncio.CancelledError):pass
        try:
            if await asyncio.wait_for(backend.status(),plan['profile']['status_s'])=='STOPPED' and stopped:result['cleanup']='CONFIRMED'
        except (Exception,asyncio.CancelledError):pass
        try:c.atomic(directory/'resource.json',backend.identity())
        except Exception:pass
        if result['models']=='VERIFIED' and result['cleanup']=='CONFIRMED':
            c.atomic(directory/'models-ready.json',{**value,'stage':'MODEL_FILES_ONLY','production_approval':'UNREVIEWED'})
        try:
            bill=await asyncio.wait_for(backend.billing(),plan['profile']['billing_s']);c.atomic(directory/'billing.json',bill)
            result['billing']='PENDING_CLOSED_HOUR_RECONCILIATION'
        except (Exception,asyncio.CancelledError):pass
        result['elapsed_s']=round(time.monotonic()-started,6);c.atomic(directory/'result.json',result)
    return result
