"""Authorization, immutable baseline, durable claims and budget arithmetic.

Adapted from the Step 3C.2 safeguards without importing or changing that code.
Approval JSON is operator evidence, not cryptographic proof of human identity.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import tempfile

ROOT = Path(__file__).parent
BASELINE = {
    "model": "meituan-longcat/LongCat-Video-Avatar-1.6",
    "revision": "acfc628244201fc53fb6fe8a8903c5bac9bdf68f",
    "source_commit": "58eb336edc5c8c63389838727e40b8c18434e54e",
    "shared_revision": "03b55529b1d1d4045f5fbe14d65c8c6e8116b278",
    "precision": "bf16", "model_type": "avatar-v1.6", "stage": "ai2v",
    "steps": 8, "mix_steps": 4, "mix_alpha": 1.0, "resolution": "720p",
    "native_width": 736, "native_height": 1248, "fps": 25,
    "chunk_frames": 93, "overlap_frames": 13, "segments": 4,
    "workload_frames": 333, "seed": 42, "text_cfg": 1.0, "audio_cfg": 1.0,
    "ref_img_index": 10, "mask_frame_range": 0, "attention": "fa2",
    "quantization": False, "compile_dit": False, "compile_vae": False,
}
RESOURCES = {"gpu": "H200", "gpu_count": 1, "cpu": 4, "ram_gib": 256, "region": None}
RATES = {"gpu": "4.9896", "cpu": "0.141912", "ram": "0.024012"}
PROFILES = {
    "prepare": {"budget": "1.50", "server_s": 3600, "deadline_s": 3570, "command_s": 3450},
    "download": {"budget": "0.50", "server_s": 2700, "deadline_s": 2670, "command_s": 2520},
    "first": {"budget": "10.00", "server_s": 2700, "deadline_s": 2670, "command_s": 2520},
    "recurring": {"budget": "10.00", "server_s": 2700, "deadline_s": 2670, "command_s": 2520},
    "warm20": {"budget": "4.50", "server_s": 1200, "deadline_s": 1170, "command_s": 1080},
}


class Blocked(Exception):
    """Only fixed, nonsensitive codes cross the command-line boundary."""


def sha_file(path: Path) -> str:
    with Path(path).open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        return digest.hexdigest()


def fingerprint(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def amount(value) -> Decimal:
    try:
        if not isinstance(value, str):
            raise ValueError
        number = Decimal(value)
        if not number.is_finite() or number < 0:
            raise ValueError
        return number
    except (ValueError, InvalidOperation, TypeError):
        raise Blocked("INVALID_MONEY") from None


def atomic_json(path: Path, value) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".record-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def relative_path(value: str) -> PurePosixPath:
    p = PurePosixPath(value)
    if not value or "\\" in value or ":" in value or p.is_absolute() or p.as_posix() != value or any(x in {"..", "."} for x in value.split("/")):
        raise Blocked("UNSAFE_PATH")
    return p


def package_digest() -> str:
    selected = []
    for p in sorted(ROOT.rglob("*"), key=lambda p: p.relative_to(ROOT).as_posix()):
        rel = p.relative_to(ROOT)
        if not p.is_file() or any(x in {"__pycache__", "state", "cache", "outputs", "build"} for x in rel.parts):
            continue
        if p.name.endswith(".local.json") or p.suffix == ".pyc":
            continue
        selected.append([rel.as_posix(), sha_file(p)])
    return fingerprint(selected)


def semantic_plan(plan: dict) -> dict:
    """Exclude local machine paths; include asset identities and checksums."""
    data = json.loads(json.dumps(plan))
    data.pop("plan_fingerprint", None)
    data.pop("local", None)
    for asset in data.get("assets", []):
        asset.pop("path", None)
    return data


def plan_fingerprint(plan: dict) -> str:
    return fingerprint(semantic_plan(plan))


def make_plan(phase="first") -> dict:
    if phase not in PROFILES:
        raise Blocked("UNKNOWN_PHASE")
    p = PROFILES[phase]
    plan = {
        "schema": "longcat.step3c4.v1", "phase": phase,
        "baseline": dict(BASELINE), "resources": dict(RESOURCES), "rates": dict(RATES),
        "budget_usd": p["budget"], "server_timeout_s": p["server_s"],
        "deadline_s": p["deadline_s"], "command_timeout_s": p["command_s"],
        "bundle_sha256": package_digest(), "models_manifest_sha256": sha_file(ROOT / "models.json"),
        "operator": {"character_id": None, "identity_revision": None, "prompt": None, "dialogue": None},
        "assets": [], "runtime_receipt": None, "warm_receipt": None,
        "setup": {"app_name": None, "model_volume": None, "output_volume": None, "create_storage": False},
        "delivery": {"crop_approved": False, "width": 702, "height": 1248, "frames": 300},
        "local": {"store": None, "outputs": None},
    }
    plan["plan_fingerprint"] = plan_fingerprint(plan)
    return plan


def authorization_template(plan: dict) -> dict:
    return {"approved": False, "authorization_id": "UNRESOLVED", "phase": plan["phase"],
            "plan_fingerprint": plan_fingerprint(plan), "max_gross_usd": plan["budget_usd"],
            "attempts": 1, "operator_evidence": None}


def check_authorization(plan: dict, auth: dict) -> None:
    if auth.get("approved") is not True or auth.get("attempts") != 1 or not auth.get("operator_evidence"):
        raise Blocked("EXPLICIT_AUTHORIZATION_REQUIRED")
    if not auth.get("authorization_id") or auth["authorization_id"] == "UNRESOLVED":
        raise Blocked("AUTHORIZATION_ID_REQUIRED")
    if auth.get("phase") != plan["phase"] or auth.get("plan_fingerprint") != plan_fingerprint(plan):
        raise Blocked("AUTHORIZATION_MISMATCH")
    if amount(auth.get("max_gross_usd")) < amount(plan["budget_usd"]):
        raise Blocked("BUDGET_NOT_AUTHORIZED")


def validate(plan: dict, *, generation=False, check_bundle=True) -> None:
    phase = plan.get("phase")
    if phase not in PROFILES or plan.get("schema") != "longcat.step3c4.v1":
        raise Blocked("INVALID_PLAN")
    if plan.get("baseline") != BASELINE or plan.get("resources") != RESOURCES or plan.get("rates") != RATES:
        raise Blocked("BASELINE_OR_RESOURCES_CHANGED")
    if plan.get("plan_fingerprint") != plan_fingerprint(plan):
        raise Blocked("PLAN_FINGERPRINT_MISMATCH")
    if check_bundle and plan.get("bundle_sha256") != package_digest():
        raise Blocked("IMPLEMENTATION_CHANGED")
    if plan.get("models_manifest_sha256") != sha_file(ROOT / "models.json"):
        raise Blocked("MODEL_MANIFEST_CHANGED")
    profile = PROFILES[phase]
    for key, expected in [("server_timeout_s", "server_s"), ("deadline_s", "deadline_s"), ("command_timeout_s", "command_s")]:
        value = plan.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0 or value > profile[expected]:
            raise Blocked("INVALID_TIMEOUT")
    if not plan["command_timeout_s"] < plan["deadline_s"] <= plan["server_timeout_s"]:
        raise Blocked("INVALID_TIMEOUT_ORDER")
    budget = amount(plan.get("budget_usd"))
    if budget <= 0 or budget > amount(profile["budget"]):
        raise Blocked("INVALID_BUDGET")
    if phase in {"first", "recurring", "warm20"}:
        worst_compute = (amount(RATES["gpu"]) + 4 * amount(RATES["cpu"]) + 256 * amount(RATES["ram"])) * Decimal(str(plan["server_timeout_s"])) / 3600
        if worst_compute + Decimal("0.10") > budget:
            raise Blocked("BUDGET_INFEASIBLE")
    if not generation:
        return
    if phase not in {"first", "recurring", "warm20"}:
        raise Blocked("WRONG_PHASE")
    receipt = plan.get("runtime_receipt") or {}
    required = ["imports_passed", "models_verified", "commercial_mdx_only", "no_gpu_build"]
    if any(receipt.get(k) is not True for k in required):
        raise Blocked("RUNTIME_NOT_VERIFIED")
    if receipt.get("bundle_sha256") != plan["bundle_sha256"] or receipt.get("models_manifest_sha256") != plan["models_manifest_sha256"]:
        raise Blocked("RECEIPT_MISMATCH")
    if not re.fullmatch(r"[^\s@]+@sha256:[0-9a-f]{64}", receipt.get("image", "")):
        raise Blocked("IMMUTABLE_IMAGE_REQUIRED")
    if not re.fullmatch(r"im-[A-Za-z0-9]+", receipt.get("modal_image_id", "")):
        raise Blocked("PREPARED_MODAL_IMAGE_REQUIRED")
    if not all(receipt.get(k) for k in ["app_name", "model_volume", "output_volume"]):
        raise Blocked("MODAL_SETUP_REQUIRED")
    op = plan.get("operator", {})
    if not all(isinstance(op.get(k), str) and op[k].strip() for k in ["character_id", "identity_revision", "prompt", "dialogue"]):
        raise Blocked("OPERATOR_INPUTS_REQUIRED")
    assets = plan.get("assets", [])
    if sorted(a.get("role") for a in assets) != ["image", "speech"]:
        raise Blocked("IMAGE_AND_SPEECH_REQUIRED")
    for asset in assets:
        if not asset.get("asset_id") or not asset.get("approval_evidence") or not re.fullmatch(r"[0-9a-f]{64}", asset.get("sha256", "")):
            raise Blocked("ASSET_APPROVAL_REQUIRED")
        try:
            if sha_file(Path(asset["path"])) != asset["sha256"]:
                raise Blocked("ASSET_MODIFIED")
        except (OSError, KeyError):
            raise Blocked("ASSET_MISSING") from None
    from .media import check_image, check_speech
    check_image(Path(next(a["path"] for a in assets if a["role"] == "image")))
    check_speech(Path(next(a["path"] for a in assets if a["role"] == "speech")))
    if plan.get("delivery") != {"crop_approved": True, "width": 702, "height": 1248, "frames": 300}:
        raise Blocked("DELIVERY_APPROVAL_REQUIRED")
    if phase == "warm20":
        warm = plan.get("warm_receipt") or {}
        if warm.get("successful") is not True or warm.get("same_runtime") != plan["bundle_sha256"] or not 0 < warm.get("elapsed_s", 0) <= 1000:
            raise Blocked("MEASURED_WARM_RECEIPT_REQUIRED")


def claim(directory: Path, authorization_id: str, digest: str) -> str:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(authorization_id.encode()).hexdigest()
    try:
        fd = os.open(directory / (key + ".claimed"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise Blocked("DUPLICATE_EXECUTION") from None
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump({"state": "CONSUMED", "plan_sha256": digest}, stream)
        stream.flush()
        os.fsync(stream.fileno())
    return key
