"""CPU builder entry: atomic remote claim, bounded child group, no model path."""
import json
import os
from pathlib import Path
import signal
import subprocess
import time

def run_bounded(command,timeout):
    process=subprocess.Popen(command,start_new_session=True)
    try:
        code=process.wait(timeout=timeout)
        if code:raise subprocess.CalledProcessError(code,command)
    finally:
        try:os.killpg(process.pid,signal.SIGTERM)
        except ProcessLookupError:pass
        try:process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            process.wait(timeout=5)

def install_runtime(guard_dict,key,expires_at,runtime_fingerprint,adapter_fingerprint,environment):
    import modal
    from .guard import consume
    os.environ['CUDA_VISIBLE_DEVICES']=''
    claims=modal.Dict.from_name(guard_dict,environment_name=environment,create_if_missing=False)
    consume(claims,key,expires_at,runtime_fingerprint)
    remaining=min(1600,int(expires_at-time.time())-15)
    if remaining<=0:raise ValueError('REMOTE_DEADLINE_EXPIRED')
    # Same accepted installer/source bytes; only its timeout parameter is bounded
    # by this invocation's absolute expiry as well as the server-side limit.
    code="import sys;sys.path.insert(0,'/opt/step3c4/runtime');import prepare_runtime as p;assert p.runtime_fingerprint()==sys.argv[1];p.install('/tmp/longcat-runtime-artifacts',timeout=int(sys.argv[2]))"
    run_bounded(['python3','-B','-c',code,runtime_fingerprint,str(remaining)],remaining)
    if time.time()>=expires_at:raise ValueError('REMOTE_DEADLINE_EXPIRED')
    path=Path('/opt/step3c4/runtime-imports.json');value=json.loads(path.read_text())
    if value.get('runtime_fingerprint')!=runtime_fingerprint:raise ValueError('REMOTE_RUNTIME_MISMATCH')
    value.update(stage1_adapter_fingerprint=adapter_fingerprint,stage1_claim_key=key)
    temporary=path.with_suffix('.tmp')
    with temporary.open('w') as out:
        json.dump(value,out,sort_keys=True);out.flush();os.fsync(out.fileno())
    os.replace(temporary,path)
