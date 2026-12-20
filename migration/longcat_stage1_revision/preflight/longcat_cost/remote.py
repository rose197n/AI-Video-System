"""Stage 1 receipt only. No model/GPU/generation entry point."""
import json
from pathlib import Path
import time

def probe_image(runtime_fingerprint,adapter_fingerprint,key,expires_at):
    if time.time()>=expires_at:raise ValueError('REMOTE_DEADLINE_EXPIRED')
    value=json.loads(Path('/opt/step3c4/runtime-imports.json').read_text())
    if value.get('runtime_fingerprint')!=runtime_fingerprint or value.get('stage1_adapter_fingerprint')!=adapter_fingerprint or value.get('stage1_claim_key')!=key:
        raise ValueError('STAGE1_RECEIPT_MISMATCH')
    if any(value.get(k) is not True for k in ['imports_passed','commercial_mdx_only','no_gpu_build']):raise ValueError('CPU_IMPORT_PROBE_FAILED')
    return value
