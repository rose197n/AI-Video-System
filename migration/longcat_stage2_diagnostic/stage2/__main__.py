"""Default commands are offline. Only run --execute can construct a future SDK backend."""
import argparse
import json
from . import core as c


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('review')
    sub.add_parser('validate')
    a = sub.add_parser('accept-recovery'); a.add_argument('--approval', required=True)
    a = sub.add_parser('run'); a.add_argument('--approval', required=True); a.add_argument('--recovery', required=True); a.add_argument('--execute', action='store_true')
    args = p.parse_args()
    if args.command == 'review': return c.review()
    contract, plan = c.read(c.ROOT/'plans/recovery.json'), c.read(c.ROOT/'plans/stage2.json')
    c.require(contract == c.recovery_contract() and plan == c.make_plan(), 'SEALED_INPUT_OR_ADAPTER_CHANGED')
    if args.command == 'validate': return dict(validation='PASS', execution='NOT_RUN', recovery_accepted=False)
    if args.command == 'accept-recovery':
        receipt = c.accept_recovery(contract, c.read(args.approval))
        return dict(status=receipt['status'], fingerprint=receipt['fingerprint'], cloud_calls=0)
    c.require(args.execute, 'EXECUTE_FLAG_REQUIRED')
    auth, receipt = c.read(args.approval), c.read(args.recovery)
    c.validate_run(plan, auth, receipt)
    from .backend import Backend
    from .execution import run
    from modal._utils.async_utils import synchronizer
    # Raw SDK clients and synchronized App/Function APIs must share one loop.
    return synchronizer.create_blocking(run)(plan, auth, receipt, Backend())


if __name__ == '__main__':
    try:
        value = main(); print(json.dumps(value, sort_keys=True, allow_nan=False))
        if value.get('execution') in ['FAILED', 'TIMED_OUT', 'CANCELLED'] or (value.get('execution') == 'COMPLETED' and value.get('cleanup') != 'CONFIRMED'):
            raise SystemExit(1)
    except c.Blocked as e:
        print(json.dumps(dict(status='BLOCKED', code=str(e)))); raise SystemExit(2)
    except Exception:
        print(json.dumps(dict(status='FAILED', code='DETAILS_WITHHELD'))); raise SystemExit(1)
