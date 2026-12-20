"""Private Qwen sample. Run as a script in the primary checkout, once per approval."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import time
import wave

import modal


def prepare(volume, once, model, requirements, source):
    import hashlib
    import io
    import os
    from pathlib import Path
    import shutil
    import subprocess
    import sys
    import time
    import urllib.request
    import zipfile

    if not once.put("prepare", True, skip_if_exists=True):
        raise RuntimeError("Duplicate preparation")
    start = time.monotonic()
    root = Path("/models")
    site = Path("/tmp/qwen")
    lock = Path("/tmp/qwen.txt")
    lock.write_text(requirements)
    subprocess.run([sys.executable, "-m", "pip", "--isolated", "install", "--quiet",
                    "--disable-pip-version-check", "--retries", "0", "--no-deps",
                    "--only-binary=:all:", "--require-hashes", "--no-cache-dir",
                    "--target", str(site), "-r", str(lock)], check=True, timeout=140)
    with zipfile.ZipFile(io.BytesIO(source)) as z:
        z.extractall(site)
    # Test the same native interpreter and import order used by the worker.
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, (str(site), os.getenv("PYTHONPATH")))),
               HF_HUB_OFFLINE="1", NUMBA_CACHE_DIR="/tmp/jit")
    subprocess.run([sys.executable, "-B", "-c", """
import soundfile, torch, torchaudio, flash_attn, transformers, accelerate
from qwen_tts import Qwen3TTSModel
assert torch.__version__ == torchaudio.__version__ == '2.6.0+cu124'
assert transformers.__version__ == '4.57.3' and accelerate.__version__ == '1.12.0'
"""], env=env, check=True, timeout=90)
    # A single sequential read replaces thousands of tiny remote package reads.
    bundle = Path(shutil.make_archive("/tmp/packages", "zip", site))
    total = bundle.stat().st_size + sum(f["bytes"] for f in model["files"])
    if total > 5 * 1024**3:
        raise ValueError("Temporary storage budget exceeded")
    shutil.copyfile(bundle, root / "packages.zip")
    for f in model["files"]:
        url = f"https://huggingface.co/{model['repo']}/resolve/{model['revision']}/{f['file']}?download=true"
        dest = root / f["path"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256()
        tmp = Path("/tmp/download")
        with urllib.request.urlopen(url, timeout=65) as stream, tmp.open("wb") as out:
            while block := stream.read(4 << 20):
                if out.tell() + len(block) > f["bytes"]:
                    raise ValueError(f["file"])
                digest.update(block)
                out.write(block)
        if tmp.stat().st_size != f["bytes"] or digest.hexdigest() != f["sha256"]:
            raise ValueError("Invalid publisher file " + f["file"])
        shutil.copyfile(tmp, dest)
        print("Verified", f["file"], flush=True)
    volume.commit()
    return dict(files=len(model["files"]), staged_bytes=total, seconds=time.monotonic()-start)


def speak(once, result, worker, reference, request):
    import hashlib
    import io
    import json
    import os
    from pathlib import Path
    import subprocess
    import sys
    import time
    import zipfile

    if not once.put("speak", True, skip_if_exists=True):
        raise RuntimeError("Duplicate inference")
    start = time.monotonic()
    work = Path("/tmp/voice")
    work.mkdir()
    with zipfile.ZipFile(io.BytesIO(Path("/models/packages.zip").read_bytes())) as z:
        z.extractall(work)
    (work / "qwen_worker.py").write_bytes(worker)
    (work / "reference.wav").write_bytes(reference)
    request.update(reference=str(work / "reference.wav"), checkpoint="/models/checkpoint",
                   output=str(work / "sample.wav"))
    (work / "input.json").write_text(json.dumps(request))
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, (str(work), os.getenv("PYTHONPATH")))),
               HF_HUB_OFFLINE="1", NUMBA_CACHE_DIR="/tmp/jit",
               OMP_NUM_THREADS="2", TOKENIZERS_PARALLELISM="false")
    before = time.monotonic()
    run = subprocess.run([sys.executable, "-B", "qwen_worker.py", "input.json"], cwd=work,
                         env=env, timeout=435, capture_output=True, text=True)
    if run.returncode:
        raise RuntimeError(f"Qwen exited {run.returncode}: {run.stderr[-2500:]}")
    elapsed = time.monotonic()-before
    # Large return values trigger an external blob upload, blocked on this GPU.
    # Persist first so the WAV survives loss of the response or local connection.
    wav = (work / "sample.wav").read_bytes()
    with Path("/result/sample.wav").open("xb") as dest:
        dest.write(wav)
    result.commit()
    meta = json.loads(run.stdout.splitlines()[-1])
    meta.update(worker_seconds=elapsed, seconds=time.monotonic()-start,
                sha256=hashlib.sha256(wav).hexdigest(), size=len(wav))
    print("WAV saved", json.dumps(meta), flush=True)
    return meta


def inputs():
    from first_quality import original
    here = Path(__file__).resolve().parent
    base = here.parents[1]
    runtime = Path("/var/tmp/five-model-workers/qwen3_tts")
    spec = json.loads((here/"auxiliary-runtimes.json").read_bytes())["workers"]["qwen3_tts"]
    model = spec["weights"][0]
    receipt = json.loads((runtime/"runtime-receipt.json").read_bytes())
    if (model["revision"] != "fd4b254389122332181a7c3db7f27e918eec64e3"
            or len(model["files"]) != 11 or receipt["fingerprint"] !=
            "bb365d16d8799d2bf850dcd2245d6b6016f02c6dbb9309f9cd0e3e1ff36d8278"):
        raise ValueError("Wrong checkpoint or receipt")
    for f in model["files"]:
        f["sha256"] = receipt["files"][f["path"]]
    source = subprocess.check_output(["git", "-C", str(runtime/"source"), "archive",
                                      "--format=zip", spec["commit"], "qwen_tts"])
    lock = (runtime/"uv-deps.lock").read_bytes()
    if sha256(lock).hexdigest() != "bcdae94eb22708c7f99a386dd9a145a12f3ccbe87c10f1a272a6a83e084d1f09":
        raise ValueError("Dependency lock changed")
    names = {"transformers", "accelerate", "tokenizers", "huggingface-hub", "safetensors",
             "regex", "sox", "soxr", "einops", "typing-extensions"}
    rows = [r for r in lock.decode().replace("\\\n", "").splitlines() if r.split("==")[0] in names]
    if len(rows) != len(names):
        raise ValueError("Missing dependency")
    intake = json.loads((base/"operator-input/fitness-001-voice-reference.local.json").read_bytes())
    voice = intake["qwen_reference"]
    ref = (base/"library/blobs/sha256/a5"/voice["sha256"]).read_bytes()
    text = intake["voice_transcript"]
    if (voice["approval"] != "APPROVED" or intake["transcript_status"] != "OPERATOR_APPROVED"
            or sha256(ref).hexdigest() != "a57b6a9d0d8b024ed32afbed6446087c1629c9144925945c5eb86bb4a191ef6f"
            or sha256(text.encode()).hexdigest() != "5d6f7fbf6d7bce3b316b752cdc0f3838b77964e9cd84b43e01c5793ca54b33b3"):
        raise ValueError("Voice approval mismatch")
    return (model, "\n".join(rows), source), ((here/"qwen_worker.py").read_bytes(), ref,
            dict(text=original()["dialogue"], transcript=text, language="English"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--approved-until", type=datetime.fromisoformat, required=True)
    parser.add_argument("--prepared-volume-id", help="Reuse verified weights after separate approval")
    args = parser.parse_args()
    expires = args.approved_until
    if expires.tzinfo is None or not 1500 < expires.timestamp()-time.time() <= 7200:
        raise ValueError("Need valid two-hour approval with enough time remaining")
    prep, voice = inputs()
    # Verified hourly rates. Includes 120s startup and 30s cleanup per call,
    # six storage days (including delayed deletion) and $0.002 transfer margin.
    inference = 630*.9626/3600 + .002 + .001
    if inference > .18:
        raise ValueError("Inference exceeds authorization")
    # Reserve $0.04 for the earlier $0.02543318 of metered usage when resuming.
    bound = (.04 if args.prepared_volume_id else 750*.1586/3600) + inference + 5*.09*6/28
    if bound > .35:
        raise ValueError("Exceeds gross authorization")
    name = "qwen-sample-" + expires.astimezone(timezone.utc).strftime("%Y%m%d-%H%M%S")
    out = Path(__file__).resolve().parents[2]/"operator-input"/name
    if args.prepared_volume_id:
        if not (out/"inference.claimed").exists() or (out/"sample.wav").exists():
            raise ValueError("Expected prior call with undelivered audio")
        claim = out/"additional-inference.claimed"
    else:
        out.mkdir(exist_ok=False)
        claim = out/"inference.claimed"
    if claim.exists():
        raise ValueError("Inference already attempted")
    start = time.monotonic()
    def log(**values):
        line = json.dumps(dict(utc=datetime.now(timezone.utc).isoformat(), **values))
        print(line, flush=True)
        with (out/"run.jsonl").open("a") as f:
            f.write(line+"\n")

    def invoke(fn, limit, *args):
        if time.time()+limit >= expires.timestamp():
            raise TimeoutError("Authorization window closing")
        call = fn.spawn(*args)
        try:
            log(call=call.object_id)
            return call.get(timeout=limit)
        except BaseException:
            call.cancel(terminate_containers=True)
            raise

    log(volume=name, gross_bound=bound, revision=prep[0]["revision"])
    if not args.prepared_volume_id:
        modal.Volume.objects.create(name, version=2, environment_name="main")
    vol = modal.Volume.from_name(name, version=2, environment_name="main")
    vol.hydrate()
    if args.prepared_volume_id and vol.object_id != args.prepared_volume_id:
        raise ValueError("Wrong prepared Volume")
    result_name = name + "-audio"
    modal.Volume.objects.create(result_name, version=2, environment_name="main")
    result = modal.Volume.from_name(result_name, version=2, environment_name="main")
    result.hydrate()
    log(audio_volume=result_name, audio_id=result.object_id)
    app = modal.App(name)
    opts = dict(image=modal.Image.from_id("im-w3a4hmYSGme9PCBYHDgFzK"),
                include_source=False, serialized=True, single_use_containers=True,
                retries=0, max_containers=1, startup_timeout=120, cpu=(2, 2))
    if not args.prepared_volume_id:
        cpu = app.function(**opts, memory=(8192, 8192), volumes={"/models":vol}, timeout=600)(prepare)
    gpu = app.function(**opts, gpu="L4", memory=(16384, 16384), block_network=True, timeout=480,
                       volumes={"/models":vol.with_mount_options(read_only=True), "/result":result})(speak)
    with modal.enable_output(), modal.Dict.ephemeral(environment_name="main") as once, app.run(environment_name="main"):
        log(app=app.app_id)
        if not args.prepared_volume_id:
            log(prepared=invoke(cpu, 720, vol, once, *prep))
        claim.touch(exist_ok=False)
        meta = invoke(gpu, 600, once, result, *voice)
        log(result=meta)
    wav = b"".join(result.read_file("sample.wav"))
    if len(wav) != meta["size"] or sha256(wav).hexdigest() != meta["sha256"]:
        raise ValueError("Transfer mismatch, server copy retained")
    with wave.open(io.BytesIO(wav)) as src:
        n = src.getnframes()
        if ((src.getnchannels(), src.getsampwidth(), src.getframerate()) != (1, 3, 24000)
                or n != meta["samples"] or n < 24000 or len(src.readframes(n)) != 3*n):
            raise ValueError("Invalid WAV, preserved for recovery")
    with (out/"sample.wav").open("xb") as f:
        f.write(wav)
    if sha256((out/"sample.wav").read_bytes()).hexdigest() != meta["sha256"]:
        raise IOError("Local save mismatch, server copy retained")
    log(duration=n/24000, sha256=meta["sha256"], path=str(out/"sample.wav"))
    modal.Volume.objects.delete(result_name, environment_name="main")
    modal.Volume.objects.delete(name, environment_name="main")
    log(volume_deleted=True, elapsed=time.monotonic()-start)


if __name__ == "__main__":
    main()
