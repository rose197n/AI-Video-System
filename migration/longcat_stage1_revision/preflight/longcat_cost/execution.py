"""One authorized ephemeral Function call; injectable entirely local test backend."""
import asyncio
from copy import deepcopy
from pathlib import Path
from datetime import datetime
import threading
import time

from .config import ROOT,Blocked,validate
from preflight.step3c4.core import atomic_json,claim

def attempt_expiry(plan,auth,now):
    approved_until=datetime.fromisoformat(auth['expires_at_utc'].replace('Z','+00:00')).timestamp()
    return min(now+plan['profile']['deadline'],approved_until)


def owned(path):
    p=Path(path).resolve()
    for base in [ROOT/'state',ROOT/'outputs']:
        if base.is_symlink():raise Blocked('SYMLINK_LEDGER_REJECTED')
        if p==base.resolve() or base.resolve() in p.parents:
            if any(x.is_symlink() for x in [Path(path),*Path(path).parents]):raise Blocked('SYMLINK_LEDGER_REJECTED')
            return p
    raise Blocked('STAGE1_OWNED_PATH_REQUIRED')


async def run(plan,auth,backend,state,output):
    plan,auth=deepcopy(plan),deepcopy(auth)
    validate(plan,auth)
    state,output=owned(state),owned(output)
    key=claim(state,auth['authorization_id'],plan['fingerprint'])
    directory=output/key
    directory.mkdir(parents=True,exist_ok=False)
    atomic_json(directory/'plan.local.json',plan)
    atomic_json(directory/'attempt.json',dict(key=key,phase=plan['phase'],fingerprint=plan['fingerprint']))
    atomic_json(directory/'authorization-evidence.local.json',auth)
    loop,task=asyncio.get_running_loop(),asyncio.current_task()
    active,expired=threading.Event(),threading.Event()
    active.set()
    def expire():
        if active.is_set():
            expired.set()
            loop.call_soon_threadsafe(lambda: task.cancel() if active.is_set() else None)
    absolute_expiry=attempt_expiry(plan,auth,time.time())
    timer=threading.Timer(max(0,absolute_expiry-time.time()),expire)
    timer.daemon=True
    start=time.monotonic()
    timer.start()
    result=dict(execution='FAILED',cleanup='UNCONFIRMED',resource='UNKNOWN',outputs='NOT_RETRIEVED',
                actual_cost_usd=None,billing='UNKNOWN',production_approval='UNREVIEWED')
    try:
        if time.time()>=absolute_expiry:raise Blocked('ATTEMPT_APPROVAL_EXPIRED')
        await backend.start(plan,key,directory,absolute_expiry)
        atomic_json(directory/'resource.json',backend.identity())
        value=await backend.work()
        if expired.is_set() or time.time()>=absolute_expiry:
            result['execution']='TIMED_OUT'
        else:
            result['execution']='COMPLETED'
            atomic_json(directory/'remote-result.json',value)
    except asyncio.CancelledError:
        result['execution']='TIMED_OUT' if expired.is_set() else 'CANCELLED'
    except Exception:
        result['execution']='FAILED'
    finally:
        active.clear()
        timer.cancel()
        stopped=False
        try:
            await asyncio.wait_for(backend.stop(),plan['controls']['cleanup_timeout_s'])
            stopped=True
        except (Exception,asyncio.CancelledError):pass
        try:
            resource=await asyncio.wait_for(backend.status(),plan['controls']['status_timeout_s'])
            result['resource']=resource
            if stopped and resource=='STOPPED':result['cleanup']='CONFIRMED'
        except (Exception,asyncio.CancelledError):pass
        try:atomic_json(directory/'resource.json',backend.identity())
        except Exception:pass
        if result['execution']=='COMPLETED' and result['cleanup']=='CONFIRMED':
            try:
                await asyncio.wait_for(backend.finish(directory),10)
                result['outputs']='VERIFIED'
            except (Exception,asyncio.CancelledError):result['outputs']='FAILED'
        try:
            billing=await asyncio.wait_for(backend.billing(),plan['controls']['billing_timeout_s'])
            atomic_json(directory/'billing.json',billing)
            result['billing']='PENDING_RECONCILIATION'
        except (Exception,asyncio.CancelledError):pass
        result['elapsed_s']=round(time.monotonic()-start,6)
        atomic_json(directory/'result.json',result)
    return result
