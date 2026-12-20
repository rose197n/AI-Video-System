"""Only two allowlisted source files are mounted; no build or model entry points."""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time


def bounded(command, seconds):
    """POSIX child group cleanup even on timeout; stderr never leaves the worker."""
    with subprocess.Popen(command, start_new_session=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True) as process:
        try:
            stdout, _ = process.communicate(timeout=seconds)
            if process.returncode:
                raise ValueError('DIAGNOSTIC_CHILD_FAILED')
            if len(stdout) > 65536:
                raise ValueError('DIAGNOSTIC_OUTPUT_TOO_LARGE')
            return json.loads(stdout.splitlines()[-1])
        finally:
            try: os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError: pass
            try: process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try: os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError: pass
                process.wait(timeout=3)


async def claim_once(stub, dict_id, key, value):
    """No retries even for an ambiguous atomic claim result (pinned private SDK)."""
    from modal.dict import _serialize_dict
    from modal_proto import api_pb2
    request = api_pb2.DictUpdateRequest(dict_id=dict_id, updates=_serialize_dict({key: value}), if_not_exists=True)
    response = await stub.DictUpdate(request, retry=None, timeout=10)
    if not response.created:
        raise ValueError('REMOTE_ATTEMPT_ALREADY_CONSUMED')


async def diagnostic(plan, key, expires_at):
    """Single native/BF16 diagnostic in an existing image, never model inference."""
    import asyncio
    from modal.client import _Client
    from modal_proto import api_pb2
    from importlib import metadata
    if time.time() >= expires_at or plan['phase'] != 'kernel_bf16':
        raise ValueError('REMOTE_SCOPE_OR_DEADLINE')
    client = await _Client.from_env()
    claims = await client._stub.DictGetOrCreate(api_pb2.DictGetOrCreateRequest(
        deployment_name=plan['replay_dict'], environment_name='main'), retry=None, timeout=10)
    await claim_once(client._stub, claims.dict_id, key+':body',
                     dict(state='CONSUMED', fingerprint=plan['fingerprint'], expires_at=expires_at))
    if time.time() >= expires_at:
        raise ValueError('REMOTE_DEADLINE_EXPIRED_AFTER_CLAIM')
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1')
    receipt = json.loads(Path('/opt/step3c4/runtime-imports.json').read_text())
    if receipt['runtime_fingerprint'] != plan['runtime_fingerprint'] or receipt['flash_wheel_sha256'] != '58853b28a5a926cae14402bfd8d4d93a45ebf8f9e79533f37ab09d0d77a99c05':
        raise ValueError('EXISTING_IMAGE_RECEIPT_MISMATCH')
    path = Path('/opt/step3c4/runtime/gpu_numerics.py')
    if hashlib.sha256(path.read_bytes()).hexdigest() != plan['diagnostic_sha256']:
        raise ValueError('DIAGNOSTIC_SOURCE_CHANGED')
    if metadata.version('modal') != '1.7.0':
        raise ValueError('SDK_CHANGED')
    remaining = min(150, int(expires_at-time.time())-15)
    if remaining <= 0:
        raise ValueError('REMOTE_DEADLINE_EXPIRED')
    code = ("import sys,json,importlib.metadata as m;"
            "assert sys.version_info[:3]==(3,11,18);"
            "assert m.version('torch')=='2.6.0+cu124';"
            "assert m.version('flash-attn')=='2.7.4.post1';"
            "sys.path.insert(0,'/opt/step3c4/runtime');"
            "import prepare_runtime;assert prepare_runtime.verify_versions()==116;"
            "import gpu_numerics;print(json.dumps(gpu_numerics.run_gpu(),allow_nan=False))")
    value = await asyncio.to_thread(bounded, ['python3', '-B', '-c', code], remaining)
    if time.time() >= expires_at:
        raise ValueError('REMOTE_DEADLINE_EXPIRED')
    return dict(schema='longcat.stage2.native-result.v1', plan_fingerprint=plan['fingerprint'],
                claim_key=key, task_id=os.environ.get('MODAL_TASK_ID'), runtime_fingerprint=plan['runtime_fingerprint'],
                diagnostic_sha256=plan['diagnostic_sha256'], numerical=value, production_approval='UNREVIEWED')
