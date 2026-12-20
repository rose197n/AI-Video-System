"""Streaming and read-back verification only; never deserialize model weights."""
import json
from pathlib import Path
import time
from .streaming import stream_models
from .verifier import verify


def download(root, manifest_path, expires_at, fetch=None, check_free_space=True):
    from preflight.step3c4.models import manifest
    spec=manifest(manifest_path)
    result=stream_models(Path(root),spec,expires_at,fetch=fetch,
                         check_free_space=check_free_space)
    # Existing verifier reads every stored file, not a cached ready marker.
    result.update(verify(Path(root),spec))
    if time.time()>=expires_at:raise ValueError('DOWNLOAD_VERIFICATION_DEADLINE')
    result['entries']=[{k:f[k] for k in ['destination','sha256','bytes']} for f in spec['files']]
    return result
