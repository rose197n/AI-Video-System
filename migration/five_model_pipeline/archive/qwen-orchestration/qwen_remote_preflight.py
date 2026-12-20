"""Verify the remotely assembled, hash-locked Qwen CPU runtime before deployment."""

import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-receipt", default="/opt/qwen/runtime-receipt.json")
    parser.add_argument("--dependency-review", default="/opt/qwen/deps-reviewed.json")
    parser.add_argument("--dependency-lock", default="/opt/qwen/uv-deps.lock")
    parser.add_argument("--source-root", default="/opt/qwen/source")
    parser.add_argument("--sox-root", default="/opt/qwen/sox-root")
    parser.add_argument("--ffmpeg", default="/opt/qwen/ffmpeg")
    parser.add_argument("--sox-sha256", required=True)
    return parser.parse_args()


def main():
    args = parse_args()
    runtime = json.loads(Path(args.runtime_receipt).read_text(encoding="utf-8"))
    review_path = Path(args.dependency_review)
    review = json.loads(review_path.read_text(encoding="utf-8"))
    if sha256(review_path) != runtime["dependency_locks"]["worker"]:
        raise ValueError("Remote dependency review differs from the verified receipt")
    if sha256(args.dependency_lock) != review["resolved_lock_sha256"]:
        raise ValueError("Remote requirements lock differs from the reviewed lock")
    expected = review["installed_distributions"]
    if expected != runtime["cpu_probe"]["versions"]:
        raise ValueError("Dependency receipt and runtime package versions disagree")

    if tuple(sys.version_info[:3]) != (3, 11, 18):
        raise RuntimeError(f"Unexpected remote Python version: {sys.version}")
    installed = {
        normalize(dist.metadata["Name"]): dist.version
        for dist in importlib.metadata.distributions()
        if dist.metadata.get("Name")
    }
    mismatches = {
        name: (version, installed.get(normalize(name)))
        for name, version in expected.items()
        if installed.get(normalize(name)) != version
    }
    if mismatches:
        raise RuntimeError(f"Remote dependency closure mismatch: {mismatches}")

    sox_root = Path(args.sox_root).resolve(strict=True)
    sox = sox_root / "usr/bin/sox"
    if not sox.is_file() or sha256(sox) != args.sox_sha256:
        raise ValueError("Remote SoX binary failed its SHA-256 guard")
    ffmpeg = Path(args.ffmpeg).resolve(strict=True)
    if sha256(ffmpeg) != runtime["ffmpeg_sha256"]:
        raise ValueError("Remote FFmpeg binary failed its SHA-256 guard")
    runtime_env = dict(os.environ)
    sox_library_dirs = (
        sox_root / "usr/lib/x86_64-linux-gnu",
        sox_root / "usr/lib/x86_64-linux-gnu/pulseaudio",
    )
    runtime_env["PATH"] = os.pathsep.join(
        [str(sox.parent), str(ffmpeg.parent), runtime_env.get("PATH", "")]
    )
    runtime_env["LD_LIBRARY_PATH"] = os.pathsep.join(
        [str(path) for path in sox_library_dirs] +
        ([runtime_env["LD_LIBRARY_PATH"]]
         if runtime_env.get("LD_LIBRARY_PATH") else [])
    )
    os.environ.update({
        "PATH": runtime_env["PATH"],
        "LD_LIBRARY_PATH": runtime_env["LD_LIBRARY_PATH"],
    })
    source_root = Path(args.source_root).resolve(strict=True)
    sys.path.insert(0, str(source_root))

    import flash_attn
    import qwen_tts
    import soundfile
    import torch
    import torchaudio

    source_file = source_root / "qwen_tts/inference/qwen3_tts_model.py"
    if sha256(source_file) != runtime["files"]["qwen_tts/inference/qwen3_tts_model.py"]:
        raise ValueError("Remote pinned Qwen source failed its SHA-256 guard")
    if not Path(qwen_tts.__file__).resolve().is_relative_to(source_root):
        raise RuntimeError("Qwen imported from outside the pinned source checkout")
    if torch.__version__ != expected["torch"] or torchaudio.__version__ != expected["torchaudio"]:
        raise RuntimeError("Remote PyTorch CUDA package versions differ from the receipt")
    if importlib.metadata.version("flash-attn").split("+", 1)[0] != expected["flash-attn"]:
        raise RuntimeError("Remote FlashAttention version differs from the receipt")
    if not soundfile.__file__:
        raise RuntimeError("SoundFile failed to import")

    ffmpeg_result = subprocess.run(
        [str(ffmpeg), "-version"], text=True, capture_output=True,
        timeout=15, check=False,
    )
    if ffmpeg_result.returncode or "ffmpeg version" not in ffmpeg_result.stdout.lower():
        raise RuntimeError(f"Remote FFmpeg preflight failed: {ffmpeg_result.stderr[-1000:]}")

    sox_result = subprocess.run(
        [str(sox), "--version"], env=runtime_env, text=True,
        capture_output=True, timeout=15, check=False,
    )
    sox_receipt = json.loads(
        (Path(args.runtime_receipt).parent / "sox-receipt.json").read_text(
            encoding="utf-8"
        )
    )
    if sox_result.returncode or sox_receipt["tool"].strip() not in sox_result.stdout:
        raise RuntimeError(f"Remote SoX preflight failed: {sox_result.stderr[-1000:]}")

    checked = subprocess.run(
        [sys.executable, "-m", "pip", "check"],
        text=True, capture_output=True, timeout=30, check=False,
    )
    if checked.returncode:
        raise RuntimeError(f"Remote pip check failed: {checked.stdout}{checked.stderr}")

    print(json.dumps({
        "status": "verified",
        "python": sys.version.split()[0],
        "distribution_count": len(expected),
        "source_sha256": runtime["files"]["qwen_tts/inference/qwen3_tts_model.py"],
        "ffmpeg_sha256": runtime["ffmpeg_sha256"],
        "sox": sox_result.stdout.strip(),
        "flash_attn": importlib.metadata.version("flash-attn"),
        "torch": torch.__version__,
        "torchaudio": torchaudio.__version__,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
