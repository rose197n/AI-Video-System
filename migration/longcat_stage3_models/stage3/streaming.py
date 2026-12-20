"""Selected streaming helper, adapted for Modal Volume placeholder statfs; see reuse-manifest.json."""
import errno
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import time
import urllib.request


def stream_models(root, specification, expires_at, fetch=None, margin=5*1024**3,
                  check_free_space=True):
    """Unique-hash manifest -> one persistent binary, no Volume hardlink assumption.

    The caller-supplied root may itself be the provider's Volume mount symlink;
    only components strictly beneath it are rejected when symlinks. Modal
    Volumes return placeholder values for statfs/statvfs (including
    shutil.disk_usage), so a mounted Volume disables that unreliable check and
    relies on provider capacity enforcement plus explicit ENOSPC handling.
    Real local filesystems keep the default free-space safeguard.
    """
    from preflight.step3c4.core import relative_path,sha_file
    entries = specification['files']
    paths = [relative_path(f['destination']) for f in entries]
    if len({f['sha256'] for f in entries}) != len(entries):
        raise ValueError('DUPLICATE_MODEL_HASH_REQUIRES_EXPLICIT_LAYOUT')
    root = Path(root)
    root.mkdir(parents=True,exist_ok=True)
    missing = sum(f['bytes'] for f,p in zip(entries,paths) if not (root/'models'/p).exists())
    if check_free_space and shutil.disk_usage(root).free < missing+margin:
        raise ValueError('INSUFFICIENT_MODEL_DISK')
    downloaded,reused = 0,0
    fetch = fetch or (lambda url: urllib.request.urlopen(url,timeout=30))
    for f,rel in zip(entries,paths):
        if time.time() >= expires_at:
            raise ValueError('REMOTE_DEADLINE_EXPIRED')
        dest = root/'models'/rel
        probe = dest
        while probe != root and probe != probe.parent:
            if probe.is_symlink():
                raise ValueError('SYMLINK_REJECTED')
            probe = probe.parent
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
                    try:
                        output.write(block)
                    except OSError as error:
                        if error.errno == errno.ENOSPC:
                            raise ValueError('INSUFFICIENT_MODEL_DISK') from None
                        raise
                try:
                    output.flush()
                    os.fsync(output.fileno())
                except OSError as error:
                    if error.errno == errno.ENOSPC:
                        raise ValueError('INSUFFICIENT_MODEL_DISK') from None
                    raise
            if count!=f['bytes'] or digest.hexdigest()!=f['sha256']:
                raise ValueError('MODEL_INTEGRITY_FAILED')
            if dest.exists():raise ValueError('MODEL_PUBLICATION_CONFLICT')
            os.replace(name,dest)
            downloaded+=1
        finally:
            if os.path.exists(name):os.unlink(name)
    return dict(downloaded=downloaded,reused=reused)
