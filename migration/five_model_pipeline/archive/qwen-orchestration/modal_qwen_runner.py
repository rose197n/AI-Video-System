"""One-shot, authorization-gated Qwen3-TTS inference on a single Modal L4."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile

import modal

ROOT = Path(__file__).resolve().parents[2]
PIPELINE_DIR = ROOT / "migration" / "five_model_pipeline"
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

import first_quality
import pipeline as p

QWEN_ROOT = Path(os.environ.get(
    "FIVE_MODEL_QWEN_ROOT", "/var/tmp/five-model-workers/qwen3_tts"
)).resolve()
QWEN_VENV = QWEN_ROOT / "venv"
QWEN_PYTHON = QWEN_VENV / "bin" / "python"
QWEN_SOURCE = QWEN_ROOT / "source"
SOX_ROOT = QWEN_ROOT / "sox-root"
SOX_RECEIPT = QWEN_ROOT / "sox-receipt.json"
DEPENDENCY_REVIEW = QWEN_ROOT / "deps-reviewed.json"
DEPENDENCY_LOCK = QWEN_ROOT / "uv-deps.lock"
QWEN_EVIDENCE = QWEN_ROOT / "evidence.json"
FFMPEG = Path(
    "/var/tmp/longcat-python311-vpqcyhgf/venv/lib/python3.11/site-packages/"
    "imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v7.0.2"
)
RUNTIME_RECEIPT = QWEN_ROOT / "runtime-receipt.json"
WORKER_SCRIPT = PIPELINE_DIR / "qwen_worker.py"
REMOTE_PREFLIGHT_SCRIPT = PIPELINE_DIR / "qwen_remote_preflight.py"
FLASH_ATTN_REQUIREMENTS = PIPELINE_DIR / "qwen-modal-flash-attn.txt"
INTAKE = ROOT / "operator-input" / "fitness-001-voice-reference.local.json"
LIBRARY_ROOT = ROOT / "library"
VOLUME_NAME = "qwen-first-sample-checkpoint-v1"
MODAL_ENVIRONMENT = "main"
MODEL_MOUNT = "/models"
MODEL_PATH = f"{MODEL_MOUNT}/checkpoint"
REMOTE_BASE_IMAGE = (
    "ubuntu@sha256:59ece4bf6b7ecc5850550e13c2703fd252715fa4b0108bddb402651f68274c4c"
)
REMOTE_PYTHON_VERSION = "3.11.18"
REMOTE_SOURCE_ROOT = "/models/runtime/source"
REMOTE_SOX_ROOT = "/models/runtime"
REMOTE_FFMPEG = "/models/runtime/bin/ffmpeg"
REMOTE_WORKER_SCRIPT = "/models/runtime/qwen_worker.py"
REMOTE_RUNTIME_RECEIPT = "/opt/qwen/runtime-receipt.json"
REMOTE_DEPENDENCY_REVIEW = "/opt/qwen/deps-reviewed.json"
REMOTE_DEPENDENCY_LOCK = "/opt/qwen/uv-deps.lock"
REMOTE_SOX_RECEIPT = "/opt/qwen/sox-receipt.json"
REMOTE_PREFLIGHT_SCRIPT_PATH = "/opt/qwen/qwen_remote_preflight.py"
FLASH_ATTENTION_RELEASE_URL = (
    "https://github.com/Dao-AILab/flash-attention/releases/download/v2.7.4.post1/"
    "flash_attn-2.7.4.post1%2Bcu12torch2.6cxx11abiFALSE-cp311-cp311-linux_x86_64.whl"
)
EXPECTED_SOX_BINARY_SHA256 = (
    "c09a8e78f382bd253cef3dc4ef2eed16169e6d4eea8fc993e8b25f643d1007bb"
)
MODEL_REVISION = "fd4b254389122332181a7c3db7f27e918eec64e3"
EXPECTED_SOURCE_COMMIT = "022e286b98fbec7e1e916cb940cdf532cd9f488e"
PINNED_SOURCE_FILE = "qwen_tts/inference/qwen3_tts_model.py"
EXPECTED_RUNTIME_FINGERPRINT = (
    "bb365d16d8799d2bf850dcd2245d6b6016f02c6dbb9309f9cd0e3e1ff36d8278"
)
EXPECTED_SCRIPT_ARCHIVE_SHA256 = (
    "4d3275a114fa18ad1f6d20c3429961e71cbae9baf5ef9303e1d8db2ea4e4db13"
)
EXPECTED_REFERENCE_SHA256 = (
    "a57b6a9d0d8b024ed32afbed6446087c1629c9144925945c5eb86bb4a191ef6f"
)
EXPECTED_TRANSCRIPT_SHA256 = (
    "5d6f7fbf6d7bce3b316b752cdc0f3838b77964e9cd84b43e01c5793ca54b33b3"
)
EXPECTED_VOLUME_BYTES = 4_544_170_364
TOTAL_CAP_USD = Decimal("0.20")
COMPONENT_CAPS_USD = {
    "setup": Decimal("0.03"),
    "storage": Decimal("0.06"),
    "inference": Decimal("0.10"),
    "egress": Decimal("0.01"),
}
PRODUCTION_RESERVE_USD = Decimal("20.00")
MAX_OUTPUT_BYTES = 16 * 1024 * 1024


def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _record(conn, identifier, kind):
    row = conn.execute(
        "SELECT kind,payload,payload_sha256 FROM records WHERE id=?", (identifier,)
    ).fetchone()
    if row is None or row[0] != kind:
        raise ValueError(f"Required {kind} record is missing: {identifier}")
    if hashlib.sha256(row[1].encode("utf-8")).hexdigest() != row[2]:
        raise ValueError(f"Corrupt production record: {identifier}")
    return json.loads(row[1])


def _approved_transcript(conn, reference_id, reference_sha256, transcript, transcript_sha256):
    transcript_id = f"voice_transcript_{transcript_sha256}"
    record = _record(conn, transcript_id, "voice_transcript")
    if (record.get("reference_id") != reference_id or
            record.get("reference_sha256") != reference_sha256 or
            record.get("transcript") != transcript or
            record.get("transcript_sha256") != transcript_sha256 or
            record.get("usage") != "VOICE_REFERENCE_ONLY"):
        raise ValueError("Transcript record does not match the approved request")
    rows = conn.execute(
        "SELECT id,payload,payload_sha256 FROM records "
        "WHERE kind='approval' ORDER BY seq"
    ).fetchall()
    approvals = []
    for row in rows:
        if hashlib.sha256(row[1].encode("utf-8")).hexdigest() != row[2]:
            raise ValueError(f"Corrupt approval record: {row[0]}")
        approval = json.loads(row[1])
        if (approval.get("target_id") == transcript_id and
                approval.get("target_kind") == "voice_transcript"):
            approvals.append(approval)
    if len(approvals) != 1:
        raise ValueError("Exactly one transcript-specific approval is required")
    return record


def build_request():
    if p.sha256(first_quality.ARCHIVE) != EXPECTED_SCRIPT_ARCHIVE_SHA256:
        raise ValueError("The sealed original script archive changed")
    source = first_quality.original()
    intake = _read_json(INTAKE)
    reference = intake.get("qwen_reference", {})
    transcript = intake.get("voice_transcript")
    evidence = intake.get("transcript_evidence", {})
    if intake.get("transcript_status") != "OPERATOR_APPROVED":
        raise ValueError("The embedded voice transcript is not operator-approved")
    transcript_sha256 = hashlib.sha256(
        transcript.encode("utf-8") if isinstance(transcript, str) else b""
    ).hexdigest()
    if (reference.get("sha256") != EXPECTED_REFERENCE_SHA256 or
            reference.get("approval") != "APPROVED" or
            reference.get("usage") != "VOICE_REFERENCE_ONLY" or
            transcript_sha256 != EXPECTED_TRANSCRIPT_SHA256 or
            evidence.get("approval") != "OPERATOR_APPROVED" or
            evidence.get("usage") != "VOICE_REFERENCE_ONLY" or
            evidence.get("transcript_sha256") != transcript_sha256 or
            evidence.get("approved_reference_id") != reference.get("id") or
            evidence.get("approved_reference_sha256") != reference.get("sha256")):
        raise ValueError("Voice reference or transcript provenance changed")

    db_path = LIBRARY_ROOT / "memory.sqlite3"
    uri = f"file:{db_path.as_posix()}?mode=ro"
    with sqlite3.connect(uri, uri=True) as conn:
        conn.row_factory = sqlite3.Row
        stored_reference = _record(conn, reference["id"], "reference")
        if (stored_reference.get("asset", {}).get("sha256") != reference["sha256"] or
                stored_reference.get("scope") != "identity" or
                "voice" not in stored_reference.get("roles", [])):
            raise ValueError("Registered reference does not match the approved voice asset")
        old_approvals = conn.execute(
            "SELECT payload,payload_sha256 FROM records "
            "WHERE kind='approval' ORDER BY seq"
        ).fetchall()
        if not any(
                json.loads(row[0]).get("target_id") == reference["id"] and
                json.loads(row[0]).get("target_kind") == "reference"
                for row in old_approvals
                if hashlib.sha256(row[0].encode("utf-8")).hexdigest() == row[1]):
            raise ValueError("The registered voice reference has no intact approval record")
        transcript_record = _approved_transcript(
            conn, reference["id"], reference["sha256"], transcript, transcript_sha256
        )
        if transcript_record["source_evidence"].get(
                "independent_word_for_word_verification") != "INCOMPLETE":
            raise ValueError("Transcript provenance must retain its independent-verification limitation")

    reference_path = (
        LIBRARY_ROOT / "blobs" / "sha256" / reference["sha256"][:2] / reference["sha256"]
    )
    if (not reference_path.is_file() or
            _file_sha256(reference_path) != reference["sha256"]):
        raise ValueError("Registered voice reference bytes failed the SHA-256 guard")

    runtime = _read_json(RUNTIME_RECEIPT)
    if (runtime.get("fingerprint") != EXPECTED_RUNTIME_FINGERPRINT or
            runtime.get("gpu_verified") is not False or
            runtime.get("source_commit") != EXPECTED_SOURCE_COMMIT or
            Path(runtime.get("root", "")).resolve() != QWEN_SOURCE.resolve() or
            Path(runtime.get("python", "")).resolve() != QWEN_PYTHON.resolve()):
        raise ValueError("Existing Qwen runtime receipt differs from the verified receipt")
    source_digest = runtime.get("files", {}).get(PINNED_SOURCE_FILE)
    if (not isinstance(source_digest, str) or
            _file_sha256(QWEN_SOURCE / PINNED_SOURCE_FILE) != source_digest):
        raise ValueError("Pinned Qwen source file differs from its runtime receipt")
    source_status = subprocess.run(
        ["git", "-C", str(QWEN_SOURCE), "status", "--porcelain",
         "--untracked-files=all", "--", "qwen_tts"],
        text=True, capture_output=True, check=False,
    )
    if source_status.returncode or source_status.stdout.strip():
        raise ValueError("Pinned Qwen source package has uncommitted changes")
    artifacts = {}
    for relative, digest in runtime.get("files", {}).items():
        path = Path(relative)
        if path.parts and path.parts[0] == "checkpoint":
            if (path.is_absolute() or ".." in path.parts or
                    not re.fullmatch(r"[0-9a-f]{64}", digest)):
                raise ValueError("Invalid checkpoint artifact manifest")
            artifacts[relative] = digest
    if not artifacts:
        raise ValueError("Qwen runtime receipt has no checkpoint artifact hashes")
    asset_bytes = sum((QWEN_SOURCE / relative).stat().st_size for relative in artifacts)
    if asset_bytes != EXPECTED_VOLUME_BYTES:
        raise ValueError("Local Qwen checkpoint size differs from the verified asset receipt")

    # The source transcript file is intentionally not read: its recorded SHA is
    # preserved, while independent word-for-word verification remains incomplete.
    request = {
        "schema": "qwen3-tts-one-shot.v1",
        "model_id": "qwen3_tts",
        "model_revision": MODEL_REVISION,
        "runtime_fingerprint": runtime["fingerprint"],
        "voice_reference_id": reference["id"],
        "voice_reference_sha256": reference["sha256"],
        "voice_transcript_record_id": transcript_record["id"],
        "voice_transcript_sha256": transcript_sha256,
        "transcript": transcript,
        "script_archive_sha256": EXPECTED_SCRIPT_ARCHIVE_SHA256,
        "dialogue": source["dialogue"],
        "dialogue_sha256": p.fingerprint(source["dialogue"]),
        "language": "English",
        "language_basis": "inferred from the approved English transcript and unchanged script",
        "checkpoint_artifacts": artifacts,
        "volume_name": VOLUME_NAME,
        "modal_environment": MODAL_ENVIRONMENT,
        "model_path": MODEL_PATH,
    }
    request["job_fingerprint"] = p.fingerprint(request)
    return request, reference_path.read_bytes(), artifacts


def _money(value, name):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{name} must be a decimal amount") from None
    if not amount.is_finite() or amount < 0:
        raise ValueError(f"{name} must be a finite nonnegative amount")
    return amount


def validate_authorization(authorization, request):
    if authorization.get("schema") != "qwen-modal-authorization.v1":
        raise ValueError("Unsupported authorization schema")
    for field in ("authorization_id", "operator", "approval_evidence",
                  "balance_evidence", "balance_checked_at_utc"):
        value = authorization.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Authorization field is required: {field}")
    if authorization.get("approved") is not True:
        raise ValueError("Explicit operator approval is required")
    if authorization.get("job_fingerprint") != request["job_fingerprint"]:
        raise ValueError("Authorization is for a different Qwen job")
    if authorization.get("modal_environment") != MODAL_ENVIRONMENT:
        raise ValueError("Authorization must target the verified Modal environment 'main'")
    if authorization.get("gpu") != "L4" or authorization.get("attempts") != 1:
        raise ValueError("Authorization must be limited to one L4 inference attempt")
    if authorization.get("retries") != 0:
        raise ValueError("Automatic retries must remain disabled")
    for field in ("allow_model_asset_upload", "allow_reference_audio_upload",
                  "allow_script_and_transcript_upload", "allow_one_inference",
                  "allow_delete_new_volume_after_attempt",
                  "accept_modal_data_handling", "acknowledge_no_hard_spend_cap"):
        if authorization.get(field) is not True:
            raise ValueError(f"Explicit authorization is required for {field}")
    if authorization.get("commercial_use") is not False:
        raise ValueError("This runner is restricted to private, non-commercial evaluation")

    checked_at = datetime.fromisoformat(
        authorization["balance_checked_at_utc"].replace("Z", "+00:00")
    )
    if checked_at.tzinfo is None:
        raise ValueError("Balance check timestamp must include a timezone")
    age = datetime.now(timezone.utc) - checked_at.astimezone(timezone.utc)
    if age < -timedelta(seconds=30) or age > timedelta(minutes=15):
        raise ValueError("Modal balance confirmation must be no more than 15 minutes old")

    available = _money(authorization.get("available_credits_usd"), "available_credits_usd")
    if _money(authorization.get("production_reserve_usd"), "production_reserve_usd") != \
            PRODUCTION_RESERVE_USD:
        raise ValueError("The protected production reserve must remain $20.00")
    if _money(authorization.get("total_cap_usd"), "total_cap_usd") != TOTAL_CAP_USD:
        raise ValueError("The single-attempt gross authorization cap must be $0.20")
    for component, cap in COMPONENT_CAPS_USD.items():
        if _money(authorization.get(f"{component}_cap_usd"), f"{component}_cap_usd") != cap:
            raise ValueError(f"The {component} budget cap must be ${cap}")
    if available < PRODUCTION_RESERVE_USD + TOTAL_CAP_USD:
        raise ValueError("Confirmed available credits do not preserve the $20 reserve")
    return authorization["authorization_id"]


def _build_image():
    return modal.Image.from_id("im-w3a4hmYSGme9PCBYHDgFzK")


def _verify_remote_build_inputs():
    runtime = _read_json(RUNTIME_RECEIPT)
    review = _read_json(DEPENDENCY_REVIEW)
    evidence = _read_json(QWEN_EVIDENCE)
    flash_lock = _read_json(PIPELINE_DIR / "auxiliary-runtimes.json")

    if (runtime.get("fingerprint") != EXPECTED_RUNTIME_FINGERPRINT or
            runtime.get("source_commit") != EXPECTED_SOURCE_COMMIT or
            runtime.get("cpu_probe", {}).get("python") != REMOTE_PYTHON_VERSION):
        raise ValueError("Qwen runtime receipt differs from the verified runtime")
    if runtime.get("dependency_locks", {}).get("worker") != _file_sha256(DEPENDENCY_REVIEW):
        raise ValueError("Qwen dependency review differs from the runtime receipt")
    if review.get("installed_distributions") != runtime.get("cpu_probe", {}).get("versions"):
        raise ValueError("Qwen reviewed package versions differ from the runtime receipt")
    if review.get("resolved_lock_sha256") != _file_sha256(DEPENDENCY_LOCK):
        raise ValueError("Qwen remote dependency lock differs from the reviewed lock")
    if (_file_sha256(QWEN_PYTHON) != runtime.get("python_sha256") or
            Path(runtime.get("python", "")).resolve() != QWEN_PYTHON.resolve()):
        raise ValueError("Local Qwen interpreter differs from the verified runtime")
    if (Path(runtime.get("root", "")).resolve() != QWEN_SOURCE.resolve() or
            _file_sha256(QWEN_SOURCE / PINNED_SOURCE_FILE) !=
            runtime.get("files", {}).get(PINNED_SOURCE_FILE)):
        raise ValueError("Pinned Qwen source differs from the verified runtime")

    source_status = subprocess.run(
        ["git", "-C", str(QWEN_SOURCE), "status", "--porcelain",
         "--untracked-files=all", "--", "qwen_tts"],
        text=True, capture_output=True, check=False,
    )
    if source_status.returncode or source_status.stdout.strip():
        raise ValueError("Pinned Qwen source package has uncommitted changes")

    flash_sha256 = flash_lock.get("flash_attention_wheel_sha256")
    flash_wheel = Path(evidence.get("flash_attention_wheel_path", ""))
    if (not re.fullmatch(r"[0-9a-f]{64}", str(flash_sha256)) or
            not flash_wheel.is_file() or _file_sha256(flash_wheel) != flash_sha256):
        raise ValueError("Local FlashAttention wheel differs from its verified hash")
    flash_requirement = " ".join(
        line.strip().rstrip("\\")
        for line in FLASH_ATTN_REQUIREMENTS.read_text(encoding="utf-8").splitlines()
    )
    if (f"flash-attn @ {FLASH_ATTENTION_RELEASE_URL}" not in flash_requirement or
            f"--hash=sha256:{flash_sha256}" not in flash_requirement or
            flash_sha256 !=
            "58853b28a5a926cae14402bfd8d4d93a45ebf8f9e79533f37ab09d0d77a99c05"):
        raise ValueError("Remote FlashAttention requirement is not the verified wheel")

    if (not FFMPEG.is_file() or
            _file_sha256(FFMPEG) != runtime.get("ffmpeg_sha256")):
        raise ValueError("FFmpeg binary differs from the verified runtime receipt")
    ffmpeg_result = subprocess.run(
        [str(FFMPEG), "-version"], text=True, capture_output=True,
        timeout=15, check=False,
    )
    if ffmpeg_result.returncode or "ffmpeg version" not in ffmpeg_result.stdout.lower():
        raise RuntimeError("FFmpeg binary failed its local runtime check")
    sox_binary = SOX_ROOT / "usr/bin/sox"
    if (not sox_binary.is_file() or
            _file_sha256(sox_binary) != EXPECTED_SOX_BINARY_SHA256):
        raise ValueError("SoX binary differs from its verified local build input")
    sox_env = dict(os.environ)
    sox_env["LD_LIBRARY_PATH"] = os.pathsep.join(
        str(path) for path in (
            SOX_ROOT / "usr/lib/x86_64-linux-gnu",
            SOX_ROOT / "usr/lib/x86_64-linux-gnu/pulseaudio",
        )
    )
    sox_result = subprocess.run(
        [str(sox_binary), "--version"], env=sox_env, text=True,
        capture_output=True, timeout=15, check=False,
    )
    sox_receipt = _read_json(SOX_RECEIPT)
    if (sox_result.returncode or
            sox_receipt.get("tool", "").strip() not in sox_result.stdout):
        raise ValueError("SoX runtime differs from its verified receipt")
    if not REMOTE_PREFLIGHT_SCRIPT.is_file() or not WORKER_SCRIPT.is_file():
        raise FileNotFoundError("Qwen remote preflight or worker script is missing")
    return runtime


def run_qwen_once(request, reference_audio, artifacts):
    import hashlib as remote_hashlib
    import json as remote_json
    import os as remote_os
    from pathlib import Path as RemotePath
    import subprocess as remote_subprocess
    import sys as remote_sys
    import tempfile as remote_tempfile
    import wave as remote_wave

    if request.get("volume_name") != VOLUME_NAME or request.get("model_path") != MODEL_PATH:
        raise ValueError("Unexpected Qwen model volume or checkpoint path")
    if remote_hashlib.sha256(reference_audio).hexdigest() != request["voice_reference_sha256"]:
        raise ValueError("Uploaded reference audio failed its SHA-256 guard")
    if artifacts != request["checkpoint_artifacts"]:
        raise ValueError("Checkpoint manifest differs from the approved request")

    for relative, expected in artifacts.items():
        path = RemotePath(MODEL_MOUNT) / relative
        if not path.is_file():
            raise FileNotFoundError(f"Missing staged Qwen checkpoint file: {relative}")
        digest = remote_hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != expected:
            raise ValueError(f"Staged Qwen checkpoint hash mismatch: {relative}")
    config = RemotePath(MODEL_PATH) / "config.json"
    if not config.is_file():
        raise FileNotFoundError("Qwen checkpoint config is missing from the read-only volume")

    python = remote_sys.executable
    env = dict(remote_os.environ)
    env["PYTHONPATH"] = remote_os.pathsep.join((REMOTE_SOURCE_ROOT, "/models/runtime/site"))
    env["PATH"] = str(RemotePath(REMOTE_FFMPEG).parent) + remote_os.pathsep + env.get("PATH", "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONNOUSERSITE"] = "1"
    env["HF_HUB_OFFLINE"] = "1"
    env["TRANSFORMERS_OFFLINE"] = "1"
    env["HF_DATASETS_OFFLINE"] = "1"
    runtime_check = (
        "import torch, qwen_tts; "
        "assert torch.cuda.is_available(); "
        "name=torch.cuda.get_device_name(0); "
        "assert 'L4' in name, name; "
        "print(name)"
    )
    check = remote_subprocess.run(
        [python, "-S", "-c", runtime_check], env=env, text=True,
        capture_output=True, timeout=30, check=False,
    )
    if check.returncode:
        raise RuntimeError(f"Qwen GPU runtime preflight failed: {check.stderr[-2000:]}")
    gpu_name = check.stdout.strip().splitlines()[-1]

    with remote_tempfile.TemporaryDirectory(prefix="qwen-one-shot-") as temp:
        temp = RemotePath(temp)
        reference_path = temp / "reference.wav"
        reference_path.write_bytes(reference_audio)
        output_path = temp / "qwen-sample.wav"
        request_path = temp / "request.json"
        worker_request = {
            "checkpoint": MODEL_PATH,
            "reference": str(reference_path),
            "transcript": request["transcript"],
            "text": request["dialogue"],
            "language": request["language"],
            "output": str(output_path),
        }
        request_path.write_text(
            remote_json.dumps(worker_request, ensure_ascii=False),
            encoding="utf-8",
        )
        try:
            completed = remote_subprocess.run(
                [python, "-S", REMOTE_WORKER_SCRIPT, str(request_path)],
                env=env, text=True, capture_output=True, timeout=170, check=False,
            )
        except remote_subprocess.TimeoutExpired as exc:
            raise TimeoutError("Qwen inference exceeded its 170-second subprocess limit") from exc
        if completed.returncode:
            raise RuntimeError(f"Qwen worker failed: {completed.stderr[-4000:]}")
        worker_receipt = remote_json.loads(completed.stdout.strip().splitlines()[-1])
        if not output_path.is_file() or output_path.stat().st_size > MAX_OUTPUT_BYTES:
            raise ValueError("Qwen output is missing or exceeds the 16 MiB response limit")
        with remote_wave.open(str(output_path), "rb") as stream:
            if (stream.getnchannels() != 1 or stream.getsampwidth() != 3 or
                    stream.getframerate() != worker_receipt.get("sample_rate") or
                    stream.getnframes() != worker_receipt.get("samples")):
                raise ValueError("Qwen output is not the expected mono PCM-24 WAV")
        return {
            "wav": output_path.read_bytes(),
            "worker": worker_receipt,
            "gpu_name": gpu_name,
            "job_fingerprint": request["job_fingerprint"],
        }


def _exclusive_write(path, data):
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        path.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    raise SystemExit("Use modal_qwen_volume.py. The remote image-build entry point is retired.")
