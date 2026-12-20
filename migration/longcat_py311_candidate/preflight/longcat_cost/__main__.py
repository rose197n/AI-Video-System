import argparse
import asyncio
import json
from pathlib import Path

from .config import ROOT,Blocked,auth_template,economics,fingerprint,make_plan,validate
from .execution import owned,run
from preflight.step3c4.core import atomic_json


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def main():
    p=argparse.ArgumentParser(description='Nonexecuting cost preflight by default')
    sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('economics')
    a=sub.add_parser('plan');a.add_argument('--phase',choices=['image','models','first'],default='image');a.add_argument('--output',required=True)
    a=sub.add_parser('seal');a.add_argument('--plan',required=True);a.add_argument('--output',required=True)
    a=sub.add_parser('validate');a.add_argument('--plan',required=True)
    a=sub.add_parser('run');a.add_argument('--plan',required=True);a.add_argument('--authorization',required=True)
    a.add_argument('--execute',action='store_true');a.add_argument('--state',default=str(ROOT/'state'))
    a.add_argument('--output',default=str(ROOT/'outputs'))
    args=p.parse_args()
    if args.command=='economics':return economics()
    if args.command in {'plan','seal'}:
        target=owned(args.output)
        authpath=target.with_name(target.stem+'.authorization.local.json')
        if target.exists() or authpath.exists():raise Blocked('REFUSE_OVERWRITE')
        plan=make_plan(args.phase) if args.command=='plan' else read(args.plan)
        plan['fingerprint']=fingerprint(plan)
        if args.command=='seal':validate(plan)
        atomic_json(target,plan);atomic_json(authpath,auth_template(plan))
        return dict(written=True,approved=False,fingerprint=plan['fingerprint'])
    if args.command=='validate':
        validate(read(args.plan));return dict(validation='PASS',execution='NOT_RUN')
    if not args.execute:raise Blocked('EXECUTE_FLAG_REQUIRED')
    raise Blocked('CANDIDATE_NOT_PROMOTED_NO_CLOUD_EXECUTION')
    from .backend import Backend
    return asyncio.run(run(read(args.plan),read(args.authorization),Backend(),Path(args.state),Path(args.output)))


if __name__=='__main__':
    try:print(json.dumps(main(),sort_keys=True))
    except Blocked as error:
        print(json.dumps(dict(status='BLOCKED',code=str(error))));raise SystemExit(2)
    except Exception:
        print(json.dumps(dict(status='FAILED',code='DETAILS_WITHHELD')));raise SystemExit(1)
