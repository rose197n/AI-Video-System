"""Future remote entries. Standard library only at import, no decorators/RPCs."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import threading
import urllib.request


def consume_claim(claims, key, expires_at):
    """Claim BEFORE any heavyweight imports; crash rescheduling fails closed.

    Dict expiry is not a permanent ledger: a fixed absolute deadline and durable
    local claim are also required. Never retry a claim RPC with unknown outcome.
    """
    if time.time() >= expires_at:
        raise ValueError('REMOTE_DEADLINE_EXPIRED')
    if not claims.put(key,{'state':'CONSUMED','expires_at':expires_at},skip_if_exists=True):
        raise ValueError('REMOTE_ATTEMPT_ALREADY_CONSUMED')


def prepare_models(plan, key, expires_at):
    import modal
    from preflight.step3c4.models import manifest,verify
    from preflight.step3c4.core import atomic_json,sha_file
    claims = modal.Dict.from_name(plan['storage']['claims'],create_if_missing=False)
    consume_claim(claims,key,expires_at)
    specification = manifest()
    if sha_file(Path('/opt/step3c4/models.json')) != plan['manifest_sha256']:
        raise ValueError('MANIFEST_CHANGED')
    result = stream_models(Path('/models'),specification,expires_at)
    result.update(verify(Path('/models'),specification))
    result.update(manifest_sha256=plan['manifest_sha256'],volume=plan['storage']['models'])
    atomic_json(Path('/models/models-ready.json'),result)
    modal.Volume.from_name(plan['storage']['models'],create_if_missing=False).commit()
    return result


def stream_models(root, specification, expires_at, fetch=None, margin=5*1024**3):
    """Unique-hash manifest → one persistent binary, no Volume hardlink assumption."""
    from preflight.step3c4.core import relative_path,sha_file
    entries = specification['files']
    if len({f['sha256'] for f in entries}) != len(entries):
        raise ValueError('DUPLICATE_MODEL_HASH_REQUIRES_EXPLICIT_LAYOUT')
    root = Path(root)
    root.mkdir(parents=True,exist_ok=True)
    missing = sum(f['bytes'] for f in entries if not (root/'models'/f['destination']).exists())
    if shutil.disk_usage(root).free < missing+margin:
        raise ValueError('INSUFFICIENT_MODEL_DISK')
    downloaded,reused = 0,0
    fetch = fetch or (lambda url: urllib.request.urlopen(url,timeout=30))
    for f in entries:
        if time.time() >= expires_at:
            raise ValueError('REMOTE_DEADLINE_EXPIRED')
        dest = root/'models'/relative_path(f['destination'])
        if any(p.is_symlink() for p in [dest,*dest.parents]):
            raise ValueError('SYMLINK_REJECTED')
        if dest.exists():
            if dest.stat().st_size!=f['bytes'] or sha_file(dest)!=f['sha256']:
                raise ValueError('CACHED_MODEL_CORRUPT')
            reused+=1
            continue
        dest.parent.mkdir(parents=True,exist_ok=True)
        fd,name = tempfile.mkstemp(prefix='.partial-',dir=dest.parent)
        try:
            digest,count=hashlib.sha256(),0
            with os.fdopen(fd,'wb') as output, fetch(f['url']) as response:
                while True:
                    if time.time() >= expires_at:
                        raise ValueError('REMOTE_DEADLINE_EXPIRED')
                    block=response.read(1024*1024)
                    if not block:break
                    count+=len(block)
                    if count>f['bytes']:raise ValueError('MODEL_TOO_LARGE')
                    digest.update(block)
                    output.write(block)
                output.flush()
                os.fsync(output.fileno())
            if count!=f['bytes'] or digest.hexdigest()!=f['sha256']:
                raise ValueError('MODEL_INTEGRITY_FAILED')
            if dest.exists():raise ValueError('MODEL_PUBLICATION_CONFLICT')
            os.replace(name,dest)
            downloaded+=1
        finally:
            if os.path.exists(name):os.unlink(name)
    return dict(downloaded=downloaded,reused=reused)


def probe_image():
    return json.loads(Path('/opt/step3c4/runtime-imports.json').read_text())


def generate_once(plan,key,expires_at):
    import modal
    consume_claim(modal.Dict.from_name(plan['storage']['claims'],create_if_missing=False),key,expires_at)
    # No imports of Torch/models before the remote atomic guard.
    remaining = min(plan['profile']['command'],int(expires_at-time.time())-10)
    if remaining<=0:raise ValueError('REMOTE_DEADLINE_EXPIRED')
    request=Path('/outputs')/key/'inputs/request.json'
    directory=request.parent.parent
    # Observations only: device-wide samples are not exact Torch peak counters.
    samples={'gpu_used_bytes_sampled_max':None,'cgroup_memory_peak_bytes':None,
             'sampling_interval_s':.5,'duration_basis':'hash/load/inference/export combined'}
    stop=threading.Event()
    def monitor():
        try:
            import pynvml
            pynvml.nvmlInit()
            device=pynvml.nvmlDeviceGetHandleByIndex(0)
            try:
                while not stop.is_set():
                    used=pynvml.nvmlDeviceGetMemoryInfo(device).used
                    samples['gpu_used_bytes_sampled_max']=max(samples['gpu_used_bytes_sampled_max'] or 0,used)
                    stop.wait(.5)
            finally:pynvml.nvmlShutdown()
        except Exception:pass
    thread=threading.Thread(target=monitor,daemon=True)
    thread.start()
    started=time.monotonic()
    with (directory/'function-wrapper.log').open('xb') as log:
        try:
            subprocess.run(['timeout','--signal=TERM','--kill-after=5s',str(remaining),
                            'python3','/opt/step3c4/runtime/execute.py','--request',str(request)],
                           stdout=log,stderr=subprocess.STDOUT,check=True,timeout=remaining+10)
        finally:
            stop.set()
            thread.join(timeout=2)
            samples['elapsed_s']=time.monotonic()-started
            try:samples['cgroup_memory_peak_bytes']=int(Path('/sys/fs/cgroup/memory.peak').read_text())
            except (OSError,ValueError):pass
            from preflight.step3c4.core import atomic_json
            atomic_json(directory/'resource-measurements.json',samples)
            # Commit technical evidence/failed logs before returning. No output
            # is approved here. Provider crash can prevent this finally block.
            modal.Volume.from_name(plan['storage']['outputs'],create_if_missing=False).commit()
    return {'execution':'COMPLETED','production_approval':'UNREVIEWED'}
