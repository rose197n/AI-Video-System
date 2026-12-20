"""Stage 3 compatibility adapter for the pinned Stage 1 read-back verifier.

The verified runtime image's preflight/step3c4/models.py remains unchanged.
Its _target rejects the trusted caller-supplied /models mount-root symlink
because it checks every parent through root. This adapter keeps the same
path validation, symlink rejection below root, path-escape guard, full size
and SHA-256 read-back verification, and receipt schema while allowing only
the trusted mount root itself to be the provider's symlink.
"""
from pathlib import Path
from preflight.step3c4.core import Blocked, fingerprint, relative_path, sha_file


def _target(root, relative):
    root = Path(root)
    p = root / relative_path(relative)
    probe = p
    while probe != root and probe != probe.parent:
        if probe.is_symlink():
            raise Blocked("SYMLINK_IN_MODEL_STORE")
        probe = probe.parent
    if root.resolve() not in p.resolve().parents:
        raise Blocked("MODEL_PATH_ESCAPE")
    return p


def verify(root, specification):
    root = Path(root)
    for f in specification["files"]:
        p = _target(root, "models/" + f["destination"])
        try:
            if p.stat().st_size != f["bytes"] or sha_file(p) != f["sha256"]:
                raise Blocked("MODEL_INTEGRITY_FAILED")
        except OSError:
            raise Blocked("MODEL_MISSING") from None
    return {"schema": "longcat.models.v1", "verified": True,
            "manifest_fingerprint": fingerprint(specification),
            "files": len(specification["files"]),
            "bytes": sum(f["bytes"] for f in specification["files"])}
