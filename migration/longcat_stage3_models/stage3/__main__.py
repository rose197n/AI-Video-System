import argparse
import json
from . import core as c


def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('validate');r=sub.add_parser('run');r.add_argument('--execute',action='store_true');r.add_argument('--approval',required=True)
    args=p.parse_args();plan=c.read(c.ROOT/'plans/models.json');c.validate(plan)
    if args.command=='validate':return dict(validation='PASS',execution='NOT_RUN',stage2_billing=plan['stage2_billing']['status'],
        stage3_failed_billing=plan['stage3_failed_billing']['status'],
        stage3_corrected_failed_billing=plan['stage3_corrected_failed_billing']['status'],
        stage3_mount_fix_failed_billing=plan['stage3_mount_fix_failed_billing']['status'],
        stage3_readback_failed_billing=plan['stage3_readback_failed_billing']['status'])
    c.require(args.execute,'EXECUTE_FLAG_REQUIRED');auth=c.read(args.approval);c.validate(plan,auth)
    from .backend import Backend
    from .execution import run
    from modal._utils.async_utils import synchronizer
    return synchronizer.create_blocking(run)(plan,auth,Backend())


if __name__=='__main__':
    try:
        value=main();print(json.dumps(value,sort_keys=True,allow_nan=False))
        if value.get('execution') in ['FAILED','TIMED_OUT','CANCELLED'] or value.get('cleanup')=='UNCONFIRMED':raise SystemExit(1)
    except c.Blocked as e:print(json.dumps(dict(status='BLOCKED',code=str(e))));raise SystemExit(2)
    except Exception:print(json.dumps(dict(status='FAILED',code='DETAILS_WITHHELD')));raise SystemExit(1)
