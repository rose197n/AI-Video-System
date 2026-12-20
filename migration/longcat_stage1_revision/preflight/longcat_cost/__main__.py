"""Stage 1 execution available only after separate, matching fresh approval."""
import argparse
import asyncio
import json
from pathlib import Path
from .config import ROOT,Blocked,validate

def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))

def main():
    p=argparse.ArgumentParser(description='CPU image preparation only; approval required')
    sub=p.add_subparsers(dest='command',required=True)
    a=sub.add_parser('validate');a.add_argument('--plan',required=True)
    a=sub.add_parser('authorization-check');a.add_argument('--plan',required=True);a.add_argument('--authorization',required=True)
    a=sub.add_parser('run');a.add_argument('--plan',required=True);a.add_argument('--authorization',required=True)
    a.add_argument('--execute',action='store_true');a.add_argument('--state',default=str(ROOT/'state'));a.add_argument('--output',default=str(ROOT/'outputs'))
    args=p.parse_args();plan=read(args.plan)
    if args.command=='validate':validate(plan);return dict(validation='PASS',execution='NOT_RUN',scope='CPU_IMAGE_STAGE1_ONLY')
    auth=read(args.authorization);validate(plan,auth)
    if args.command=='authorization-check':return dict(authorization='VALID',execution='NOT_RUN')
    if not args.execute:raise Blocked('EXECUTE_FLAG_REQUIRED')
    from .backend import Backend
    from .execution import run
    return asyncio.run(run(plan,auth,Backend(auth['workspace']),Path(args.state),Path(args.output)))

if __name__=='__main__':
    try:
        value=main();print(json.dumps(value,sort_keys=True))
        if value.get('execution') in ['FAILED','TIMED_OUT','CANCELLED'] or (value.get('execution')=='COMPLETED' and (value.get('cleanup')!='CONFIRMED' or value.get('outputs')!='VERIFIED')):raise SystemExit(1)
    except Blocked as error:
        print(json.dumps(dict(status='BLOCKED',code=str(error))));raise SystemExit(2)
    except Exception:
        print(json.dumps(dict(status='FAILED',code='DETAILS_WITHHELD')));raise SystemExit(1)
