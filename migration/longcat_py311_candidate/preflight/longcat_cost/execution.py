"""One authorized ephemeral Function call; injectable entirely local test backend."""
import asyncio
from copy import deepcopy
from pathlib import Path
import threading
import time

from .config import ROOT,Blocked,validate
from preflight.step3c4.core import atomic_json,claim


def owned(path):
    p=Path(path).resolve()
    project=ROOT.parents[1].resolve()
    if (p==project or project in p.parents) and not any(
        p==a.resolve() or a.resolve() in p.parents for a in [ROOT/'state',ROOT/'outputs']):
        raise Blocked('LOCKED_PATH_REJECTED')
    return p


async def run(plan,auth,backend,state,output):
    plan,auth=deepcopy(plan),deepcopy(auth)
    validate(plan,auth)
    state,output=owned(state),owned(output)
    key=claim(state,auth['authorization_id'],plan['fingerprint'])
    directory=output/key
    directory.mkdir(parents=True,exist_ok=False)
    atomic_json(directory/'plan.local.json',plan)
    atomic_json(directory/'attempt.json',dict(key=key,phase=plan['phase'],fingerprint=plan['fingerprint']))
    loop,task=asyncio.get_running_loop(),asyncio.current_task()
    active,expired=threading.Event(),threading.Event()
    active.set()
    def expire():
        if active.is_set():
            expired.set()
            loop.call_soon_threadsafe(lambda: task.cancel() if active.is_set() else None)
    timer=threading.Timer(plan['profile']['deadline'],expire)
    timer.daemon=True
    start=time.monotonic()
    timer.start()
    result=dict(execution='FAILED',cleanup='UNCONFIRMED',resource='UNKNOWN',outputs='NOT_RETRIEVED',
                actual_cost_usd=None,billing='UNKNOWN',production_approval='UNREVIEWED')
    try:
        await backend.start(plan,key,directory,time.time()+plan['profile']['deadline'])
        atomic_json(directory/'resource.json',backend.identity())
        value=await backend.work()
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
            await asyncio.wait_for(backend.stop(),20)
            stopped=True
        except (Exception,asyncio.CancelledError):pass
        try:
            resource=await asyncio.wait_for(backend.status(),20)
            result['resource']=resource
            if stopped and resource=='STOPPED':result['cleanup']='CONFIRMED'
        except (Exception,asyncio.CancelledError):pass
        try:atomic_json(directory/'resource.json',backend.identity())
        except Exception:pass
        if result['execution']=='COMPLETED' and result['cleanup']=='CONFIRMED':
            try:
                await asyncio.wait_for(backend.finish(directory),120)
                result['outputs']='VERIFIED'
            except (Exception,asyncio.CancelledError):result['outputs']='FAILED'
        try:
            billing=await asyncio.wait_for(backend.billing(),20)
            atomic_json(directory/'billing.json',billing)
            result['billing']='PENDING_RECONCILIATION'
        except (Exception,asyncio.CancelledError):pass
        result['elapsed_s']=round(time.monotonic()-start,6)
        atomic_json(directory/'result.json',result)
    return result
