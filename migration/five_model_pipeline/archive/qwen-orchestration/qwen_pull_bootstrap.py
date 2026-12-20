"""Bounded CPU preparation from public publishers, with no local bulk upload."""

import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import zipfile


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def unpack(payload, expected, destination):
    if hashlib.sha256(payload).hexdigest() != expected:
        raise ValueError('bootstrap payload hash differs')
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > 32 * 1024**2:
            raise ValueError('bootstrap payload expands beyond allowance')
        for entry in archive.infolist():
            path = Path(entry.filename)
            if path.is_absolute() or '..' in path.parts or '\\' in entry.filename:
                raise ValueError('unsafe bootstrap payload path')
            if (entry.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('bootstrap symlinks are forbidden')
        archive.extractall(destination)
    for name in ('bin/sox', 'sox.bin', 'sox-lib/ld-linux-x86-64.so.2'):
        (destination / name).chmod(0o755)


def download(entry, destination, deadline):
    url = urllib.parse.urlsplit(entry['url'])
    allowed = {'huggingface.co', 'github.com', 'files.pythonhosted.org', 'download.pytorch.org'}
    if url.scheme != 'https' or url.hostname not in allowed or url.username or url.password:
        raise ValueError('unapproved publisher URL')
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + '.partial')
    with urllib.request.urlopen(entry['url'], timeout=min(45, max(1, deadline-time.monotonic()))) as response:
        if urllib.parse.urlsplit(response.url).scheme != 'https':
            raise ValueError('insecure publisher redirect')
        with partial.open('xb') as writer:
            while True:
                if time.monotonic() >= deadline:
                    raise TimeoutError('CPU preparation deadline exceeded')
                block = response.read(1024**2)
                if not block:
                    break
                writer.write(block)
    if partial.stat().st_size != entry['bytes'] or digest(partial) != entry['sha256']:
        raise ValueError('download size or SHA-256 differs from verified local asset')
    partial.rename(destination)


def prepare(root, plan, payload, lock):
    started = time.monotonic()
    deadline = started + plan['cpu_child_seconds']
    root = Path(root)
    if hashlib.sha256(lock).hexdigest() != plan['dependency_lock_sha256']:
        raise ValueError('dependency lock differs')
    if (root / 'ready.json').exists():
        raise ValueError('setup already completed; reuse its receipt')
    runtime = root / 'runtime'
    runtime.mkdir(parents=True, exist_ok=False)
    unpack(payload, plan['payload_sha256'], runtime)
    (runtime / 'deps.lock').write_bytes(lock)
    site = runtime / 'site'
    site.mkdir()
    wheel = runtime / 'flash-attn.whl'
    flash = plan['flash_attention']
    download(flash, wheel, deadline)
    # Pip uses the original release filename to check the Python and ABI tags.
    named_wheel = runtime / flash['filename']
    wheel.rename(named_wheel)
    env = dict(__import__('os').environ, CUDA_VISIBLE_DEVICES='', NVIDIA_VISIBLE_DEVICES='void',
               PIP_DISABLE_PIP_VERSION_CHECK='1', PIP_NO_INPUT='1')
    def run(command):
        remaining = int(deadline-time.monotonic())
        if remaining <= 0:
            raise TimeoutError('CPU preparation deadline exceeded')
        subprocess.run(command, env=env, check=True, timeout=remaining)
    run([sys.executable, '-m', 'pip', '--isolated', 'install', '--no-cache-dir', '--retries', '0',
         '--timeout', '45', '--target', str(site), '--no-deps', '--only-binary=:all:', '--require-hashes',
         '--index-url', 'https://pypi.org/simple', '--extra-index-url',
         'https://download.pytorch.org/whl/cu124', '-r', str(runtime/'deps.lock')])
    run([sys.executable, '-m', 'pip', '--isolated', 'install', '--no-index', '--no-deps',
         '--target', str(site), str(named_wheel)])
    named_wheel.unlink()
    for entry in plan['checkpoint']:
        used = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
        if used + entry['bytes'] > plan['maximum_staged_bytes']:
            raise ValueError('staged storage allowance exceeded')
        download(entry, root / entry['path'], deadline)
    # Exact code and imported distributions, using only the provisioned site directory.
    env.update(PYTHONPATH=f'{runtime}/source:{site}', PYTHONDONTWRITEBYTECODE='1',
               HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', PATH=f'{runtime}/bin:'+env.get('PATH',''))
    code = ('import json,sys,re,importlib.metadata as m; '
            'import torch,torchaudio,qwen_tts,flash_attn; '
            'assert sys.version_info[:3]==(3,11,18) and not torch.cuda.is_available(); '
            'print(json.dumps({re.sub(r"[-_.]+","-",d.metadata["Name"]).lower():d.version '
            f'for d in m.distributions(path=[{str(site)!r}])}}))')
    got = subprocess.check_output([sys.executable, '-S', '-B', '-c', code], env=env, text=True,
                                  timeout=max(1, int(deadline-time.monotonic())))
    if json.loads(got.splitlines()[-1]) != plan['expected_distributions']:
        raise ValueError('prepared dependency inventory differs from approved runtime')
    run([str(runtime/'bin/sox'), '--version'])
    result = dict(schema='qwen-pull-ready.v1', plan_fingerprint=plan['fingerprint'],
                  job_fingerprint=plan['job_fingerprint'], elapsed_seconds=time.monotonic()-started,
                  runtime_files={str(p.relative_to(root)): [p.stat().st_size, digest(p)]
                                 for p in sorted(runtime.rglob('*')) if p.is_file()}, gpu_verified=False)
    (root/'ready.json').write_text(json.dumps(result, indent=2)+'\n')
    return result


def remote_setup(plan, payload, lock):
    # The controller serializes this module by value. No image build is needed.
    return prepare('/models', plan, payload, lock)
