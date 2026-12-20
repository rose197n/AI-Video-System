"""JSON-in/JSON-out operator CLI. No default approvals or generation."""

import argparse
import json
from pathlib import Path
import sqlite3
import sys

from .store import Library, MemoryError

COMMANDS = {
    "register-character": "register_character", "revise-identity": "revise_identity",
    "import-reference": "import_reference", "approve-reference": "approve_reference",
    "import-scene": "import_scene", "approve-scene": "approve_scene",
    "import-generation": "import_generation", "review-generation": "review_generation",
    "import-motion": "import_motion", "approve-motion": "approve_motion",
    "register-issue": "register_issue", "prepare-shot": "prepare_shot",
}
KINDS = ("character", "identity", "reference", "scene", "generation", "recipe", "review",
         "motion", "approval", "shot", "issue_type")


def reject_constant(value):
    raise MemoryError(f"Invalid JSON constant: {value}")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise MemoryError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", default="library", help="Local library directory (default: ./library)")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in COMMANDS:
        p = sub.add_parser(command)
        p.add_argument("--data", required=True, help="UTF-8 JSON file; '-' reads stdin")
    for command in ("get", "show-generation", "asset-path"):
        p = sub.add_parser(command)
        p.add_argument("id")
    p = sub.add_parser("list")
    p.add_argument("kind", choices=KINDS)
    p = sub.add_parser("approved")
    p.add_argument("kind", choices=("reference", "scene", "recipe", "motion"))
    p.add_argument("--character-id")
    p.add_argument("--identity-revision")
    p.add_argument("--role")
    sub.add_parser("issues")
    sub.add_parser("check")
    args = parser.parse_args(argv)
    try:
        with Library(args.library) as library:
            if args.command in COMMANDS:
                raw = sys.stdin.read() if args.data == "-" else Path(args.data).read_text(encoding="utf-8-sig")
                data = json.loads(raw, parse_constant=reject_constant, object_pairs_hook=unique_object)
                output = getattr(library, COMMANDS[args.command])(data)
            elif args.command == "get":
                output = library.get(args.id)
            elif args.command == "show-generation":
                output = library.retrieve_generation(args.id)
            elif args.command == "asset-path":
                record = library.get(args.id)
                if "asset" not in record:
                    raise MemoryError("Record has no direct media asset")
                output = {"id": args.id, "path": str(library.verify_blob(record["asset"])), "asset": record["asset"]}
            elif args.command == "list":
                output = library.list(args.kind)
            elif args.command == "approved":
                output = library.approved(args.kind, args.character_id, args.identity_revision, args.role)
            elif args.command == "issues":
                output = library.issue_catalog()
            else:
                output = library.check()
            print(json.dumps(output, indent=2, ensure_ascii=False, allow_nan=False))
            return 1 if args.command == "check" and not output["ok"] else 0
    except (MemoryError, OSError, sqlite3.Error, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
