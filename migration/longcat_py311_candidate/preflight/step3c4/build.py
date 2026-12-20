"""Authorization-gated local CPU Docker build; no automatic cloud builds."""
import json
from pathlib import Path
import subprocess

from .core import Blocked, ROOT, atomic_json, check_authorization, claim, validate
from .models import isolated_directory


def build(plan, auth, ledger, output):
    validate(plan)
    if plan["phase"] != "prepare":
        raise Blocked("PHASE_A_PREPARE_REQUIRED")
    check_authorization(plan, auth)
    output, ledger = isolated_directory(output), isolated_directory(ledger)
    key = claim(ledger, auth["authorization_id"], plan["plan_fingerprint"])
    output.mkdir(parents=True, exist_ok=True)
    tag = "longcat-step3c4:" + key[:16]
    with (output / (key + ".build.log")).open("xb") as log:
        subprocess.run(["docker", "build", "--platform", "linux/amd64", "-f", "runtime/Dockerfile",
                        "-t", tag, "."], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                       timeout=plan["command_timeout_s"], check=True)
    probe = subprocess.run(["docker", "run", "--rm", "--network=none", "--entrypoint", "cat", tag,
                            "/opt/step3c4/runtime-imports.json"], capture_output=True,
                           timeout=60, check=True, text=True)
    result = json.loads(probe.stdout)
    if result.get("imports_passed") is not True or result.get("no_gpu_build") is not True:
        raise Blocked("BUILD_PROBE_FAILED")
    identity = subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}}", tag],
                              capture_output=True, text=True, timeout=30, check=True).stdout.strip()
    result.update({"local_image_id": identity, "tag": tag, "bundle_sha256": plan["bundle_sha256"],
                   "registry_image": "UNRESOLVED", "production_approval": "UNREVIEWED"})
    atomic_json(output / (key + ".build-ready.json"), result)
    return result
