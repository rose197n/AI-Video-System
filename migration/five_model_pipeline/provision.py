"""Print reproducible acquisition commands or stage already approved local artifacts."""

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import quote

from pipeline import read, sha256
from runtime_gate import LOCK, artifact, artifact_rows, specification, verify_checkout

MODELS = tuple(read(LOCK)['workers'])
WHEEL_REQUIREMENT = re.compile(r'([A-Za-z0-9][A-Za-z0-9_.-]*)==([A-Za-z0-9!+_.-]+)(?: --hash=sha256:[a-f0-9]{64})+')
MUSETALK_MMCV = 'https://download.openmmlab.com/mmcv/dist/cu118/torch2.0.0/mmcv-2.0.1-cp310-cp310-manylinux1_x86_64.whl'
SOURCE_PACKAGES = {'qwen3_tts': ('qwen-tts',), 'musetalk': (), 'taomate_fvsr': ('livevsr',),
                   'flashvsr_plus': ('flashvsr-plus', 'flashvsr-attn')}


def source_commands(spec, root):
    return [shlex.join(['test', '!', '-e', str(root)]) + ' && ' + shlex.join(['git', 'init', str(root)]),
            shlex.join(['git', '-C', str(root), 'fetch', '--depth', '1',
                        f'https://github.com/{spec["repo"]}.git', spec['commit']]),
            shlex.join(['git', '-C', str(root), 'checkout', '--detach', spec['commit']])]


def download_command(url, destination):
    install_dir = shlex.join(['install', '-d', '--', str(destination.parent)])
    curl = shlex.join(['curl', '-q', '--fail', '--location', '--proto', '=https', '--proto-redir', '=https',
                       '--retry', '0', '--output', str(destination), url])
    return install_dir + ' && ' + shlex.join(['test', '!', '-e', str(destination)]) + ' && ' + curl


def artifact_plan(model, root, inbox):
    spec = specification(model)
    rows = []
    for group in spec['weights']:
        for file in group['files']:
            url = f'https://huggingface.co/{group["repo"]}/resolve/{group["revision"]}/{quote(file["file"])}'
            rows.append(dict(**file, url=url, command=download_command(url, inbox / file['path'])))
    for file in spec['extras']:
        row = dict(file)
        if file.get('integrity') == 'trusted_full_sha256_required':
            row['status'] = 'REVIEW_AND_FULL_SHA256_REQUIRED_BEFORE_STAGING'
            if file.get('url', '').startswith(('https://download.pytorch.org/', 'https://download.openmmlab.com/')):
                row['command_after_approval'] = download_command(file['url'], inbox / file['path'])
            elif 'drive.google.com' in file.get('url', ''):
                destination = inbox / file['path']
                row['command_after_approval'] = ' && '.join((
                    shlex.join(['install', '-d', '--', str(destination.parent)]),
                    shlex.join(['test', '!', '-e', str(destination)]),
                    shlex.join(['gdown', file['url'].split('/')[5], '-O', str(destination)])))
        else:
            row['status'] = 'IN_PINNED_SOURCE_CHECKOUT'
        rows.append(row)
    toolchain = {'python': spec['python'], 'torch_cuda': spec['torch_cuda'], 'direct_pins': spec['packages'],
                 'pytorch_index': 'https://download.pytorch.org/whl/cu' + spec['torch_cuda'].replace('.', '')}
    if model == 'musetalk':
        toolchain['mmcv_wheel'] = MUSETALK_MMCV
    if 'pose' in spec:
        toolchain['pose'] = spec['pose']
    return dict(model=model, authorization='REQUIRED_BEFORE_DOWNLOAD_OR_PROVISION', toolchain=toolchain,
                source_commands=source_commands(spec, root), artifacts=rows,
                known_artifact_bytes=sum(x.get('bytes', 0) for x in rows),
                unknown_size_paths=[x['path'] for x in rows if not x.get('bytes')])


def stage_artifacts(model, checkout, inbox, trusted):
    """Copy only verified bytes from a local scratch inbox. No network access."""
    spec = specification(model)
    checkout, inbox = checkout.resolve(strict=True), inbox.resolve(strict=True)
    verify_checkout(checkout, spec)
    rows = artifact_rows(spec)
    # Preflight the entire set before publishing any file.
    values = []
    for entry in rows:
        target, incoming = checkout / entry['path'], inbox / entry['path']
        existing = target.exists() or target.is_symlink()
        source_root = checkout if existing else inbox
        digest = artifact(source_root, entry, trusted)
        if checkout not in target.resolve().parents:
            raise ValueError(f'asset destination escapes checkout: {target.name}')
        values.append((entry['path'], digest, existing, incoming, target))
    for name, digest, existing, source, target in values:
        if existing:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=target.parent, prefix='.stage-', delete=False) as output:
            temp = Path(output.name)
            try:
                with source.open('rb') as stream:
                    shutil.copyfileobj(stream, output)
                output.flush()
                os.fsync(output.fileno())
                if sha256(temp) != digest:
                    raise ValueError(f'local artifact changed during staging: {name}')
                os.link(temp, target)  # Atomic publish that refuses to overwrite another file.
            finally:
                temp.unlink(missing_ok=True)
    return dict(model=model, files={name: digest for name, digest, *_ in values})


def safe_lock(path):
    lines = [line.strip() for line in path.read_text(encoding='utf-8').splitlines()
             if line.strip() and not line.lstrip().startswith('#')]
    if not lines or any(not WHEEL_REQUIREMENT.fullmatch(line) for line in lines):
        raise ValueError('lock requires one name==version and SHA-256 hashes per line, with no URLs or directives')
    pins = {}
    for line in lines:
        package, version = WHEEL_REQUIREMENT.fullmatch(line).groups()
        name = re.sub('[-_.]+', '-', package).lower()
        if name in pins:
            raise ValueError(f'duplicate package in wheel lock: {name}')
        pins[name] = version
    return pins


def install_offline(model, lane, base, destination, wheelhouse, lock, checkout):
    """Install a reviewed, hash-pinned wheel closure from local files into a new venv."""
    selected = specification(model)
    if lane == 'pose' and 'pose' not in selected:
        raise ValueError('this model has no separate pose lane')
    spec = selected['pose'] if lane == 'pose' else selected
    pins = safe_lock(lock)
    sources = () if lane == 'pose' else SOURCE_PACKAGES[model]
    for name, version in spec['packages'].items():
        if name not in sources and pins.get(name) != version:
            raise ValueError(f'reviewed wheel lock must pin {name}=={version}')
    base, wheelhouse, lock = base.absolute(), wheelhouse.resolve(strict=True), lock.resolve(strict=True)
    destination = destination.absolute()
    if destination.exists() or destination.is_symlink():
        raise ValueError('new venv destination required')
    if not any(wheelhouse.glob('*.whl')):
        raise ValueError('no local wheels in the selected wheelhouse')
    verify_checkout(checkout.resolve(strict=True), selected)
    version = subprocess.check_output([str(base), '-c', 'import sys; print(sys.version.split()[0])'], text=True).strip()
    if version != spec['python'] and not version.startswith(spec['python'] + '.'):
        raise ValueError(f'base interpreter must match Python {spec["python"]}')
    subprocess.run([str(base), '-m', 'venv', str(destination)], check=True)
    executable = destination / 'bin/python'
    pip = [str(executable), '-m', 'pip', '--isolated', '--disable-pip-version-check']
    subprocess.run([*pip, 'install', '--no-index', '--no-deps', '--only-binary=:all:', '--require-hashes',
                    '--find-links', str(wheelhouse), '-r', str(lock)], check=True)
    if sources:
        editables = [str(checkout.resolve())]
        if model == 'flashvsr_plus':
            editables.append(str(checkout.resolve() / 'operators/flashvsr_attn'))
        for source in editables:
            subprocess.run([*pip, 'install', '--no-index', '--no-deps', '--no-build-isolation', '-e', source], check=True)
    subprocess.run([*pip, 'check'], check=True)
    return dict(model=model, lane=lane, interpreter=str(executable), wheel_lock_sha256=sha256(lock))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choices = parser.add_subparsers(dest='operation', required=True)
    for name in ('plan', 'stage-local', 'install-offline'):
        cmd = choices.add_parser(name)
        cmd.add_argument('model', choices=MODELS)
        cmd.add_argument('checkout', type=Path)
        if name != 'install-offline':
            cmd.add_argument('inbox', type=Path)
        if name == 'stage-local':
            cmd.add_argument('trusted_artifacts', type=Path)
        if name == 'install-offline':
            for key in ('base', 'destination', 'wheelhouse', 'lock'):
                cmd.add_argument(key, type=Path)
            cmd.add_argument('--lane', choices=('main', 'pose'), default='main')
    args = parser.parse_args()
    try:
        if args.operation == 'plan':
            value = artifact_plan(args.model, args.checkout.absolute(), args.inbox.absolute())
        elif args.operation == 'stage-local':
            value = stage_artifacts(args.model, args.checkout, args.inbox, read(args.trusted_artifacts))
        else:
            value = install_offline(args.model, args.lane, args.base, args.destination, args.wheelhouse,
                                    args.lock, args.checkout)
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(2, f'BLOCKED: {exc}\n')
    print(json.dumps(value, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
