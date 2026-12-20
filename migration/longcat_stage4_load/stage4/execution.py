"""Single claimed attempt; independent deadline and inherited cleanup controls."""
import asyncio
from datetime import datetime
import threading
import time
from . import core as c


def validate_result(value,plan,key):
    c.require(value.get('schema')=='longcat.stage4.load-result.v1' and
        value.get('plan_fingerprint')==plan['fingerprint'] and value.get('claim_key')==key and
        value.get('image_id')==plan['image_id'] and value.get('volume_id')==c.VOLUME_ID and
        str(value.get('task_id','')).startswith('ta-'),'LOAD_RESULT_BINDING_REQUIRED')
    load=value.get('load',{})
    expected=dict(schema='longcat.models.v1',verified=True,files=40,bytes=plan['bytes'],
                  manifest_fingerprint=plan['manifest_fingerprint'])
    c.require(load.get('verification')==expected and load.get('loaded') is True and
        load.get('quality_checks') is True and load.get('generation_executed') is False and
        load.get('gpu_count')==1 and 'H200' in load.get('gpu_name','') and
        load.get('baseline')==plan['baseline'],'LOAD_QUALITY_OR_INTEGRITY_FAILED')
    c.require(load.get('vram_free_bytes',0)>=10*1024**3,'POST_LOAD_MARGIN_BELOW_10_GIB')
    c.require(set(load.get('component_seconds',{}))=={'tokenizer','text_encoder','vae','scheduler','dit','loras','audio_encoder','audio_feature_extractor','mdx','pipeline'},'LOAD_TIMINGS_REQUIRED')


async def run(plan,auth,backend):
    c.validate(plan,auth);key,expiry=c.claim(plan,auth)
    directory=c.owned(c.ROOT/'outputs'/key);directory.mkdir(parents=True,exist_ok=False)
    c.atomic(directory/'plan.json',plan);c.atomic(directory/'authorization.local.json',auth)
    loop,task=asyncio.get_running_loop(),asyncio.current_task();active=threading.Event();active.set();expired=threading.Event()
    end=min(expiry,time.time()+plan['profile']['deadline_s'])
    def cancel():
        if active.is_set():expired.set();loop.call_soon_threadsafe(lambda:task.cancel() if active.is_set() else None)
    timer=threading.Timer(max(0,end-time.time()),cancel);timer.daemon=True;timer.start();started=time.monotonic()
    result=dict(execution='FAILED',model_load='NOT_VERIFIED',cleanup='UNCONFIRMED',billing='UNVERIFIED',
                invoice_settlement='UNVERIFIED',progression='BLOCKED',production_approval='UNREVIEWED')
    value=None
    try:
        await backend.start(plan,key,end);c.atomic(directory/'resource.json',backend.identity())
        value=await backend.work(plan,key,end)
        c.require(not expired.is_set() and time.time()<end,'LATE_MODEL_RESULT_REJECTED')
        c.atomic(directory/'remote-result.json',value);validate_result(value,plan,key)
        result.update(execution='COMPLETED',model_load='PASS')
    except asyncio.CancelledError:result['execution']='TIMED_OUT' if expired.is_set() else 'CANCELLED'
    except Exception as exc:
        result['execution']='TIMED_OUT' if expired.is_set() else 'FAILED'
        from .process import _sanitize
        c.atomic(directory/'failure.json',dict(type=type(exc).__name__,summary=_sanitize(str(exc))))
    finally:
        active.clear();timer.cancel();stopped=False
        try:await asyncio.wait_for(backend.stop(),plan['profile']['cleanup_s']);stopped=True
        except (Exception,asyncio.CancelledError):pass
        try:
            if await asyncio.wait_for(backend.status(),plan['profile']['status_s'])=='STOPPED' and stopped:result['cleanup']='CONFIRMED'
        except (Exception,asyncio.CancelledError):pass
        try:c.atomic(directory/'resource.json',backend.identity())
        except Exception:pass
        if result['model_load']=='PASS' and result['cleanup']=='CONFIRMED':
            c.atomic(directory/'model-load-ready.json',{**value,'stage':'MODEL_LOAD_ONLY','production_approval':'UNREVIEWED'})
        try:
            bill=await asyncio.wait_for(backend.billing(),plan['profile']['billing_s']);c.atomic(directory/'billing.json',bill)
            result['billing']='PENDING_CLOSED_HOUR_RECONCILIATION'
        except (Exception,asyncio.CancelledError):pass
        result['elapsed_s']=round(time.monotonic()-started,6);c.atomic(directory/'result.json',result)
    return result
