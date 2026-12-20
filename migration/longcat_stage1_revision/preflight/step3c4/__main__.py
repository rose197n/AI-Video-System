"""Inspection is the default. Side effects require --execute and an approval file."""
import argparse
import asyncio
from dataclasses import asdict
import json
from pathlib import Path
import sys

from .core import Blocked, ROOT, atomic_json, authorization_template, make_plan, plan_fingerprint, validate


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("inspect")
    sub.add_parser("audit")
    p = sub.add_parser("plan")
    p.add_argument("--phase", choices=["prepare", "download", "first", "recurring", "warm20"], default="first")
    p.add_argument("--output", required=True)
    p = sub.add_parser("validate")
    p.add_argument("--plan", required=True)
    p = sub.add_parser("seal", help="Fingerprint an edited plan; write a new UNAPPROVED authorization template")
    p.add_argument("--plan", required=True)
    p.add_argument("--output", required=True)
    p = sub.add_parser("verify-models")
    p.add_argument("--store", required=True)
    for name in ["build", "download", "generate"]:
        p = sub.add_parser(name)
        p.add_argument("--plan", required=True)
        p.add_argument("--authorization", required=True)
        p.add_argument("--state", default=str(ROOT / "state"))
        p.add_argument("--execute", action="store_true")
        p.add_argument("--store" if name == "download" else "--output", required=True)
    args = parser.parse_args()
    if args.command == "inspect":
        from .core import BASELINE, PROFILES, RESOURCES
        return {"mode": "NO_EXECUTION", "baseline": BASELINE, "resources": RESOURCES,
                "budgets": PROFILES, "authorization": "NOT_SUPPLIED", "readiness": "NO-GO"}
    if args.command == "audit":
        from .audit import audit
        return audit()
    if args.command in {"plan", "seal"}:
        from .models import isolated_directory
        dest = isolated_directory(Path(args.output))
        if dest.exists():
            raise Blocked("REFUSE_PLAN_OVERWRITE")
        plan = make_plan(args.phase) if args.command == "plan" else read(args.plan)
        plan["plan_fingerprint"] = plan_fingerprint(plan)
        validate(plan, generation=args.command == "seal" and plan.get("phase") in {"first", "recurring", "warm20"})
        auth_path = dest.with_name(dest.stem + ".authorization.local.json")
        if auth_path.exists():
            raise Blocked("REFUSE_AUTHORIZATION_OVERWRITE")
        atomic_json(dest, plan)
        atomic_json(auth_path, authorization_template(plan))
        return {"template_written": True, "approved": False, "plan_fingerprint": plan["plan_fingerprint"]}
    if args.command == "validate":
        plan = read(args.plan)
        validate(plan, generation=plan.get("phase") in {"first", "recurring", "warm20"})
        return {"validation": "PASS", "authorization": "NOT_CHECKED", "execution": "NOT_RUN"}
    if args.command == "verify-models":
        from .models import verify, manifest
        return verify(Path(args.store), manifest())
    if not args.execute:
        raise Blocked("EXECUTE_FLAG_AND_APPROVAL_REQUIRED")
    raise Blocked("CANDIDATE_NOT_PROMOTED_NO_CLOUD_EXECUTION")
    plan, auth = read(args.plan), read(args.authorization)
    if args.command == "download":
        from .models import download
        return download(plan, auth, Path(args.store), Path(args.state))
    if args.command == "build":
        from .build import build
        return build(plan, auth, Path(args.state), Path(args.output))
    from .controller import run
    from .modal_backend import ModalBackend
    return asdict(asyncio.run(run(plan, auth, ModalBackend(), Path(args.state), Path(args.output))))


if __name__ == "__main__":
    try:
        print(json.dumps(main(), sort_keys=True))
    except Blocked as error:
        print(json.dumps({"status": "BLOCKED", "code": str(error)}))
        raise SystemExit(2)
    except Exception:
        print(json.dumps({"status": "FAILED", "code": "OPERATION_FAILED_DETAILS_WITHHELD"}))
        raise SystemExit(1)
