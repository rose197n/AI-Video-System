"""Prepare locally, then run at most once with explicit Stage 5 authorization."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import threading
import time

from . import core as c


def owned(path):
    path=Path(path)
    c.require(not any(p.is_symlink() for p in (path,*path.parents)),'UNSAFE_STAGE5_STATE_PATH')
    c.require(c.ROOT in path.resolve().parents,'UNSAFE_STAGE5_STATE_PATH')
    return path


async def execute(plan, paths, auth):
    from .backend import Backend
    from stage4.process import DiagnosticChildError, _sanitize

    key,expiry=c.validate_authorization(plan,auth)
    claim=owned(c.ROOT/'state'/(key+'.claimed'))
    c.require(not any(c.PROJECT.rglob(claim.name)),'AUTHORIZATION_ALREADY_CONSUMED')
    claim.parent.mkdir(exist_ok=True)
    try:
        with claim.open('x',encoding='utf8') as record:
            record.write(plan['fingerprint'])
            record.flush()
            os.fsync(record.fileno())
    except FileExistsError:
        raise c.Blocked('AUTHORIZATION_ALREADY_CONSUMED') from None
    directory=owned(c.ROOT/'outputs'/key)
    directory.mkdir(parents=True,exist_ok=False)
    c.atomic(directory/'plan.json',plan)
    c.atomic(directory/'authorization.local.json',auth)
    backend=Backend(paths,directory)
    p=plan['profile']
    end=min(expiry,time.time()+p['deadline_s'])
    timer=threading.Timer(max(0,end-time.time()),lambda:loop.call_soon_threadsafe(cancel))
    loop=asyncio.get_running_loop()
    task=asyncio.current_task()
    expired=False
    active=True
    def cancel():
        nonlocal expired
        if active:
            expired=True
            task.cancel()
    timer.daemon=True
    started=time.monotonic()
    timer.start()
    result=dict(execution='FAILED',video='NOT_VERIFIED',termination='UNCONFIRMED',
                billing='UNVERIFIED',production_approval='UNREVIEWED')
    try:
        await backend.start(plan,key,end)
        c.atomic(directory/'resource.json',backend.identity())
        await backend.work(plan,key,end)
        c.require(time.time()<end,'LATE_VIDEO_OUTPUT')
        result.update(execution='COMPLETED',video='RETRIEVED_AND_VALIDATED')
    except asyncio.CancelledError:
        result['execution']='TIMED_OUT' if expired else 'CANCELLED'
    except Exception as exc:
        detail=_sanitize(str(exc)) if isinstance(exc,(c.Blocked,DiagnosticChildError)) else type(exc).__name__
        c.atomic(directory/'failure.json',dict(error=type(exc).__name__,detail=detail))
    finally:
        active=False
        timer.cancel()
        try:
            await asyncio.wait_for(backend.stop(),p['cleanup_s'])
            result['stop_request']='RETURNED'
        except (Exception,asyncio.CancelledError):
            result['stop_request']='UNCONFIRMED'
        try:
            if await asyncio.wait_for(backend.status(),p['status_s'])=='STOPPED':
                result['termination']='CONFIRMED'
        except (Exception,asyncio.CancelledError):
            pass
        c.atomic(directory/'resource.json',backend.identity())
        if backend.identity()['app_id']:
            try:
                billing=await asyncio.wait_for(backend.billing(),p['billing_s'])
                c.atomic(directory/'billing.json',billing)
                result['billing']='PENDING_CLOSED_HOUR_RECONCILIATION'
            except (Exception,asyncio.CancelledError):
                pass
        result['elapsed_seconds']=round(time.monotonic()-started,6)
        c.atomic(directory/'result.json',result)
    return result


def main():
    parser=argparse.ArgumentParser()
    subs=parser.add_subparsers(dest='cmd',required=True)
    subs.add_parser('review')
    prepare=subs.add_parser('prepare')
    prepare.add_argument('--inputs',required=True)
    run=subs.add_parser('run')
    run.add_argument('--inputs',required=True)
    run.add_argument('--approval',required=True)
    run.add_argument('--execute',action='store_true')
    args=parser.parse_args()
    plan,paths=c.make_plan(getattr(args,'inputs',None))
    if args.cmd=='review':
        return plan
    if args.cmd=='prepare':
        path=owned(c.ROOT/'plans'/'first.local.json')
        path.parent.mkdir(exist_ok=True)
        c.atomic(path,plan)
        auth=owned(c.ROOT/'plans'/'first.approval.request.local.json')
        c.atomic(auth,c.pending(plan))
        return dict(fingerprint=plan['fingerprint'],plan=str(path),approval_request=str(auth),approved=False)
    c.require(args.execute,'EXECUTE_FLAG_REQUIRED')
    c.require(plan==c.read(c.ROOT/'plans/first.local.json'),'INPUT_OR_PLAN_CHANGED')
    auth=c.read(args.approval)
    c.validate_authorization(plan,auth)
    request=c.read(c.ROOT/'plans/first.approval.request.local.json')
    c.require(auth['authorization_id']==request['authorization_id'] and auth['fingerprint']==request['fingerprint'],
              'SEALED_STAGE5_REQUEST_REQUIRED')
    from modal._utils.async_utils import synchronizer
    return synchronizer.create_blocking(execute)(plan,paths,auth)


if __name__=='__main__':
    try:
        value=main()
        print(json.dumps(value,indent=2,sort_keys=True,allow_nan=False))
        if value.get('execution') and (value['execution']!='COMPLETED' or value['termination']!='CONFIRMED'):
            raise SystemExit(1)
    except c.Blocked as exc:
        print(json.dumps(dict(status='BLOCKED',reason=str(exc))))
        raise SystemExit(2) from None
