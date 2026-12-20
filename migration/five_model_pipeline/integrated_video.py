"""Run one approved first_quality LongCat job with the existing CP2 image."""
import json
from pathlib import Path
import sys
import time


def mounted_job(job, sources, once, *, verified=None, output=None):
    """Verify the read-only model mount on CPU, then use it on both CP ranks."""
    import json
    import os
    from pathlib import Path
    import shutil
    import sys
    import tempfile
    import time

    started = time.monotonic()
    phase = "verify" if verified is None else "generate"
    if not once.put(phase, True, skip_if_exists=True):
        raise ValueError("Duplicate invocation")
    os.environ["PYTHONPATH"] = "/opt:" + os.getenv("PYTHONPATH", "")
    sys.path.insert(0, "/opt")
    import pipeline as p
    for path, digest in sources.items():
        if p.sha256(Path("/opt") / path) != digest:
            raise ValueError("Mounted source mismatch: " + path)
    import longcat15 as lc
    model_args = {}
    deadline = 735
    if job.get("options"):
        import source_trial
        source_trial.check_runner(lc, job)
        model_args["run_model"] = source_trial.masked_ranks
        deadline = source_trial.GPU_TIMEOUT - 10
    from preflight.step3c4.models import manifest
    from stage4.verifier import _target
    model_list = Path("/opt/step3c4/models.json")
    if p.sha256(model_list) != job["runtime"]["manifest_sha256"]:
        raise ValueError("Model manifest changed")
    def inventory():
        rows = []
        for item in manifest(model_list)["files"]:
            stat = _target("/models", "models/" + item["destination"]).stat()
            if stat.st_size != item["bytes"]:
                raise ValueError("Model file changed")
            rows.append([stat.st_size, stat.st_mtime_ns])
        return p.fingerprint(rows)
    print(phase, os.environ.get("MODAL_TASK_ID"), flush=True)
    if verified is None:
        import torch, flash_attn, av
        if torch.cuda.is_available() or torch.__version__ != "2.6.0+cu124":
            raise ValueError("Unexpected CPU runtime")
        rt = p.read("/opt/step3c4/runtime-imports.json")
        if rt["runtime_fingerprint"] != job["runtime"]["runtime_fingerprint"]:
            raise ValueError("Runtime changed")
        lc.media.check_tools(job["runtime"]["ffmpeg_sha256"])
        runner = Path(lc.media.RUNNER)
        lc.cp_runner.cp_sources(runner.read_bytes(), (runner.parent/
            "longcat_video/pipeline_longcat_video_avatar.py").read_bytes())
        face, audio = map(Path, (job["local_paths"]["portrait"], job["local_paths"]["speech"]))
        lc.media.decode_reference(face, p.inspect_png(face))
        p.inspect_wave(audio, exact=True)
        for k, path in job["local_paths"].items():
            if p.sha256(path) != job["inputs"][k]["sha256"]:
                raise ValueError("Input mismatch")
        before = inventory()
        check = lc.verify_cached_models(job)
        if inventory() != before:
            raise ValueError("Cache changed during verification")
        return dict(verification=check, inventory=before, seconds=time.monotonic()-started)

    if inventory() != verified["inventory"] or not verified["verification"]["verified"]:
        raise ValueError("Read-only cache changed after CPU verification")
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        try:
            receipt = lc.generate(job, root, started + deadline,
                                  verify_models=lambda _: verified["verification"], **model_args)
            if model_args:
                receipt.update(options=job["options"], job_fingerprint=job["fingerprint"])
        finally:
            # Save any completed native render even on a later export error.
            for name in lc.media.OUTPUTS:
                path = root / name
                if path.is_file() and 0 < path.stat().st_size <= lc.media.OUTPUT_LIMIT:
                    shutil.copyfile(path, Path("/result") / name)
            output.commit()
        receipt.update(task=os.environ.get("MODAL_TASK_ID"), seconds=time.monotonic()-started)
        return receipt


def main(directory):
    from decimal import Decimal
    from datetime import datetime, timezone
    import modal
    import adapters
    import pipeline as p
    from production import Catalog
    import longcat15 as lc
    from stage5.core import source_mounts
    from stage4.backend import checked_mount

    job = p.read(directory/"video-job.json")
    auth = p.read(directory/"authorization.json")
    plan = p.read(lc.LOCAL_CP2/"plans/first.local.json")
    if plan["fingerprint"] != job["model"]["benchmark_fingerprint"] or any(
            plan[k] != v for k,v in job["runtime"].items()):
        raise ValueError("CP2 runtime mismatch")
    startup = 36
    limit, ceiling, floor = 745, 2.80, Decimal(20)
    modules = ["longcat15.py", "pipeline.py"]
    if job.get("options"):
        import source_trial
        floor = source_trial.admission(directory, job, auth)
        limit, ceiling = source_trial.GPU_TIMEOUT, float(source_trial.CEILING)
        modules.append("source_trial.py")
    seconds = adapters.authorize_worker(job, job["runtime"], auth, startup_seconds=startup,
                                        reserve=floor)
    # 2 CPU / 8 GiB for verification, then CP2 at its original allocation.
    # Include startup, 30 s cleanup each, retrieval and storage.
    bound = (390*0.1586 + (seconds+startup+30)*12.2172)/3600 + .020
    if seconds != limit or bound > float(auth["projected_gross_usd"]) or float(auth["max_gross_usd"]) > ceiling:
        raise ValueError("Unsafe allocation")
    expiry = datetime.fromisoformat(auth["expires_at"]).timestamp()
    if time.time()+seconds+505 >= expiry:
        raise ValueError("Insufficient time remaining")
    def log(**row):
        line = json.dumps(dict(utc=datetime.now(timezone.utc).isoformat(), **row))
        print(line, flush=True)
        with (directory/"run.jsonl").open("a") as f:
            f.write(line+"\n")
    def call(fn, limit, *args, **kwargs):
        handle = fn.spawn(*args, **kwargs)
        try:
            log(call=handle.object_id)
            return handle.get(timeout=limit)
        except BaseException:
            handle.cancel(terminate_containers=True)
            raise

    started = time.monotonic()
    storage = plan["storage"]
    weights = modal.Volume.from_name(storage["volume"], environment_name="main", version=2)
    weights.hydrate()
    models = weights.with_mount_options(read_only=True)
    checked_mount(models, storage)
    sources = source_mounts()
    if {n:p.sha256(f) for n,f in sources.items()} != plan["mounts"]:
        raise ValueError("CP2 source changed")
    for module in modules:
        sources[module] = Path(__file__).with_name(module)
    digests = {n:p.sha256(f) for n,f in sources.items()}
    image = modal.Image.from_id(plan["image_id"])
    for name,path in sources.items():
        image = image.add_local_file(path, "/opt/"+name, copy=False)
    for kind, name in (("portrait","reference.png"),("speech","speech.wav")):
        path = Path(job["local_paths"][kind])
        if p.sha256(path) != job["inputs"][kind]["sha256"]:
            raise ValueError("Input changed")
        dest = "/opt/stage5-input/"+name
        image = image.add_local_file(path, dest, copy=False)
        job["local_paths"][kind] = dest
    label = "longcat-15s-" + job["fingerprint"][:16]
    catalog = Catalog(directory.parent/"engine.sqlite3")
    try:
        budget = Decimal(auth["available_credits_usd"])-floor-Decimal(auth["storage_allowance_usd"])
        if job.get("options"):
            # Today's credit snapshot already reflects the stopped first video's charge.
            budget += source_trial.accounted_reservation(catalog, directory.parent)
        catalog.claim_worker(auth["authorization_id"], job["fingerprint"],
                             max_gross=Decimal(auth["max_gross_usd"]), qualification_limit=budget)
    finally:
        catalog.db.close()
    modal.Volume.objects.create(label, version=2, environment_name="main")
    output = modal.Volume.from_name(label, environment_name="main", version=2)
    output.hydrate()
    log(result_volume=label, result_id=output.object_id, bound=bound)
    app = modal.App(label)
    common = dict(image=image, serialized=True, include_source=False, block_network=True, retries=0,
                  max_containers=1, single_use_containers=True)
    cpu = app.function(**common, name="verify", cpu=(2,2),memory=(8192,8192),startup_timeout=60,
                       timeout=300, volumes={"/models":models})(mounted_job)
    gpu = app.function(**common, name="generate", gpu="H200:2", cpu=(4,4),memory=(262144,262144),
                       startup_timeout=startup,timeout=seconds,volumes={"/models":models,"/result":output})(mounted_job)
    with modal.enable_output(), modal.Dict.ephemeral(environment_name="main") as once, app.run(environment_name="main"):
        log(app=app.app_id, image=image.object_id)
        if image.object_id != plan["image_id"]:
            raise ValueError("Existing image required")
        checked = call(cpu,360,job,digests,once)
        log(checked=checked)
        if time.time()+seconds+startup+30 >= expiry:
            raise ValueError("Insufficient remaining approval")
        receipt = call(gpu,seconds+startup,job,digests,once,verified=checked,output=output)
        (directory/"receipt.json").write_text(json.dumps(receipt,indent=2))
        log(generation_seconds=receipt["seconds"],task=receipt["task"])
    for kind in ("delivery","native"):
        dest = directory/(kind+".mp4")
        with dest.open("xb") as f:
            for chunk in output.read_file(dest.name):
                f.write(chunk)
        if p.sha256(dest) != receipt[kind]["sha256"]:
            raise ValueError("Retain remote output for recovery")
        log(file=dest.name,sha256=receipt[kind]["sha256"],bytes=dest.stat().st_size)
    lc.inspect_video(directory/"delivery.mp4",(702,1248),crop=True)
    modal.Volume.objects.delete(label,environment_name="main")
    log(output_deleted=True,elapsed=time.monotonic()-started)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(strict=True))
