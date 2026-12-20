"""Verify already provisioned, isolated auxiliary runtimes without downloading or inferring."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess

from pipeline import fingerprint, read, sha256, text

LOCK = Path(__file__).with_name('auxiliary-runtimes.json')
HEX256 = re.compile(r'[0-9a-f]{64}')


def specification(model):
    return read(LOCK)['workers'][model]


def artifact_rows(spec):
    return [entry for group in spec['weights'] for entry in group['files']] + spec['extras']


def git_blob_sha1(path):
    digest = hashlib.sha1(usedforsecurity=False)
    digest.update(f'blob {path.stat().st_size}\0'.encode())
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def artifact(root, entry, trusted):
    relative = PurePosixPath(entry['path'])
    if relative.is_absolute() or '..' in relative.parts or '\\' in entry['path']:
        raise ValueError('unsafe runtime artifact path')
    path = root.joinpath(*relative.parts)
    if not path.is_file() or path.is_symlink() or root not in path.resolve().parents:
        raise ValueError(f'missing or unsafe runtime artifact: {relative}')
    if 'bytes' in entry and path.stat().st_size != entry['bytes']:
        raise ValueError(f'runtime artifact size differs: {relative}')
    digest = sha256(path)
    expected = entry.get('publisher_sha256')
    if expected and digest != expected:
        raise ValueError(f'publisher SHA-256 mismatch: {relative}')
    if entry.get('git_blob_sha1') and git_blob_sha1(path) != entry['git_blob_sha1']:
        raise ValueError(f'publisher Git blob mismatch: {relative}')
    if entry.get('integrity') == 'trusted_full_sha256_required':
        evidence = trusted.get(str(relative), {})
        if not HEX256.fullmatch(str(evidence.get('sha256', ''))) or not evidence.get('source_evidence'):
            raise ValueError(f'independently reviewed full SHA-256 and provenance required: {relative}')
        if evidence['sha256'] != digest or not digest.startswith(entry.get('sha256_prefix', '')):
            raise ValueError(f'auxiliary integrity verification failed: {relative}')
    return digest


def guard_licenses(spec, evidence):
    if not isinstance(evidence, dict) or set(evidence) != set(spec['license_gate']):
        raise ValueError('evidence is required for each listed license gate')
    scopes = set()
    for name, entry in evidence.items():
        decision = entry.get('decision')
        if decision == 'APPROVED_FOR_TEST_AND_COMMERCIAL_USE':
            scopes.add('TEST_AND_COMMERCIAL')
        elif decision == 'APPROVED_FOR_PRIVATE_NONCOMMERCIAL_EVALUATION':
            if (entry.get('scope') != 'PRIVATE_NONCOMMERCIAL_TECHNICAL_EVALUATION'
                    or entry.get('commercial_clearance') != 'DEFERRED'):
                raise ValueError(f'non-commercial evaluation scope must not imply commercial clearance: {name}')
            scopes.add('PRIVATE_NONCOMMERCIAL_EVALUATION')
        else:
            raise ValueError(f'license scope unresolved: {name}')
        text(entry, 'reviewer')
        text(entry, 'source_evidence')
    return ('PRIVATE_NONCOMMERCIAL_EVALUATION'
            if 'PRIVATE_NONCOMMERCIAL_EVALUATION' in scopes else 'TEST_AND_COMMERCIAL')


PROBE = '''
import importlib, importlib.metadata as md, json, sys, sysconfig
modules = {}
for name in sys.argv[1:]:
    module = importlib.import_module(name)
    modules[name] = getattr(module, "__file__", None)
import torch
assert not torch.cuda.is_available(), "GPU is visible in a CPU-only runtime probe"
# Imports can expose a package's private vendored metadata on sys.path.
# Bind the lock to distributions installed directly in this interpreter.
install_paths = list(dict.fromkeys(sysconfig.get_path(key) for key in ('purelib', 'platlib')))
value = {"python": sys.version.split()[0], "cuda_build": torch.version.cuda,
         "isolated_venv": sys.prefix != sys.base_prefix,
         "modules": modules, "versions": {d.metadata["Name"]: d.version for d in md.distributions(path=install_paths)}}
print(json.dumps(value))
'''


def probe(python, expected, cwd):
    env = {k: os.environ[k] for k in ('PATH', 'LD_LIBRARY_PATH', 'SYSTEMROOT') if k in os.environ}
    env.update(CUDA_VISIBLE_DEVICES='', NVIDIA_VISIBLE_DEVICES='void', HF_HUB_OFFLINE='1',
               TRANSFORMERS_OFFLINE='1', PIP_NO_INDEX='1', PYTHONNOUSERSITE='1')
    def call(args, limit=90):
        result = subprocess.run([str(python), '-B', *args], cwd=cwd, env=env,
                                capture_output=True, text=True, timeout=limit)
        if result.returncode:
            error = (result.stderr or result.stdout).strip().splitlines()
            raise ValueError('CPU runtime probe failed: ' + (error[-1][:240] if error else str(result.returncode)))
        return result.stdout

    call(['-m', 'pip', 'check'])
    result = json.loads(call(['-c', PROBE, *expected['imports']]).splitlines()[-1])
    if result['isolated_venv'] is not True:
        raise ValueError('the worker must use its own virtual environment')
    version = expected['python']
    if not (result['python'] == version or result['python'].startswith(version + '.')):
        raise ValueError(f'worker Python version mismatch: expected {version}')
    if result['cuda_build'] != expected['torch_cuda']:
        raise ValueError('worker PyTorch CUDA build mismatch')
    normalize = lambda name: re.sub('[-_.]+', '-', name).lower()
    versions = {normalize(k): v for k, v in result['versions'].items()}
    for name, version in expected['packages'].items():
        if versions.get(normalize(name)) != version:
            raise ValueError(f'worker package version mismatch: {name} must be {version}')
    result['versions'] = versions
    return result


def verify_checkout(root, spec):
    def git(*args):
        return subprocess.check_output(['git', '-C', str(root), *args], text=True, timeout=15).strip()

    if Path(git('rev-parse', '--show-toplevel')).resolve() != root:
        raise ValueError('worker root must be its own pinned source checkout')
    if git('rev-parse', 'HEAD') != spec['commit'] or git('status', '--porcelain', '--untracked-files=no'):
        raise ValueError('worker checkout commit differs or tracked code and context have changed')
    if not (root / spec['entry']).is_file():
        raise ValueError('worker upstream entry point is missing')


def bind(model, root, python, ffmpeg, evidence, *, pose_python=None):
    """No install step, model load, CUDA execution, or network call is performed here."""
    spec = specification(model)
    root = root.resolve(strict=True)
    python = python.absolute()  # Keep the venv entry point, even where it is a symlink.
    ffmpeg = ffmpeg.resolve(strict=True)
    permitted_scope = guard_licenses(spec, evidence['licenses'])
    verify_checkout(root, spec)
    if not python.is_file() or not ffmpeg.is_file():
        raise ValueError('existing worker interpreter and media executable required')
    encoders = subprocess.check_output([str(ffmpeg), '-hide_banner', '-encoders'], text=True, timeout=15)
    expected_encoders = {'libx264', 'aac', 'pcm_s24le'}
    if model == 'flashvsr_plus':
        expected_encoders.add('ffv1')
    if not expected_encoders <= set(encoders.split()):
        raise ValueError('worker FFmpeg lacks required CPU media encoders')
    if model in {'qwen3_tts', 'flashvsr_plus'}:
        wheel = Path(text(evidence, 'flash_attention_wheel_path'))
        if sha256(wheel) != read(LOCK)['flash_attention_wheel_sha256']:
            raise ValueError('FlashAttention wheel differs from the validated official artifact')
        text(evidence, 'flash_attention_install_provenance')
    files = {entry['path']: artifact(root, entry, evidence.get('trusted_artifacts', {}))
             for entry in artifact_rows(spec)}
    files[spec['entry']] = sha256(root / spec['entry'])
    cpu = probe(python, spec, root)
    source_module = {'qwen3_tts': 'qwen_tts', 'taomate_fvsr': 'livevsr', 'flashvsr_plus': 'flashvsr_plus'}.get(model)
    if source_module:
        origin = cpu['modules'].get(source_module)
        if not origin or not Path(origin).resolve().is_relative_to(root):
            raise ValueError('worker must import the package from its verified source checkout')
    if model == 'flashvsr_plus':
        origin = cpu['modules'].get('flashvsr_attn')
        if not origin or not Path(origin).resolve().is_relative_to(root / 'operators/flashvsr_attn'):
            raise ValueError('FlashVSR+ operator must come from its pinned source checkout')
    # Version pins are not a full resolver lock. Persist exact installed closure and require its reviewed lock.
    dependency_lock = Path(text(evidence, 'dependency_lock_path'))
    locks = {'worker': reviewed_dependency_lock(dependency_lock, cpu)}
    result = dict(schema='auxiliary-runtime-receipt.v1', model_id=model, lock_sha256=sha256(LOCK),
                  source_commit=spec['commit'], root=str(root), python=str(python), python_sha256=sha256(python),
                  ffmpeg=str(ffmpeg), ffmpeg_sha256=sha256(ffmpeg), files=files, cpu_probe=cpu,
                  license_evidence=evidence['licenses'], permitted_scope=permitted_scope,
                  dependency_locks=locks, gpu_verified=False)
    if 'pose' in spec:
        if pose_python is None or pose_python.absolute() == python:
            raise ValueError('TaoMate requires its documented independent pose interpreter')
        pose = probe(pose_python.absolute(), spec['pose'], root)
        pose_lock = Path(text(evidence, 'pose_dependency_lock_path'))
        locks['pose'] = reviewed_dependency_lock(pose_lock, pose)
        result.update(pose_python=str(pose_python.absolute()), pose_python_sha256=sha256(pose_python),
                      pose_cpu_probe=pose)
    return {**result, 'fingerprint': fingerprint(result)}


def reviewed_dependency_lock(path, cpu):
    lock = read(path)
    if lock.get('installed_distributions') != cpu['versions']:
        raise ValueError('reviewed dependency closure differs from installed package versions')
    if not lock.get('provenance') or not lock.get('artifact_sha256') or any(
            not HEX256.fullmatch(str(value)) for value in lock['artifact_sha256'].values()):
        raise ValueError('reviewed dependency artifact digests and provenance required')
    return sha256(path)


def require_receipt(runtime, model):
    spec = specification(model)
    payload = {k: v for k, v in runtime.items() if k != 'fingerprint'}
    if (runtime.get('schema') != 'auxiliary-runtime-receipt.v1' or runtime.get('model_id') != model
            or runtime.get('lock_sha256') != sha256(LOCK) or runtime.get('source_commit') != spec['commit']
            or fingerprint(payload) != runtime.get('fingerprint')):
        raise ValueError('verified execution runtime receipt is required')
    permitted_scope = guard_licenses(spec, runtime['license_evidence'])
    if runtime.get('permitted_scope', permitted_scope) != permitted_scope:
        raise ValueError('runtime receipt scope differs from its license evidence')
    required = {x['path'] for x in artifact_rows(spec)} | {spec['entry']}
    if not required <= runtime['files'].keys():
        raise ValueError('runtime handoff is missing required artifact pins')
    if sha256(runtime['python']) != runtime['python_sha256']:
        raise ValueError('verified runtime interpreter changed')
    root = Path(runtime['root']).resolve()
    verify_checkout(root, spec)
    if probe(runtime['python'], spec, root) != runtime['cpu_probe']:
        raise ValueError('worker runtime closure changed since binding')
    if 'pose' in spec:
        if sha256(runtime['pose_python']) != runtime['pose_python_sha256']:
            raise ValueError('verified pose interpreter changed')
        if probe(runtime['pose_python'], spec['pose'], root) != runtime['pose_cpu_probe']:
            raise ValueError('pose runtime closure changed since binding')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choices = parser.add_subparsers(dest='operation', required=True)
    listing = choices.add_parser('list')
    listing.add_argument('model', choices=tuple(read(LOCK)['workers']))
    verify = choices.add_parser('bind')
    verify.add_argument('model', choices=tuple(read(LOCK)['workers']))
    for key in ('root', 'python', 'ffmpeg', 'evidence'):
        verify.add_argument(key, type=Path)
    verify.add_argument('--pose-python', type=Path)
    args = parser.parse_args()
    try:
        result = specification(args.model) if args.operation == 'list' else bind(
            args.model, args.root, args.python, args.ffmpeg, read(args.evidence), pose_python=args.pose_python)
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(2, f'BLOCKED: {exc}\n')
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
