"""Prepare or execute one Qwen sample using a cached image and a staged runtime."""

import argparse
import asyncio
from contextlib import suppress
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_UP
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import modal
import modal_qwen_runner as q
from pipeline import fingerprint, sha256

IMAGE_ID = 'im-w3a4hmYSGme9PCBYHDgFzK'
WORKSPACE = 'nitish-70583'
ENVIRONMENT = 'main'
STAGING = q.QWEN_ROOT / 'modal-portable-runtime-v1'
PLAN = q.ROOT / 'operator-input/qwen-volume-plan-v2.local.json'
GPU = dict(cpu=2, memory=8192, startup_timeout=180, timeout=180)
CPU = dict(cpu=1, memory=4096, startup_timeout=120, timeout=300)
RATES = dict(cpu_hour_cost='0.04730', mem_gib_hour_cost='0.00800',
             gpu_hour_cost_l4='0.74000', volume_storage_gib_month_cost='0.09000',
             egress_gib_cost='0.04000')
INPUT_FLAGS = ('allow_model_asset_upload', 'allow_runtime_upload', 'allow_reference_audio_upload',
               'allow_script_and_transcript_upload', 'allow_cpu_preflight', 'allow_one_inference',
               'allow_delete_new_volume_after_attempt', 'accept_modal_data_handling',
               'acknowledge_no_hard_spend_cap')


def _put(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    # The local snapshot is read-only by convention. Rehash it before every authorized launch.
    source = source.resolve(strict=True)
    if target.exists():
        if target.is_symlink() or (not target.samefile(source) and sha256(target) != sha256(source)):
            raise ValueError(f'existing staged file differs: {target}')
        return
    try:
        os.link(source, target)
    except OSError as error:
        if error.errno not in (errno.EXDEV, errno.EPERM, errno.EACCES):
            raise
        shutil.copy2(source, target)


def stage_runtime(destination):
    q._verify_remote_build_inputs()
    site = q.QWEN_VENV / 'lib/python3.11/site-packages'
    destination.mkdir(mode=0o700, exist_ok=True)
    for root, target in ((site, 'site'), (q.QWEN_SOURCE / 'qwen_tts', 'source/qwen_tts')):
        for path in sorted(root.rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts and path.suffix != '.pyc':
                _put(path, destination / target / path.relative_to(root))
    _put(q.WORKER_SCRIPT, destination / 'qwen_worker.py')
    _put(q.FFMPEG, destination / 'bin/ffmpeg')
    sox = q.SOX_ROOT / 'usr/bin/sox'
    lib = q.SOX_ROOT / 'usr/lib/x86_64-linux-gnu'
    env = dict(os.environ, LD_LIBRARY_PATH=f'{lib}:{lib}/pulseaudio')
    listing = subprocess.check_output(['ldd', str(sox)], env=env, text=True, timeout=20)
    if 'not found' in listing:
        raise ValueError('SoX native closure incomplete')
    for line in listing.splitlines():
        fields = line.strip().split()
        if len(fields) > 2 and fields[1] == '=>' and fields[2].startswith('/'):
            _put(Path(fields[2]), destination / 'sox-lib' / fields[0])
        elif fields and fields[0].startswith('/lib'):
            _put(Path(fields[0]), destination / 'sox-lib/ld-linux-x86-64.so.2')
    _put(sox, destination / 'sox.bin')
    launcher = destination / 'bin/sox'
    launcher.write_text('#!/bin/sh\nroot=${0%/*}/..\nexec "$root/sox-lib/ld-linux-x86-64.so.2" '
                        '--library-path "$root/sox-lib" "$root/sox.bin" "$@"\n')
    launcher.chmod(0o755)


def inventory(root):
    return {str(f.relative_to(root)): [f.stat().st_size, sha256(f)]
            for f in sorted(root.rglob('*')) if f.is_file()}


def cost(volume_bytes):
    d = Decimal
    rate = {k: d(v) for k, v in RATES.items()}
    cpu, ram = rate['cpu_hour_cost'], rate['mem_gib_hour_cost']
    setup = (cpu + 4 * ram) * d(440) / 3600
    inference = (2 * cpu + 8 * ram + rate['gpu_hour_cost_l4']) * d(380) / 3600
    # Allow a date boundary during staging and four more snapshots after deletion.
    storage = d(volume_bytes) / (1 << 30) * rate['volume_storage_gib_month_cost'] * 6 / 30
    retrieval = rate['egress_gib_cost'] / 64
    components = dict(cpu_preflight=setup, voice_inference=inference, volume=storage, delivery=retrieval)
    return {**{k: str(v.quantize(d('.0001'), rounding=ROUND_UP)) for k, v in components.items()},
            'maximum_gross_usd': str(sum(components.values()).quantize(d('.01'), rounding=ROUND_UP))}


def prepare(staged=STAGING):
    request, _, _ = q.build_request()
    files = inventory(staged)
    if not {'bin/sox', 'bin/ffmpeg', 'qwen_worker.py'} <= files.keys():
        raise ValueError('local runtime snapshot missing required tools')
    size = sum(row[0] for row in files.values())
    result = dict(schema='qwen-volume-plan.v1', workspace=WORKSPACE, environment=ENVIRONMENT,
                  image_id=IMAGE_ID, job_fingerprint=request['job_fingerprint'],
                  runtime_fingerprint=request['runtime_fingerprint'], rates=RATES, cpu=CPU, gpu=GPU,
                  adapter_sha256={path.name: sha256(path) for path in (Path(__file__), Path(q.__file__))},
                  bundle_sha256=fingerprint(files), bundle_bytes=size, checkpoint_bytes=q.EXPECTED_VOLUME_BYTES,
                  costs=cost(size + q.EXPECTED_VOLUME_BYTES), attempts=1, retries=0)
    return dict(result, fingerprint=fingerprint(result)), files


def authorize(plan, approval, now=None):
    now = now or datetime.now(timezone.utc)
    if (approval.get('schema') != 'qwen-modal-authorization.v2' or approval.get('approved') is not True
            or approval.get('plan_fingerprint') != plan['fingerprint']
            or approval.get('job_fingerprint') != plan['job_fingerprint']
            or (approval.get('workspace'), approval.get('modal_environment')) != (WORKSPACE, ENVIRONMENT)
            or type(approval.get('attempts')) is not int or approval['attempts'] != 1
            or type(approval.get('retries')) is not int or approval['retries'] != 0
            or approval.get('gpu') != 'L4' or approval.get('commercial_use') is not False):
        raise ValueError('fresh authorization must match the exact one-attempt private plan')
    if not all(approval.get(k) is True for k in INPUT_FLAGS):
        raise ValueError('explicit approval required for each upload, stage, cleanup and billing acknowledgement')
    checked = datetime.fromisoformat(approval['balance_checked_at_utc'])
    expires = datetime.fromisoformat(approval['expires_at_utc'])
    if not now - timedelta(minutes=15) <= checked <= now or not now < expires <= now + timedelta(hours=2):
        raise ValueError('fresh dashboard balance and unexpired authorization required')
    if not all(isinstance(approval.get(k), str) and approval[k].strip()
               for k in ('operator', 'approval_evidence', 'balance_evidence')):
        raise ValueError('operator, approval and live balance evidence required')
    cap = Decimal(plan['costs']['maximum_gross_usd'])
    if (q._money(approval['gross_usd'], 'gross') != cap
            or q._money(approval['paid_spend_limit_usd'], 'paid limit') != 0
            or q._money(approval['available_credits_usd'], 'credits') < Decimal(20) + cap):
        raise ValueError('spend limit, gross ceiling or $20 production reserve failed')
    key = approval.get('authorization_id', '')
    if not re.fullmatch(r'[a-z0-9-]{16,80}', key):
        raise ValueError('fresh unique authorization ID required')
    return key


def check_staged(files, deps):
    # This runs before any GPU task and mounts the exact same Volume read-only.
    import subprocess as sp
    import os as remote_os
    import sys as remote_sys
    root = Path('/models/runtime')
    if inventory(root) != files:
        raise ValueError('staged runtime bytes do not match the sealed plan')
    env = dict(remote_os.environ, CUDA_VISIBLE_DEVICES='', PYTHONPATH=f'{root}/source:{root}/site',
               PATH=f'{root}/bin:'+remote_os.environ.get('PATH',''), PYTHONDONTWRITEBYTECODE='1')
    for operation in ([str(root/'bin/sox'), '--version'], [str(root/'bin/ffmpeg'), '-version']):
        sp.run(operation, env=env, check=True, timeout=15, stdout=sp.DEVNULL)
    code = ('import json, sys, importlib.metadata as m, re; import torch, torchaudio, flash_attn, qwen_tts; '
            'assert sys.version_info[:3]==(3,11,18) and not torch.cuda.is_available(); '
            'assert torch.version.cuda=="12.4"; '
            'print(json.dumps({re.sub(r"[-_.]+", "-", d.metadata["Name"]).lower():d.version '
            'for d in m.distributions(path=["/models/runtime/site"])}))')
    got = sp.check_output([remote_sys.executable, '-S', '-c', code], env=env, text=True, timeout=60)
    if json.loads(got.splitlines()[-1]) != deps:
        raise ValueError('remote dependency inventory differs from reviewed Qwen closure')
    return 'PASS'


async def provider_check():
    from google.protobuf.empty_pb2 import Empty
    from modal.client import _Client
    from modal_proto import api_pb2 as pb
    client = await _Client.from_env()
    stub = client._stub
    ws = await stub.WorkspaceNameLookup(Empty(), retry=None, timeout=20)
    env = await stub.EnvironmentList(Empty(), retry=None, timeout=20)
    rates = await stub.WorkspaceBillingRates(pb.WorkspaceBillingRatesRequest(), retry=None, timeout=20)
    image = await stub.ImageFromId(pb.ImageFromIdRequest(image_id=IMAGE_ID), retry=None, timeout=20)
    main = [e for e in env.items if e.name == ENVIRONMENT]
    if (ws.username != WORKSPACE or len(main) != 1 or main[0].current_concurrent_tasks
            or main[0].current_concurrent_gpus or image.image_id != IMAGE_ID
            or not image.metadata.python_version_info.startswith('Python 3.11.18 ')):
        raise ValueError('wrong workspace, busy environment or cached image unavailable')
    actual = {k: rates.rates.get(k) for k in RATES}
    if any(v is None or Decimal(v) != Decimal(RATES[k]) for k, v in actual.items()):
        raise ValueError(f'current provider rates differ from the plan: {actual}')
    return dict(workspace=ws.username, environment=ENVIRONMENT, image_id=image.image_id, rates=actual)


def execute(sealed, consent, output):
    # Check authorization before scanning or contacting a provider.
    key = authorize(sealed, consent)
    plan, files = prepare()
    if plan != sealed:
        raise ValueError('staged inputs differ from the sealed plan')
    request, audio, artifacts = q.build_request()
    receipt = output.with_suffix(output.suffix + '.receipt.json')
    if output.exists() or receipt.exists():
        raise FileExistsError('output or receipt already exists')
    asyncio.run(provider_check())
    authorize(plan, consent)
    claim = q.ROOT / 'operator-input/qwen-claims' / key
    q._exclusive_write(claim, (plan['fingerprint']+'\n').encode())
    vname = 'qwen-voice-' + hashlib.sha256(key.encode()).hexdigest()[:24]
    request['volume_name'] = q.VOLUME_NAME  # The original semantic request stays unchanged.
    cli = [sys.executable, '-m', 'modal', 'volume']
    def command(*args, timeout):
        subprocess.run([*cli, *args], timeout=timeout, check=True)
    command('create', '--env', ENVIRONMENT, '--version', '2', vname, timeout=60)
    try:
        command('put', '--env', ENVIRONMENT, vname, str(STAGING), '/runtime', timeout=1800)
        command('put', '--env', ENVIRONMENT, vname, str(q.QWEN_SOURCE/'checkpoint'), '/checkpoint', timeout=1800)
        authorize(plan, consent)
        vol = modal.Volume.from_name(vname, environment_name=ENVIRONMENT, create_if_missing=False, version=2)
        vol.hydrate()
        readonly = vol.with_mount_options(read_only=True)
        from modal._utils.async_utils import synchronizer
        from modal.volume import _volume_to_mount_proto
        mount = _volume_to_mount_proto('/models', synchronizer._translate_in(readonly))
        if (mount.volume_id, mount.mount_path, mount.read_only) != (vol.object_id, '/models', True):
            raise ValueError('unexpected serialized Volume mount')
        import cloudpickle
        cloudpickle.register_pickle_by_value(q)
        app = modal.App(vname)
        common = dict(image=modal.Image.from_id(IMAGE_ID), include_source=False, serialized=True,
                      retries=0, min_containers=0, max_containers=1, buffer_containers=0,
                      single_use_containers=True, scaledown_window=2,
                      block_network=True, volumes={'/models': readonly})
        preflight = app.function(**common, **CPU)(check_staged)
        voice = app.function(**common, **GPU, gpu='L4')(q.run_qwen_once)
        with app.run(environment_name=ENVIRONMENT):
            def bounded(fn, arguments, seconds):
                call = fn.spawn(*arguments)
                try:
                    return call.get(timeout=seconds)
                except BaseException:
                    with suppress(Exception):
                        call.cancel(terminate_containers=True)
                    raise
            deps = q._read_json(q.DEPENDENCY_REVIEW)['installed_distributions']
            if bounded(preflight, (files, deps), 440) != 'PASS':
                raise ValueError('CPU preflight failed')
            authorize(plan, consent)
            result = bounded(voice, (request, audio, artifacts), 380)
            wav = result.pop('wav')
            if not wav or len(wav) > q.MAX_OUTPUT_BYTES or result['job_fingerprint'] != plan['job_fingerprint']:
                raise ValueError('invalid Qwen sample')
            q._exclusive_write(output, wav)
            q._exclusive_write(receipt, json.dumps(dict(result, plan_fingerprint=plan['fingerprint'],
                authorization_id=key, output_sha256=hashlib.sha256(wav).hexdigest(), creative_review='UNREVIEWED'),
                indent=2).encode())
    finally:
        command('delete', '--env', ENVIRONMENT, '--yes', vname, timeout=60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'check-account', 'execute'])
    parser.add_argument('--plan', type=Path, default=PLAN)
    parser.add_argument('--authorization', type=Path)
    parser.add_argument('--output', type=Path, default=q.ROOT/'operator-input/qwen-first-sample.wav')
    args = parser.parse_args()
    if args.action == 'prepare':
        if not (STAGING/'bin/sox').is_file():
            stage_runtime(STAGING)
        plan, _ = prepare()
        q._exclusive_write(args.plan, (json.dumps(plan, indent=2)+'\n').encode())
        print(json.dumps(plan, indent=2))
    elif args.action == 'check-account':
        print(json.dumps(asyncio.run(provider_check()), indent=2))
    else:
        if args.authorization is None:
            parser.error('fresh authorization is required before any cloud action')
        execute(q._read_json(args.plan), q._read_json(args.authorization), args.output)


if __name__ == '__main__':
    main()
