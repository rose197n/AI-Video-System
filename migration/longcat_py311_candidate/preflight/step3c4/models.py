"""Checksum-addressed model storage. Network use requires Phase A approval."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
import urllib.request

from .core import Blocked, ROOT, atomic_json, check_authorization, claim, fingerprint, relative_path, sha_file, validate


def manifest(path=None):
    value = json.loads(Path(path or ROOT / "models.json").read_text(encoding="utf-8"))
    seen = set()
    for f in value["files"]:
        dest = str(relative_path(f["destination"]))
        if dest in seen or not re.fullmatch(r"[0-9a-f]{64}", f.get("sha256", "")):
            raise Blocked("INVALID_MODEL_MANIFEST")
        if not isinstance(f["bytes"], int) or f["bytes"] < 1:
            raise Blocked("INVALID_MODEL_SIZE")
        seen.add(dest)
        expected = f"https://huggingface.co/{f['repo']}/resolve/{f['revision']}/{f['path']}"
        if f.get("url") != expected or not re.fullmatch(r"[0-9a-f]{40}", f["revision"]):
            raise Blocked("UNPINNED_MODEL_URL")
        relative_path(f["path"])
    return value


def isolated_directory(path: Path) -> Path:
    p = Path(path).resolve()
    project = ROOT.parents[1].resolve()
    if p == project or project in p.parents:
        allowed = [ROOT / n for n in ["cache", "state", "outputs", "build"]]
        if not any(p == a.resolve() or a.resolve() in p.parents for a in allowed):
            raise Blocked("LOCKED_PROJECT_WRITE_REJECTED")
    return p


def _target(root: Path, relative: str) -> Path:
    p = root / relative_path(relative)
    for parent in [p, *p.parents]:
        if parent == root.parent:
            break
        if parent.is_symlink():
            raise Blocked("SYMLINK_IN_MODEL_STORE")
    if root.resolve() not in p.resolve().parents:
        raise Blocked("MODEL_PATH_ESCAPE")
    return p


def http_stream(url: str, remaining_s: float):
    """One request only. No auth header, token, retry or resume behavior."""
    return urllib.request.urlopen(url, timeout=min(30, max(0.1, remaining_s)))


def populate(root: Path, specification: dict, *, fetch=http_stream, deadline_s=2520,
             free_margin=5 * 1024**3) -> dict:
    """Internal worker; public command performs authorization before calling.

    Tests inject tiny synthetic manifests and memory streams. Never retries a
    failed HTTP request, never replaces a corrupt historical object silently.
    """
    root = isolated_directory(root)
    root.mkdir(parents=True, exist_ok=True)
    objects = _target(root, "objects/sha256")
    objects.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + deadline_s
    missing = {f["sha256"]: f["bytes"] for f in specification["files"] if not (objects / f["sha256"]).exists()}
    if shutil.disk_usage(root).free < sum(missing.values()) + free_margin:
        raise Blocked("INSUFFICIENT_MODEL_DISK")
    reused, downloaded = 0, 0
    for f in specification["files"]:
        if time.monotonic() >= deadline:
            raise Blocked("DOWNLOAD_DEADLINE")
        sha = f["sha256"]
        if not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise Blocked("INVALID_CHECKSUM")
        obj = _target(root, "objects/sha256/" + sha)
        if obj.exists():
            if obj.stat().st_size != f["bytes"] or sha_file(obj) != sha:
                raise Blocked("CORRUPT_CACHED_OBJECT")
            reused += 1
        else:
            fd, temp = tempfile.mkstemp(prefix=".download-", dir=objects)
            try:
                count, digest = 0, hashlib.sha256()
                with os.fdopen(fd, "wb") as output:
                    with fetch(f["url"], deadline - time.monotonic()) as response:
                        while True:
                            if time.monotonic() >= deadline:
                                raise Blocked("DOWNLOAD_DEADLINE")
                            block = response.read(1024 * 1024)
                            if not block:
                                break
                            count += len(block)
                            if count > f["bytes"]:
                                raise Blocked("MODEL_SIZE_MISMATCH")
                            digest.update(block)
                            output.write(block)
                    output.flush()
                    os.fsync(output.fileno())
                if count != f["bytes"] or digest.hexdigest() != sha:
                    raise Blocked("MODEL_CHECKSUM_MISMATCH")
                # Exclusive publication: another writer never gets overwritten.
                try:
                    os.link(temp, obj)
                except FileExistsError:
                    if obj.stat().st_size != count or sha_file(obj) != sha:
                        raise Blocked("CACHE_PUBLICATION_CONFLICT") from None
                downloaded += 1
            finally:
                if os.path.exists(temp):
                    os.unlink(temp)
        dest = _target(root, "models/" + f["destination"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            if not dest.is_file() or dest.stat().st_size != f["bytes"] or sha_file(dest) != sha:
                raise Blocked("MODIFIED_MODEL_LAYOUT")
        else:
            # Hardlinks preserve the sibling layout without duplicating weights.
            # Unsupported filesystems fail explicitly rather than copying 63 GB.
            os.link(obj, dest)
    receipt = verify(root, specification)
    receipt.update({"downloaded_objects": downloaded, "reused_entries": reused})
    atomic_json(root / "models-ready.json", receipt)
    return receipt


def verify(root: Path, specification: dict) -> dict:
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
            "files": len(specification["files"]), "bytes": sum(f["bytes"] for f in specification["files"])}


def download(plan: dict, auth: dict, store: Path, ledger: Path, *, fetch=http_stream):
    validate(plan)
    if plan["phase"] != "download":
        raise Blocked("PHASE_A_DOWNLOAD_REQUIRED")
    check_authorization(plan, auth)
    ledger = isolated_directory(ledger)
    store = isolated_directory(store)
    claim(ledger, auth["authorization_id"], plan["plan_fingerprint"])
    result = populate(store, manifest(), fetch=fetch, deadline_s=plan["command_timeout_s"])
    setup = plan.get("setup", {})
    if any(setup.get(k) for k in ["app_name", "model_volume", "output_volume"]):
        if not all(setup.get(k) for k in ["app_name", "model_volume", "output_volume"]):
            raise Blocked("INCOMPLETE_STORAGE_SETUP")
        stage_modal(store, plan, result)
    return result


def stage_modal(store: Path, plan: dict, receipt: dict):
    """Future Phase A upload only. No GPU/image build/deployment here."""
    import modal
    setup = plan["setup"]
    create = setup.get("create_storage") is True
    modal.App.lookup(setup["app_name"], create_if_missing=create)
    volume = modal.Volume.from_name(setup["model_volume"], create_if_missing=create)
    modal.Volume.from_name(setup["output_volume"], create_if_missing=create).hydrate()
    specification = manifest()
    try:
        prior = json.loads(b"".join(volume.read_file("models-ready.json")))
    except (modal.exception.NotFoundError, FileNotFoundError):
        prior = None
    if prior is not None:
        if prior.get("manifest_fingerprint") != receipt["manifest_fingerprint"]:
            raise Blocked("REMOTE_MANIFEST_CONFLICT")
        return  # Runtime still verifies every binary; never trust marker alone.
    with volume.batch_upload(force=False) as batch:
        for f in specification["files"]:
            relative = "models/" + f["destination"]
            batch.put_file(Path(store) / relative, relative)
        batch.put_file(Path(store) / "models-ready.json", "models-ready.json")
