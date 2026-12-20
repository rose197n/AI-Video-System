"""One isolated, authorization-gated Kandinsky S2V 1.0 Pro Distilled experiment.

Local read-only commands:
    python -B -X utf8 experiment.py plan
    python -B -X utf8 experiment.py preflight

The only command that creates remote resources or spends Modal credits:
    python -B -X utf8 experiment.py run --authorization path/to/approved.json

Windows requires Python UTF-8 mode (`-X utf8`) so Modal progress output can
render non-ASCII glyphs without the cp1252 UnicodeEncodeError seen in attempt 1.

No remote action happens before the signed-plan fingerprint, explicit flags,
fresh credit evidence, expiry window, and local one-shot claims are validated.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
import time
import wave
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

AUTH_SCHEMA = "kandinsky-s2v-modal-authorization.v1"
REQUIRED_AUTH_FLAGS = (
    "allow_image_build_and_dependency_install",
    "allow_weight_staging_download",
    "allow_one_h100_inference",
    "allow_input_upload",
    "allow_output_download",
    "allow_delete_new_volumes_after_verified_delivery",
    "accept_modal_data_handling",
    "acknowledge_modeled_ceiling_not_provider_hard_cap",
    "acknowledge_official_lock_av_18_1_0_yanked",
)

# These equal the resource requests passed to Modal below and in manifest.json.
BUILD_TIMEOUT_SECONDS = 900
STAGE_TIMEOUT_SECONDS = 1800
STAGE_STARTUP_TIMEOUT_SECONDS = 180
STAGE_CLEANUP_MARGIN_SECONDS = 30
GPU_TIMEOUT_SECONDS = 960
GPU_STARTUP_TIMEOUT_SECONDS = 180
GPU_CLEANUP_MARGIN_SECONDS = 30
# Stage call wait also covers image build layers before the stage container runs.
STAGE_CALL_TIMEOUT_SECONDS = 3600
GPU_CALL_TIMEOUT_SECONDS = GPU_STARTUP_TIMEOUT_SECONDS + GPU_TIMEOUT_SECONDS + 120
CLI_TIMEOUT_SECONDS = 855
MIN_AUTH_REMAINING_SECONDS = 5400  # covers STAGE_CALL + GPU_CALL with margin
MAX_AUTH_LIFETIME_SECONDS = 86400
MAX_BALANCE_AGE_SECONDS = 12 * 3600
MAX_AUTHORIZED_CEILING_USD = Decimal("2.00")
MIN_REMAINING_CREDITS_USD = Decimal("17.99")
# Attempt 1 and attempt 2 evidence is preserved under operator-input/.
RUN_DIR_NAME = "kandinsky-s2v-pro-distill-15s-once-attempt-4"
WORKSPACE = "nitish-70583"
ENVIRONMENT = "main"
GPU_TYPE = "H100"

OFFICIAL_CONFIG_SHA256 = "bf16e93e1796855fe1d0f25f638ab37a04eea09fc8b8c477410026ce294945a2"
PNG_SHA256 = "bf8cb83a227c0963c8c8c750f78db6d11b2d8804bd44f640ba7247f18fc5cb83"
WAV_SHA256 = "fb89c99ed7472ecbb809c19ce29c1599e6e3a37f47b4feb56db97a11e336a8b8"


@dataclass(frozen=True)
class LocalController:
    """Local-only repository paths, discovered only by controller commands.

    Modal imports this module as /root/experiment.py inside remote containers,
    where no local repository layout exists. Nothing here is evaluated at
    module import time, and remote worker functions never reference it.
    """

    experiment_dir: Path
    repo_root: Path
    manifest_path: Path
    official_config_path: Path
    local_config_path: Path
    authorization_template_path: Path
    script_path: Path

    @classmethod
    def discover(cls) -> "LocalController":
        script_path = Path(__file__).resolve()
        experiment_dir = script_path.parent
        parents = experiment_dir.parents
        if experiment_dir.name != "kandinsky_s2v_pro_distill" or len(parents) < 2:
            raise RuntimeError(
                "Local controller must run from migration/kandinsky_s2v_pro_distill/experiment.py"
            )
        repo_root = parents[1]
        controller = cls(
            experiment_dir=experiment_dir,
            repo_root=repo_root,
            manifest_path=experiment_dir / "manifest.json",
            official_config_path=experiment_dir / "official-s2v_pro_distill.yaml",
            local_config_path=experiment_dir / "s2v_pro_distill.local.yaml",
            authorization_template_path=experiment_dir / "authorization.template.json",
            script_path=script_path,
        )
        if not (repo_root / "operator-input").is_dir():
            raise RuntimeError(f"Local repository root is not recognized: {repo_root}")
        return controller

    @property
    def run_dir(self) -> Path:
        return self.repo_root / "operator-input" / RUN_DIR_NAME


def require_utf8_mode() -> None:
    """Refuse remote execution unless Python and both stdio streams use UTF-8."""
    if sys.flags.utf8_mode != 1:
        raise RuntimeError(
            "Python UTF-8 mode is required; invoke with `python -B -X utf8 ...`"
        )
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name)
        encoding = (getattr(stream, "encoding", None) or "").lower().replace("_", "-")
        if encoding not in ("utf-8", "utf8"):
            raise RuntimeError(
                f"{stream_name} encoding is {encoding or 'unset'}, expected utf-8"
            )


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def write_json_exclusive(path: Path, value: Any) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def load_manifest(controller: LocalController) -> dict[str, Any]:
    return json.loads(controller.manifest_path.read_text(encoding="utf-8"))


def plan_fingerprint(controller: LocalController) -> str:
    payload = {
        "manifest_sha256": sha256_file(controller.manifest_path),
        "local_config_sha256": sha256_file(controller.local_config_path),
        "experiment_script_sha256": sha256_file(controller.script_path),
    }
    return sha256_bytes(canonical_json(payload))


def _expected_local_config(official: bytes, manifest: dict[str, Any]) -> bytes:
    text = official.decode("utf-8")
    for key, (hub, local) in manifest["config"]["path_replacements"].items():
        old = f"  {key}: {hub}"
        new = f"  {key}: {local}"
        if text.count(old) != 1:
            raise ValueError(f"Official config does not contain exactly one {old!r}")
        text = text.replace(old, new)
    return text.encode("utf-8")


def _png_info(data: bytes) -> dict[str, Any]:
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Portrait is not a PNG")
    width, height = struct.unpack(">II", data[16:24])
    bit_depth, color_type = data[24], data[25]
    if color_type != 2 or bit_depth != 8:
        raise ValueError(f"Expected 8-bit RGB PNG, got bit_depth={bit_depth} color_type={color_type}")
    return {"width": width, "height": height, "bit_depth": bit_depth, "color_type": "RGB"}


def _wav_info(path: Path) -> dict[str, Any]:
    with wave.open(str(path), "rb") as source:
        channels = source.getnchannels()
        width = source.getsampwidth()
        rate = source.getframerate()
        frames = source.getnframes()
        compression = source.getcomptype()
    if compression != "NONE":
        raise ValueError(f"Unsupported WAV compression: {compression}")
    return {
        "channels": channels,
        "bits_per_sample": width * 8,
        "sample_rate_hz": rate,
        "frames": frames,
        "seconds": frames / rate,
    }


def preflight_local(controller: LocalController, *, check_template: bool = False) -> dict[str, Any]:
    manifest = load_manifest(controller)
    if manifest.get("schema") != "kandinsky-s2v-experiment-manifest.v1":
        raise ValueError("Unexpected manifest schema")

    official = controller.official_config_path.read_bytes()
    if sha256_bytes(official) != OFFICIAL_CONFIG_SHA256:
        raise ValueError("Official config copy differs from the pinned upstream file")
    if manifest["official_source"]["config_sha256"] != OFFICIAL_CONFIG_SHA256:
        raise ValueError("Manifest config pin changed")
    local = controller.local_config_path.read_bytes()
    if local != _expected_local_config(official, manifest):
        raise ValueError("Local config differs from the official config beyond the four path substitutions")

    portrait_rel = Path(manifest["inputs"]["portrait"]["path"])
    audio_rel = Path(manifest["inputs"]["audio"]["path"])
    portrait_path, audio_path = controller.repo_root / portrait_rel, controller.repo_root / audio_rel
    portrait_bytes = portrait_path.read_bytes()
    if len(portrait_bytes) != manifest["inputs"]["portrait"]["bytes"]:
        raise ValueError("Portrait size mismatch")
    if sha256_bytes(portrait_bytes) != PNG_SHA256:
        raise ValueError("Portrait SHA-256 mismatch")
    png = _png_info(portrait_bytes)
    if (png["width"], png["height"]) != (manifest["inputs"]["portrait"]["width"], manifest["inputs"]["portrait"]["height"]):
        raise ValueError("Portrait dimensions mismatch")
    if manifest["inputs"]["portrait"]["sha256"] != PNG_SHA256:
        raise ValueError("Manifest portrait pin changed")

    if audio_path.stat().st_size != manifest["inputs"]["audio"]["bytes"]:
        raise ValueError("Audio size mismatch")
    if sha256_file(audio_path) != WAV_SHA256:
        raise ValueError("Audio SHA-256 mismatch")
    wav = _wav_info(audio_path)
    expected_wav = {
        "channels": 1,
        "bits_per_sample": 24,
        "sample_rate_hz": 48000,
        "frames": 720000,
        "seconds": 15.0,
    }
    if wav != expected_wav or manifest["inputs"]["audio"]["sha256"] != WAV_SHA256:
        raise ValueError(f"Approved WAV characteristics changed: {wav}")

    weights = manifest["weights"]
    seen_dest: set[str] = set()
    seen_repo_path: set[tuple[str, str]] = set()
    total_files = 0
    total_bytes = 0
    for group_name, group in weights["groups"].items():
        for item in group["files"]:
            dest = item["dest_path"]
            parts = Path(dest).parts
            if not parts or Path(dest).is_absolute() or ".." in parts or "\\" in dest:
                raise ValueError(f"Unsafe staged path: {dest}")
            if dest in seen_dest:
                raise ValueError(f"Duplicate staged path: {dest}")
            key = (group["repo"], item["repo_path"])
            if key in seen_repo_path:
                raise ValueError(f"Duplicate repository file: {key}")
            seen_dest.add(dest)
            seen_repo_path.add(key)
            digest = item["sha256"]
            if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                raise ValueError(f"Invalid SHA-256 for {dest}")
            if not isinstance(item["bytes"], int) or item["bytes"] <= 0:
                raise ValueError(f"Invalid size for {dest}")
            total_files += 1
            total_bytes += item["bytes"]
    if (total_files, total_bytes) != (weights["total_files"], weights["total_bytes"]):
        raise ValueError("Weight manifest totals mismatch")
    if (total_files, total_bytes) != (27, 67810047856):
        raise ValueError("Pinned weight inventory changed")

    if sha256_file(portrait_path) != PNG_SHA256 or sha256_file(audio_path) != WAV_SHA256:
        raise ValueError("Input changed during preflight")
    if sha256_file(controller.manifest_path) == "":
        raise ValueError("Empty manifest digest")

    fingerprint = plan_fingerprint(controller)
    template_matches = None
    if controller.authorization_template_path.exists():
        template = json.loads(controller.authorization_template_path.read_text(encoding="utf-8"))
        template_matches = template.get("plan_fingerprint") == fingerprint
        if check_template and not template_matches:
            raise ValueError("authorization.template.json is stale; regenerate it for the current plan")
    elif check_template:
        raise ValueError("authorization.template.json is missing")

    return {
        "schema": "kandinsky-s2v-preflight.v1",
        "status": "READY_LOCAL_ONLY_NOT_AUTHORIZED",
        "plan_fingerprint": fingerprint,
        "manifest_sha256": sha256_file(controller.manifest_path),
        "official_config_sha256": OFFICIAL_CONFIG_SHA256,
        "local_config_sha256": sha256_file(controller.local_config_path),
        "experiment_script_sha256": sha256_file(controller.script_path),
        "portrait": {"path": str(portrait_path), "sha256": PNG_SHA256, "bytes": len(portrait_bytes), **png},
        "audio": {"path": str(audio_path), "sha256": WAV_SHA256, "bytes": audio_path.stat().st_size, **wav},
        "weights": {"files": total_files, "bytes": total_bytes, "gib": round(total_bytes / 1024**3, 6)},
        "template_matches_current_plan": template_matches,
        "remote_actions_performed": False,
    }


def _require_decimal(value: Any, field: str) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{field} must be a decimal amount")
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{field} must be a decimal amount") from exc
    if not parsed.is_finite() or parsed < 0:
        raise ValueError(f"{field} must be finite and non-negative")
    return parsed


def _parse_iso_utc(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field} is required")
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"{field} must be ISO-8601") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc)


def validate_authorization(doc: Any, controller: LocalController, *, now: float | None = None) -> dict[str, Any]:
    if not isinstance(doc, dict):
        raise ValueError("Authorization must be a JSON object")
    if doc.get("schema") != AUTH_SCHEMA:
        raise ValueError("Authorization schema mismatch")
    if doc.get("approved") is not True:
        raise ValueError("Authorization is not approved")
    for field in ("authorization_id", "operator", "approval_evidence"):
        if not isinstance(doc.get(field), str) or not doc[field].strip():
            raise ValueError(f"Authorization requires non-empty {field}")
    if doc.get("plan_fingerprint") != plan_fingerprint(controller):
        raise ValueError("Authorization plan fingerprint does not match the current prepared plan")
    if doc.get("workspace") != WORKSPACE or doc.get("modal_environment") != ENVIRONMENT:
        raise ValueError("Authorization targets the wrong Modal workspace or environment")
    if doc.get("gpu") != GPU_TYPE or doc.get("attempts") != 1 or doc.get("retries") != 0:
        raise ValueError("Authorization must specify one H100 attempt and zero retries")
    for flag in REQUIRED_AUTH_FLAGS:
        if doc.get(flag) is not True:
            raise ValueError(f"Authorization flag is not true: {flag}")

    manifest = load_manifest(controller)
    modeled_max = _require_decimal(manifest["cost_model"]["all_in_modeled_max"], "modeled_max")
    required_ceiling = _require_decimal(
        manifest["cost_model"]["authorized_gross_ceiling_required_usd"], "required_ceiling"
    )
    ceiling = _require_decimal(doc.get("gross_ceiling_usd"), "gross_ceiling_usd")
    if ceiling < modeled_max or ceiling < required_ceiling:
        raise ValueError(
            f"gross_ceiling_usd {ceiling} is below the conservative all-in modeled maximum "
            f"{modeled_max} / required ceiling {required_ceiling}"
        )
    if ceiling > MAX_AUTHORIZED_CEILING_USD:
        raise ValueError(f"gross_ceiling_usd {ceiling} exceeds the $2.00 experiment cap")

    credits = _require_decimal(doc.get("available_credits_usd"), "available_credits_usd")
    minimum_remaining = _require_decimal(
        doc.get("minimum_remaining_credits_usd"), "minimum_remaining_credits_usd"
    )
    if minimum_remaining < MIN_REMAINING_CREDITS_USD:
        raise ValueError(
            f"minimum_remaining_credits_usd {minimum_remaining} is below the required "
            f"${MIN_REMAINING_CREDITS_USD}"
        )
    remaining_after_ceiling = credits - ceiling
    if remaining_after_ceiling < minimum_remaining:
        raise ValueError(
            f"Observed available Modal credits {credits} minus authorized ceiling {ceiling} "
            f"would leave {remaining_after_ceiling}, below required minimum remaining "
            f"credit {minimum_remaining}"
        )
    checked_at = _parse_iso_utc(doc.get("balance_checked_at_utc"), "balance_checked_at_utc")
    now_ts = time.time() if now is None else float(now)
    age = now_ts - checked_at.timestamp()
    if age < -300 or age > MAX_BALANCE_AGE_SECONDS:
        raise ValueError("Modal balance observation must be fresh (within 12 hours)")

    expires = _parse_iso_utc(doc.get("expires_at_utc"), "expires_at_utc")
    remaining = expires.timestamp() - now_ts
    if remaining < MIN_AUTH_REMAINING_SECONDS:
        raise ValueError(
            f"Authorization expires too soon: {remaining:.0f}s remaining, need at least "
            f"{MIN_AUTH_REMAINING_SECONDS}s for the bounded build/stage/GPU windows"
        )
    if remaining > MAX_AUTH_LIFETIME_SECONDS:
        raise ValueError("Authorization expiry exceeds 24 hours from now")

    return {
        "authorization_id": doc["authorization_id"].strip(),
        "operator": doc["operator"].strip(),
        "approval_evidence": doc["approval_evidence"].strip(),
        "plan_fingerprint": doc["plan_fingerprint"],
        "gross_ceiling_usd": str(ceiling),
        "minimum_remaining_credits_usd": str(minimum_remaining),
        "available_credits_usd": str(credits),
        "remaining_after_ceiling_usd": str(remaining_after_ceiling),
        "balance_checked_at_utc": checked_at.isoformat(),
        "expires_at_utc": expires.isoformat(),
        "expires_timestamp": expires.timestamp(),
        "flags": {flag: True for flag in REQUIRED_AUTH_FLAGS},
    }


def claim_once(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=False)


def plan_document(controller: LocalController) -> dict[str, Any]:
    manifest = load_manifest(controller)
    preflight = preflight_local(controller, check_template=False)
    return {
        "schema": "kandinsky-s2v-plan.v1",
        "status": "PREPARED_BUT_NOT_AUTHORIZED_OR_RUN",
        "plan_fingerprint": preflight["plan_fingerprint"],
        "created_utc": manifest["created_utc"],
        "experiment": manifest["experiment_id"],
        "official_source": manifest["official_source"],
        "inputs": {
            "portrait": preflight["portrait"],
            "audio": preflight["audio"],
        },
        "config": manifest["config"],
        "weights": manifest["weights"] | {"files": preflight["weights"]["files"], "bytes": preflight["weights"]["bytes"]},
        "expected_output": manifest["expected_output"],
        "resolution_analysis": manifest["resolution_analysis"],
        "modal": manifest["modal"],
        "cost_model": manifest["cost_model"],
        "measured_estimate": {
            "generation_seconds": "622.5 s core benchmark (41.5 s per 1 s x 15 s) + cold load/probe/validation; plan for 700-850 s inside a 960 s H100 timeout",
            "end_to_end_first_run_seconds": "about 1500-2700 s (25-45 min) including one image build, CPU staging and H100 worker",
            "expected_cost_usd": "about 1.15-1.45 (builder at 1x function rate); conservative modeled maximum 1.98509; authorize 1.99",
        },
        "authorization_template": str(controller.authorization_template_path),
        "run_dir": str(controller.run_dir),
        "required_invocation": "python -B -X utf8 (UTF-8 mode required for remote run)",
        "run_command_after_explicit_approval": (
            "python -B -X utf8 migration/kandinsky_s2v_pro_distill/experiment.py run "
            "--authorization operator-input/kandinsky-s2v-pro-distill-authorization-attempt-4.local.json"
        ),
        "quality_review": "UNREVIEWED",
        "remote_actions_performed": False,
    }


# ---------------------------------------------------------------------------
# Modal code. Only executed by `experiment.py run` after authorization passes.
# ---------------------------------------------------------------------------


def build_runtime() -> None:
    """Image-build step: exact upstream commit and frozen official uv.lock."""
    import hashlib
    import os
    import shutil
    import subprocess
    import sys
    from pathlib import Path

    commit = "d2a7cc24697c3ce6c150052a857455fe9995d0db"
    root = Path("/opt/kandinsky-s2v")

    def sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
        return digest.hexdigest()

    def run(cmd: list[str], timeout: int, cwd: Path | None = None, env: dict[str, str] | None = None) -> None:
        print("+", " ".join(cmd), flush=True)
        subprocess.run(cmd, cwd=cwd, env=env, timeout=timeout, check=True)

    if root.exists():
        shutil.rmtree(root)
    run(
        ["git", "clone", "--quiet", "https://github.com/kandinskylab/kandinsky-s2v.git", str(root)],
        timeout=120,
    )
    run(["git", "-C", str(root), "checkout", "--quiet", "--detach", commit], timeout=30)
    head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=20).strip()
    if head != commit:
        raise RuntimeError(f"Checkout commit mismatch: {head}")
    pins = {
        "pyproject.toml": "c459bf8e396f307bf32f8cd0094143cfe0799492b55d0c6360093e93a88516ec",
        "uv.lock": "062521f229efd397099fafebdfe01592e905b52ba812745628707de384265062",
        "src/kandinsky_s2v/configs/s2v_pro_distill.yaml": "bf16e93e1796855fe1d0f25f638ab37a04eea09fc8b8c477410026ce294945a2",
    }
    for relative, expected in pins.items():
        actual = sha256(root / relative)
        if actual != expected:
            raise RuntimeError(f"Upstream file {relative} hash differs: {actual}")

    run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--quiet",
            "--no-cache-dir",
            "--disable-pip-version-check",
            "uv==0.14.0",
        ],
        timeout=90,
    )
    uv = shutil.which("uv") or "/usr/local/bin/uv"
    if not Path(uv).is_file():
        raise RuntimeError("uv executable not found after install")
    env = dict(
        os.environ,
        UV_PYTHON_DOWNLOADS="never",
        UV_CACHE_DIR="/tmp/uv-cache",
        PIP_NO_CACHE_DIR="1",
    )
    run([uv, "sync", "--frozen", "--no-dev", "--python", sys.executable], timeout=600, cwd=root, env=env)
    venv_python = root / ".venv" / "bin" / "python"
    if not venv_python.is_file():
        raise RuntimeError("uv sync did not create /opt/kandinsky-s2v/.venv")

    check = r"""
import importlib.metadata as md, importlib.util, json, sys, torch
assert sys.version_info[:2] == (3, 13), sys.version
assert torch.__version__ == "2.13.0+cu130", torch.__version__
assert str(torch.version.cuda).startswith("13."), torch.version.cuda
want = {
    "torchvision": "0.28.0+cu130", "transformers": "5.17.0", "diffusers": "0.40.0",
    "accelerate": "1.15.0", "av": "18.1.0", "librosa": "1.0.0", "soundfile": "0.14.0",
    "safetensors": "0.8.0", "tokenizers": "0.23.2", "soxr": "1.1.0", "numpy": "2.5.3",
    "scipy": "1.18.1", "pillow": "12.3.0", "numba": "0.67.0", "pydantic": "2.13.5",
    "PyYAML": "6.0.3", "flash-attn-3": "3.0.0",
}
got = {}
for name, version in want.items():
    got[name] = md.version(name)
    assert got[name] == version, (name, got[name], version)
for module in ("kandinsky_s2v", "flash_attn_interface"):
    assert importlib.util.find_spec(module) is not None, module
print("BUILD_CHECK=" + json.dumps({"python": sys.version.split()[0], "torch": torch.__version__, "cuda": torch.version.cuda, "packages": got}, sort_keys=True))
"""
    output = subprocess.check_output(
        [str(venv_python), "-B", "-c", check],
        cwd=root,
        env=dict(os.environ, HF_HUB_OFFLINE="1"),
        text=True,
        timeout=60,
    )
    print(output.strip(), flush=True)
    shutil.rmtree("/tmp/uv-cache", ignore_errors=True)
    shutil.rmtree("/root/.cache/pip", ignore_errors=True)
    shutil.rmtree(root / ".git", ignore_errors=True)


def runtime_image():
    import modal

    return (
        modal.Image.debian_slim(python_version="3.13")
        .apt_install("git", "ca-certificates")
        .run_function(build_runtime, cpu=4, memory=8192, timeout=BUILD_TIMEOUT_SECONDS)
        .env(
            {
                "PYTHONUNBUFFERED": "1",
                "PYTHONDONTWRITEBYTECODE": "1",
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
                "HF_DATASETS_OFFLINE": "1",
                "TOKENIZERS_PARALLELISM": "false",
            }
        )
        .workdir("/opt/kandinsky-s2v")
    )


def stage_weights(volume, once, weights, manifest_sha256, run_id):
    """Single authorized CPU staging run: pinned downloads, SHA-256, commit."""
    import hashlib
    import json
    import os
    import time
    import urllib.parse
    import urllib.request
    from datetime import datetime, timezone
    from pathlib import Path, PurePosixPath

    if not once.put("stage", True, skip_if_exists=True):
        raise RuntimeError("Duplicate staging attempt refused by Modal Dict")
    started = time.monotonic()
    root = Path("/models")
    rows = []
    part = None
    try:
        for group in weights["groups"].values():
            repo = group["repo"]
            revision = group["revision"]
            for item in group["files"]:
                rel = PurePosixPath(item["dest_path"])
                if rel.is_absolute() or ".." in rel.parts or "\\" in item["dest_path"]:
                    raise ValueError(f"Unsafe staged path: {item['dest_path']}")
                dest = root.joinpath(*rel.parts)
                if dest.exists():
                    raise RuntimeError(f"Refusing to overwrite existing file: {dest}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                part = dest.with_name(dest.name + ".part")
                if part.exists():
                    raise RuntimeError(f"Stale partial file exists: {part}")
                quoted_path = urllib.parse.quote(item["repo_path"], safe="/")
                url = f"https://huggingface.co/{repo}/resolve/{revision}/{quoted_path}?download=true"
                request = urllib.request.Request(
                    url,
                    headers={
                        "User-Agent": "kandinsky-s2v-pro-distill-preflight/1",
                        "Accept-Encoding": "identity",
                    },
                )
                digest = hashlib.sha256()
                file_started = time.monotonic()
                last_mark = 0
                print(f"staging {repo}/{item['repo_path']} ({item['bytes']} bytes)", flush=True)
                with urllib.request.urlopen(request, timeout=120) as response, part.open("xb") as out:
                    length = response.headers.get("Content-Length")
                    if length is not None and int(length) != item["bytes"]:
                        raise ValueError(f"Content-Length mismatch for {item['repo_path']}: {length}")
                    while True:
                        block = response.read(8 << 20)
                        if not block:
                            break
                        if out.tell() + len(block) > item["bytes"]:
                            raise ValueError(f"Publisher file exceeded expected size: {item['repo_path']}")
                        digest.update(block)
                        out.write(block)
                        mark = out.tell() // (4 << 30)
                        if mark > last_mark:
                            last_mark = mark
                            print(f"  progress {out.tell()}/{item['bytes']} bytes", flush=True)
                    out.flush()
                    os.fsync(out.fileno())
                if part.stat().st_size != item["bytes"]:
                    raise ValueError(f"Size mismatch for {item['repo_path']}")
                if digest.hexdigest() != item["sha256"]:
                    raise ValueError(f"SHA-256 mismatch for {item['repo_path']}")
                os.replace(part, dest)
                part = None
                file_seconds = time.monotonic() - file_started
                rows.append(
                    {
                        "dest_path": item["dest_path"],
                        "repo_path": item["repo_path"],
                        "bytes": item["bytes"],
                        "sha256": item["sha256"],
                    }
                )
                print(f"verified {item['dest_path']} in {file_seconds:.1f} s", flush=True)

        if len(rows) != weights["total_files"] or sum(row["bytes"] for row in rows) != weights["total_bytes"]:
            raise RuntimeError("Staged inventory totals differ from manifest")
        elapsed = time.monotonic() - started
        receipt = {
            "schema": "kandinsky-s2v-stage-receipt.v1",
            "manifest_sha256": manifest_sha256,
            "run_id": run_id,
            "files": len(rows),
            "bytes": sum(row["bytes"] for row in rows),
            "elapsed_seconds": round(elapsed, 3),
            "completed_utc": datetime.now(timezone.utc).isoformat(),
            "weights": rows,
        }
        receipt_path = root / "kandinsky-s2v-stage-receipt.json"
        with receipt_path.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(receipt, handle, indent=2)
            handle.write("\n")
        volume.commit()
        print(f"stage committed: {len(rows)} files, {receipt['bytes']} bytes, {elapsed:.1f} s", flush=True)
        return {"files": len(rows), "bytes": receipt["bytes"], "elapsed_seconds": round(elapsed, 3), "receipt": "kandinsky-s2v-stage-receipt.json"}
    except BaseException:
        if part is not None:
            try:
                part.unlink(missing_ok=True)
            except OSError:
                pass
        raise


PROBE_SCRIPT = r"""
import json, sys, torch
from transformers.utils import import_utils
assert torch.__version__ == "2.13.0+cu130", torch.__version__
assert str(torch.version.cuda).startswith("13."), torch.version.cuda
assert torch.cuda.is_available(), "CUDA is unavailable on this worker"
props = torch.cuda.get_device_properties(0)
assert "H100" in props.name, props.name
assert props.total_memory >= 48 * 2**30, props.total_memory
from kandinsky_s2v.core.components.attention import resolve_attention_engine
engine = resolve_attention_engine("flash_attention_3")
assert engine == "flash_attention_3", engine
import flash_attn_interface  # noqa: F401
from kandinsky_s2v.pipeline.config import load_config
cfg = load_config(sys.argv[1])
assert cfg.generation.fps == 25 and cfg.generation.latent_frames == 32
assert cfg.generation.num_steps == 16 and cfg.generation.guidance_weight == 1.0 and cfg.generation.seed == 5
assert cfg.piflow.enabled and cfg.piflow.n_grid == 5 and cfg.piflow.num_policy_substeps == 128
assert cfg.piflow.final_step_size_scale == 0.5 and cfg.piflow.shift == 10.0
assert cfg.offload.strategy == "module" and cfg.offload.vae_tiling is False
assert cfg.compile.strategy == "none" and cfg.attention.engine == "flash_attention_3"
assert tuple(cfg.generation.allowed_resolutions) == ((512, 512), (768, 512), (512, 768))
assert cfg.paths.dit == "/models/dit/model/kandinsky_s2v_pro_distill.safetensors"
assert cfg.paths.vae == "/models/vae/vae" and cfg.paths.qwen_omni == "/models/qwen_omni" and cfg.paths.clip == "/models/clip"
from kandinsky_s2v.core.components.omni_embedder import resolve_thinker_attention
info = {
    "device_name": props.name, "total_memory_gib": round(props.total_memory / 2**30, 2),
    "compute_capability": list(torch.cuda.get_device_capability(0)),
    "torch": torch.__version__, "torch_cuda": torch.version.cuda,
    "attention_engine": engine,
    "transformers_flash_attn_3_available": getattr(import_utils, "is_flash_attn_3_available", lambda: None)(),
    "thinker_attention": resolve_thinker_attention(),
}
print("PROBE_JSON=" + json.dumps(info, sort_keys=True))
"""

VALIDATE_SCRIPT = r"""
import av, json, sys
path = sys.argv[1]

def n_channels(obj):
    for container in (obj, getattr(obj, "codec_context", None)):
        if container is None:
            continue
        value = getattr(container, "channels", None)
        if isinstance(value, int) and value > 0:
            return value
        layout = getattr(container, "layout", None)
        if layout is not None:
            value = getattr(layout, "nb_channels", None)
            if isinstance(value, int) and value > 0:
                return value
            channels = getattr(layout, "channels", None)
            if channels is not None:
                return len(channels)
    return None

def name_of(ctx):
    codec = getattr(ctx, "codec", None)
    name = getattr(codec, "name", None)
    if name:
        return str(name)
    value = getattr(ctx, "name", None)
    if value:
        return str(value)
    raise RuntimeError(f"Codec has no name: {ctx!r}")

with av.open(path) as container:
    videos = [s for s in container.streams if s.type == "video"]
    audios = [s for s in container.streams if s.type == "audio"]
    if len(videos) != 1 or len(audios) != 1:
        raise RuntimeError(f"Expected one video and one audio stream, got {len(videos)} and {len(audios)}")
    vstream, astream = videos[0], audios[0]
    video_codec = name_of(vstream.codec_context)
    audio_codec = name_of(astream.codec_context)
    fps = float(vstream.average_rate) if vstream.average_rate is not None else 0.0
    container_seconds = float(container.duration / 1_000_000) if container.duration else None
    frames = 0
    width = height = None
    pix_fmt = None
    for frame in container.decode(vstream):
        frames += 1
        if width is None:
            width, height = frame.width, frame.height
            pix_fmt = str(frame.format.name)
        elif (frame.width, frame.height) != (width, height):
            raise RuntimeError("Frame dimensions changed inside output")

audio_seconds = 0.0
sample_rate = None
channels = None
decoded_audio_frames = 0
with av.open(path) as container:
    astreams = [s for s in container.streams if s.type == "audio"]
    for frame in container.decode(astreams[0]):
        decoded_audio_frames += 1
        if sample_rate is None:
            sample_rate = int(frame.sample_rate)
        if channels is None:
            channels = n_channels(frame)
        audio_seconds += frame.samples / float(frame.sample_rate)

if container_seconds is None:
    container_seconds = max(frames / fps if fps else 0.0, audio_seconds)
print("VALIDATE_JSON=" + json.dumps({
    "frames": frames, "width": width, "height": height, "fps": fps,
    "video_codec": video_codec, "pix_fmt": pix_fmt,
    "audio_codec": audio_codec, "audio_sample_rate": sample_rate, "audio_channels": channels,
    "decoded_audio_frames": decoded_audio_frames, "audio_seconds": round(audio_seconds, 6),
    "container_seconds": round(container_seconds, 6),
}, sort_keys=True))
"""


def infer(
    result,
    once,
    config_bytes,
    audio_bytes,
    portrait_bytes,
    expected,
    weights,
    manifest_sha256,
    run_id,
    probe_script,
    validate_script,
    cli_timeout_seconds,
):
    """Single H100 worker: offline, network-blocked, one generation, result committed."""
    import hashlib
    import json
    import os
    import subprocess
    import time
    from pathlib import Path

    if not once.put("gpu", True, skip_if_exists=True):
        raise RuntimeError("Duplicate GPU inference refused by Modal Dict")
    started = time.monotonic()
    app_root = Path("/opt/kandinsky-s2v")
    py = app_root / ".venv" / "bin" / "python"
    work = Path("/tmp/kandinsky-work")
    work.mkdir()
    cfg_path = work / "s2v_pro_distill.local.yaml"
    audio_path = work / "speech-15s.wav"
    portrait_path = work / "portrait.png"
    tmp_out = work / "result.mp4"

    for name, payload, spec in (
        ("config", config_bytes, expected["config"]),
        ("audio", audio_bytes, expected["audio"]),
        ("portrait", portrait_bytes, expected["portrait"]),
    ):
        if len(payload) != spec["bytes"] or hashlib.sha256(payload).hexdigest() != spec["sha256"]:
            raise ValueError(f"{name} bytes do not match the pinned input")
    cfg_path.write_bytes(config_bytes)
    audio_path.write_bytes(audio_bytes)
    portrait_path.write_bytes(portrait_bytes)

    receipt_path = Path("/models/kandinsky-s2v-stage-receipt.json")
    if not receipt_path.is_file():
        raise RuntimeError("Staged model receipt is missing")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if (
        receipt.get("schema") != "kandinsky-s2v-stage-receipt.v1"
        or receipt.get("manifest_sha256") != manifest_sha256
        or receipt.get("run_id") != run_id
        or receipt.get("files") != weights["total_files"]
        or receipt.get("bytes") != weights["total_bytes"]
        or len(receipt.get("weights", [])) != weights["total_files"]
    ):
        raise RuntimeError("Staged model receipt does not match this experiment")
    expected_files = {
        item["dest_path"]: (item["bytes"], item["sha256"])
        for group in weights["groups"].values()
        for item in group["files"]
    }
    seen = set()
    for row in receipt["weights"]:
        dest = row.get("dest_path")
        if dest not in expected_files or dest in seen:
            raise RuntimeError(f"Unexpected staged path in receipt: {dest}")
        seen.add(dest)
        expected_bytes, expected_sha = expected_files[dest]
        if row.get("bytes") != expected_bytes or row.get("sha256") != expected_sha:
            raise RuntimeError(f"Staged receipt digest differs for {dest}")
        path = Path("/models") / dest
        if not path.is_file() or path.stat().st_size != expected_bytes:
            raise RuntimeError(f"Staged file missing or wrong size: {dest}")
    if seen != set(expected_files):
        raise RuntimeError("Staged file inventory is incomplete")

    env = dict(
        os.environ,
        PYTHONPATH=str(app_root / "src"),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        HF_DATASETS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        OMP_NUM_THREADS="4",
        MKL_NUM_THREADS="4",
        NUMBA_CACHE_DIR="/tmp/jit",
        PYTHONDONTWRITEBYTECODE="1",
    )

    smi = subprocess.run(
        [
            "nvidia-smi",
            "--query-gpu=name,driver_version,memory.total",
            "--format=csv,noheader",
        ],
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    smi_lines = [line.strip() for line in smi.stdout.splitlines() if line.strip()]
    if not smi_lines:
        raise RuntimeError(
            f"nvidia-smi returned no GPU information (stderr: {smi.stderr[-1000:]!r})"
        )
    smi_line = smi_lines[0]
    try:
        gpu_name, driver_version, memory_total = [part.strip() for part in smi_line.split(",")]
        driver_major = int(driver_version.split(".")[0])
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Could not parse nvidia-smi output: {smi_line!r}") from exc
    if "H100" not in gpu_name or driver_major < 580:
        raise RuntimeError(f"H100 and driver >= 580 required, got: {smi_line}")

    probe_started = time.monotonic()
    probe = subprocess.run(
        [str(py), "-B", "-c", probe_script, str(cfg_path)],
        cwd=app_root,
        env=env,
        capture_output=True,
        text=True,
        timeout=45,
    )
    probe_seconds = time.monotonic() - probe_started
    if probe.returncode:
        raise RuntimeError(f"GPU runtime probe failed ({probe.returncode}): {probe.stderr[-3000:]}")
    probe_lines = [line for line in probe.stdout.splitlines() if line.startswith("PROBE_JSON=")]
    if not probe_lines:
        raise RuntimeError(f"GPU runtime probe produced no JSON: {probe.stdout[-1000:]}")
    probe_info = json.loads(probe_lines[-1].split("=", 1)[1])
    print("probe:", json.dumps(probe_info, sort_keys=True), flush=True)

    cmd = [
        str(py),
        "-B",
        "-m",
        "kandinsky_s2v.cli",
        "generate",
        "--config",
        str(cfg_path),
        "--audio",
        str(audio_path),
        "--image",
        str(portrait_path),
        "--out",
        str(tmp_out),
        "--device",
        "cuda",
    ]
    print("+", " ".join(cmd), flush=True)
    cli_started = time.monotonic()
    try:
        cli = subprocess.run(
            cmd,
            cwd=app_root,
            env=env,
            capture_output=True,
            text=True,
            timeout=cli_timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        cli_seconds = time.monotonic() - cli_started
        (work / "cli.log").write_text(
            f"timeout={cli_timeout_seconds}s elapsed={cli_seconds:.1f}s\n"
            f"--- stdout ---\n{exc.stdout or ''}\n--- stderr ---\n{exc.stderr or ''}\n",
            encoding="utf-8",
        )
        raise RuntimeError(f"Official CLI exceeded {cli_timeout_seconds}s timeout after {cli_seconds:.1f}s") from exc
    cli_seconds = time.monotonic() - cli_started
    (work / "cli.log").write_text(
        f"returncode={cli.returncode}\n--- stdout ---\n{cli.stdout}\n--- stderr ---\n{cli.stderr}\n",
        encoding="utf-8",
    )
    if cli.returncode:
        raise RuntimeError(
            f"Official CLI failed ({cli.returncode}) after {cli_seconds:.1f}s; "
            f"stdout tail: {cli.stdout[-1500:]!r}; stderr tail: {cli.stderr[-2500:]!r}"
        )
    if not tmp_out.is_file() or tmp_out.stat().st_size == 0:
        raise RuntimeError("Official CLI returned success but wrote no output")

    validation_started = time.monotonic()
    check = subprocess.run(
        [str(py), "-B", "-c", validate_script, str(tmp_out)],
        cwd=app_root,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    validation_seconds = time.monotonic() - validation_started
    if check.returncode:
        raise RuntimeError(f"Output validation failed ({check.returncode}): {check.stderr[-3000:]}")
    check_lines = [line for line in check.stdout.splitlines() if line.startswith("VALIDATE_JSON=")]
    if not check_lines:
        raise RuntimeError(f"Output validator produced no JSON: {check.stdout[-1000:]}")
    validation = json.loads(check_lines[-1].split("=", 1)[1])
    expected_output = expected["output"]
    checks = {
        "frames": validation["frames"] == expected_output["frames"],
        "width": validation["width"] == expected_output["width"],
        "height": validation["height"] == expected_output["height"],
        "fps": abs(validation["fps"] - expected_output["fps"]) < 0.01,
        "video_codec": validation["video_codec"] == expected_output["video_codec"],
        "pix_fmt": validation["pix_fmt"] == expected_output["pixel_format"],
        "audio_codec": validation["audio_codec"] == expected_output["audio_codec"],
        "audio_sample_rate": validation["audio_sample_rate"] == expected_output["audio_sample_rate_hz"],
        "audio_channels": validation["audio_channels"] == expected_output["audio_channels"],
        "container_seconds": abs(validation["container_seconds"] - expected_output["duration_seconds"]) <= 0.15,
        "audio_seconds": abs(validation["audio_seconds"] - expected_output["duration_seconds"]) <= 0.15,
    }
    failed_checks = [key for key, ok in checks.items() if not ok]
    if failed_checks:
        raise RuntimeError(f"Output failed structural checks {failed_checks}: {validation}")

    mp4 = tmp_out.read_bytes()
    digest = hashlib.sha256(mp4).hexdigest()
    output_path = Path("/result/result.mp4")
    with output_path.open("xb") as handle:
        handle.write(mp4)
        handle.flush()
        os.fsync(handle.fileno())
    result.commit()
    total_seconds = time.monotonic() - started
    print(f"committed result.mp4: {len(mp4)} bytes sha256={digest} in {total_seconds:.1f}s", flush=True)
    return {
        "schema": "kandinsky-s2v-inference-receipt.v1",
        "run_id": run_id,
        "sha256": digest,
        "bytes": len(mp4),
        "worker_total_seconds": round(total_seconds, 3),
        "probe_seconds": round(probe_seconds, 3),
        "cli_seconds": round(cli_seconds, 3),
        "validation_seconds": round(validation_seconds, 3),
        "gpu": {"name": gpu_name, "driver": driver_version, "memory_total": memory_total, "probe": probe_info},
        "validation": validation,
        "cli_tail": (cli.stdout[-1500:] + "\n" + cli.stderr[-1500:]).strip(),
    }


def run_experiment(authorization_path: Path) -> None:
    # Must pass before Modal is imported, two empty Volumes are created, or any spend.
    require_utf8_mode()

    import modal

    controller = LocalController.discover()
    started_at = time.monotonic()

    # Local-only checks happen before the run directory claim or any Modal call.
    manifest = load_manifest(controller)
    preflight = preflight_local(controller, check_template=False)
    auth = validate_authorization(
        json.loads(authorization_path.read_text(encoding="utf-8")), controller
    )
    expires_ts = auth["expires_timestamp"]
    manifest_sha = sha256_file(controller.manifest_path)

    auth_slug = sha256_bytes(auth["authorization_id"].encode("utf-8"))[:16]
    run_dir = controller.run_dir
    if run_dir.exists():
        raise FileExistsError(
            f"Experiment run directory already exists: {run_dir}; one local attempt only"
        )
    run_dir.mkdir(parents=True, exist_ok=False)
    write_json_exclusive(run_dir / "authorization.used.json", auth)

    log_path = run_dir / "run.jsonl"

    def log(**values: Any) -> None:
        row = {"utc": datetime.now(timezone.utc).isoformat(), **values}
        line = json.dumps(row, sort_keys=True, ensure_ascii=False)
        print(line, flush=True)
        with log_path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(line + "\n")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    tag = f"kandinsky-s2v-{stamp}-{auth_slug[:8]}"
    model_volume_name = f"{tag}-models"
    result_volume_name = f"{tag}-result"
    app_name = tag
    log(
        event="start",
        authorization_id=auth["authorization_id"],
        operator=auth["operator"],
        plan_fingerprint=auth["plan_fingerprint"],
        gross_ceiling_usd=auth["gross_ceiling_usd"],
        expires_at_utc=auth["expires_at_utc"],
        run_dir=str(run_dir),
        model_volume=model_volume_name,
        result_volume=result_volume_name,
        remote_actions_started=True,
    )

    model_volume = None
    result_volume = None
    stage_claim = run_dir / "stage.claimed"
    gpu_claim = run_dir / "gpu.claimed"
    output_path = run_dir / "result.mp4"

    def invoke(fn, limit: int, *args: Any):
        if time.time() + limit + 30 >= expires_ts:
            raise TimeoutError("Authorization expiry does not cover the full bounded call window")
        call = fn.spawn(*args)
        log(event="spawned", call_id=call.object_id, limit_seconds=limit)
        try:
            return call.get(timeout=limit)
        except BaseException:
            log(event="cancelling", call_id=call.object_id)
            try:
                call.cancel(terminate_containers=True)
            except BaseException as cancel_exc:
                log(
                    event="cancel_error",
                    call_id=call.object_id,
                    error_type=type(cancel_exc).__name__,
                    error=str(cancel_exc)[:1000],
                )
            raise

    try:
        modal.Volume.objects.create(model_volume_name, version=2, environment_name=ENVIRONMENT)
        model_volume = modal.Volume.from_name(model_volume_name, version=2, environment_name=ENVIRONMENT)
        model_volume.hydrate()
        modal.Volume.objects.create(result_volume_name, version=2, environment_name=ENVIRONMENT)
        result_volume = modal.Volume.from_name(result_volume_name, version=2, environment_name=ENVIRONMENT)
        result_volume.hydrate()
        log(event="volumes_created", model_volume_id=model_volume.object_id, result_volume_id=result_volume.object_id)

        image = runtime_image()
        app = modal.App(app_name)
        common = dict(
            image=image,
            include_source=True,
            serialized=False,
            single_use_containers=True,
            retries=0,
            max_containers=1,
        )
        stage_fn = app.function(
            **common,
            cpu=(2, 2),
            memory=(8192, 8192),
            timeout=STAGE_TIMEOUT_SECONDS,
            startup_timeout=STAGE_STARTUP_TIMEOUT_SECONDS,
            volumes={"/models": model_volume},
        )(stage_weights)
        gpu_fn = app.function(
            **common,
            cpu=(4, 4),
            memory=(98304, 98304),
            gpu=GPU_TYPE,
            timeout=GPU_TIMEOUT_SECONDS,
            startup_timeout=GPU_STARTUP_TIMEOUT_SECONDS,
            block_network=True,
            volumes={"/models": model_volume.with_mount_options(read_only=True), "/result": result_volume},
        )(infer)

        config_bytes = controller.local_config_path.read_bytes()
        if sha256_bytes(config_bytes) != preflight["local_config_sha256"]:
            raise ValueError("Local config changed after authorization validation")
        audio_bytes = (controller.repo_root / manifest["inputs"]["audio"]["path"]).read_bytes()
        portrait_bytes = (controller.repo_root / manifest["inputs"]["portrait"]["path"]).read_bytes()
        expected = {
            "config": {"bytes": len(config_bytes), "sha256": sha256_bytes(config_bytes)},
            "audio": {
                "bytes": len(audio_bytes),
                "sha256": sha256_bytes(audio_bytes),
            },
            "portrait": {
                "bytes": len(portrait_bytes),
                "sha256": sha256_bytes(portrait_bytes),
            },
            "output": manifest["expected_output"],
        }
        if expected["audio"]["sha256"] != WAV_SHA256 or expected["portrait"]["sha256"] != PNG_SHA256:
            raise ValueError("Input bytes changed before upload")

        with modal.enable_output(), modal.Dict.ephemeral(environment_name=ENVIRONMENT) as once, app.run(
            environment_name=ENVIRONMENT
        ):
            log(event="app_running", app_id=app.app_id)

            claim_once(stage_claim)
            log(event="claimed", phase="stage", path=str(stage_claim))
            stage_meta = invoke(
                stage_fn,
                STAGE_CALL_TIMEOUT_SECONDS,
                model_volume,
                once,
                manifest["weights"],
                manifest_sha,
                auth["authorization_id"],
            )
            if (
                stage_meta.get("files") != manifest["weights"]["total_files"]
                or stage_meta.get("bytes") != manifest["weights"]["total_bytes"]
            ):
                raise RuntimeError(f"Staging returned an unexpected receipt: {stage_meta}")
            write_json_exclusive(run_dir / "stage-result.json", stage_meta)
            log(event="stage_result", **stage_meta)

            claim_once(gpu_claim)
            log(event="claimed", phase="gpu", path=str(gpu_claim))
            gpu_meta = invoke(
                gpu_fn,
                GPU_CALL_TIMEOUT_SECONDS,
                result_volume,
                once,
                config_bytes,
                audio_bytes,
                portrait_bytes,
                expected,
                manifest["weights"],
                manifest_sha,
                auth["authorization_id"],
                PROBE_SCRIPT,
                VALIDATE_SCRIPT,
                CLI_TIMEOUT_SECONDS,
            )
            log(event="gpu_result", **{k: v for k, v in gpu_meta.items() if k != "cli_tail"})

        # Volume.reload() is only valid inside a running Modal function; read_file
        # streams the committed volume contents directly from the local client.
        payload = b"".join(result_volume.read_file("result.mp4"))
        if len(payload) != gpu_meta["bytes"] or sha256_bytes(payload) != gpu_meta["sha256"]:
            raise ValueError("Transferred MP4 does not match the worker receipt; server copy retained")
        with output_path.open("xb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if sha256_file(output_path) != gpu_meta["sha256"]:
            raise IOError("Local MP4 re-read hash differs; server copy retained")
        write_json_exclusive(run_dir / "gpu-result.json", gpu_meta)
        log(
            event="delivered_local",
            path=str(output_path),
            bytes=len(payload),
            sha256=gpu_meta["sha256"],
            quality_review="UNREVIEWED",
        )

        cleanup = {}
        for key, name in (("result_volume", result_volume_name), ("model_volume", model_volume_name)):
            try:
                modal.Volume.objects.delete(name, environment_name=ENVIRONMENT)
                cleanup[key] = {"name": name, "deleted": True}
            except Exception as exc:  # noqa: BLE001
                cleanup[key] = {"name": name, "deleted": False, "error": str(exc)}
                log(event="cleanup_error", volume=name, error=str(exc))
        receipt = {
            "schema": "kandinsky-s2v-experiment-receipt.v1",
            "experiment": manifest["experiment_id"],
            "status": "DELIVERED_AWAITING_HUMAN_REVIEW",
            "quality_review": "UNREVIEWED",
            "authorization": auth,
            "plan_fingerprint": auth["plan_fingerprint"],
            "manifest_sha256": manifest_sha,
            "config_sha256": sha256_bytes(config_bytes),
            "app_name": app_name,
            "model_volume": model_volume_name,
            "result_volume": result_volume_name,
            "stage_meta": stage_meta,
            "gpu_meta": gpu_meta,
            "output": {
                "path": str(output_path),
                "bytes": len(payload),
                "sha256": gpu_meta["sha256"],
                "width": 512,
                "height": 768,
                "fps": 25,
                "frames": 375,
                "seconds": 15.0,
            },
            "cleanup": cleanup,
            "cost_model": manifest["cost_model"],
            "local_wall_seconds": round(time.monotonic() - started_at, 3),
            "completed_utc": datetime.now(timezone.utc).isoformat(),
            "note": "Cost figures in manifest.json are conservative modeled maxima at public list rates on 2026-12-20; reconcile with Modal billing after the run.",
        }
        receipt["receipt_fingerprint"] = sha256_bytes(canonical_json(receipt))
        write_json_exclusive(run_dir / "receipt.json", receipt)
        log(event="complete", receipt=str(run_dir / "receipt.json"), cleanup=cleanup, quality_review="UNREVIEWED")
    except BaseException as exc:
        failure = {
            "utc": datetime.now(timezone.utc).isoformat(),
            "error_type": type(exc).__name__,
            "error": str(exc)[:4000],
            "model_volume": model_volume_name,
            "result_volume": result_volume_name,
            "stage_claimed": stage_claim.exists(),
            "gpu_claimed": gpu_claim.exists(),
            "volumes_retained_for_recovery": True,
            "note": "No retry is permitted by this experiment. Volumes are retained on failure for recovery/inspection; delete manually only after inspecting.",
        }
        try:
            write_json_exclusive(run_dir / "failure.json", failure)
        except FileExistsError:
            pass
        try:
            log(event="failure", **{k: failure[k] for k in ("error_type", "error")})
        finally:
            raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("plan", help="Print the immutable plan and exact cost/time bounds; no remote calls")
    subparsers.add_parser("preflight", help="Verify local pins and authorization template; no remote calls")
    run_parser = subparsers.add_parser("run", help="Validate explicit authorization and execute once")
    run_parser.add_argument("--authorization", type=Path, required=True)
    args = parser.parse_args(argv)

    if args.command == "plan":
        print(json.dumps(plan_document(LocalController.discover()), indent=2, ensure_ascii=False))
        return 0
    if args.command == "preflight":
        print(
            json.dumps(
                preflight_local(LocalController.discover(), check_template=True),
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    if args.command == "run":
        run_experiment(args.authorization)
        return 0
    raise AssertionError(args.command)


if __name__ == "__main__":
    raise SystemExit(main())
