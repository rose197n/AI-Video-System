"""Offline integrity/import-closure audit, not a cloud runtime certification."""
import ast
import json
import re
from .core import Blocked, ROOT, sha_file
from .models import manifest


def audit():
    lock = (ROOT / "runtime/requirements.lock").read_text()
    packages = dict(re.findall(r"^([\w.-]+)==([^\s\\]+)", lock, re.M))
    banned = {"diffq", "demucs", "audio-separator", "libsndfile1", "tritonserverclient"}
    if banned & {p.replace("_", "-").lower() for p in packages}:
        raise Blocked("NON_MDX_DEPENDENCY_PRESENT")
    if len(packages) != 91 or not all("--hash=sha256:" in part for part in re.split(r"(?m)^[\w.-]+==", lock)[1:]):
        raise Blocked("DEPENDENCY_LOCK_INVALID")
    inventory = json.loads((ROOT / "runtime/dependency-manifest.json").read_text())
    if {p["name"]: p["version"] for p in inventory["packages"]} != packages:
        raise Blocked("DEPENDENCY_INVENTORY_MISMATCH")
    for p in inventory["packages"]:
        label = json.dumps(p).lower()
        if any(t in label for t in ["noncommercial", "non-commercial"]) or p.get("error"):
            raise Blocked("DEPENDENCY_LICENSE_UNRESOLVED")
        if not any(p.get(k) for k in ["license_expression", "license_classifiers", "license_label", "license_evidence"]):
            raise Blocked("DEPENDENCY_LICENSE_EVIDENCE_MISSING")
    vendor = json.loads((ROOT / "runtime/mdx-vendor.json").read_text())
    for f in vendor["files"]:
        if sha_file(ROOT / "runtime/mdx_only" / f["path"]) != f["sha256"]:
            raise Blocked("MDX_SOURCE_MODIFIED")
    imports = set()
    for p in (ROOT / "runtime/mdx_only").rglob("*.py"):
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imports.update(n.name.split(".")[0] for n in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".")[0])
    if imports & {"diffq", "demucs", "requests", "urllib"}:
        raise Blocked("MDX_IMPORT_CLOSURE_REJECTED")
    value = manifest()
    if len(value["files"]) != 40 or sum(f["bytes"] for f in value["files"]) != 63163395226:
        raise Blocked("MODEL_SELECTION_CHANGED")
    return {"offline_audit": "PASS", "resolved_packages": len(packages), "mdx_vendor_files": len(vendor["files"]),
            "models": len(value["files"]), "model_bytes": 63163395226,
            "excluded_packages": sorted(banned), "heavy_import_probe": "NOT_RUN",
            "cloud_execution": "NOT_RUN"}
