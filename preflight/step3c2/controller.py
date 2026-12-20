"""Step 3C.2: offline lifecycle contract. No Modal import or live adapter.

The only executable entry point reports blocked readiness. Lifecycle exercises
require an explicitly synthetic backend and isolated synthetic authorization.
No try/finally can guarantee remote cleanup after process death or network loss.
"""
from __future__ import annotations

import argparse
import asyncio
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
import os
from pathlib import Path
import re
import threading


BASELINE = {
    "checkpoint": "MiniMaxAI/MiniMax-H3",
    "revision": "12253298adb81e36757eabebb81d2ba1c0cc70cc",
    "inference_commit": "37b34bee50ed714fae7cd419b68051ba65c4c335",
    "variant": "ref2va", "precision": "bf16", "gpu": "H200", "gpu_count": 1,
    "width": 768, "height": 1344, "frames": 124, "fps": 24, "steps": 50,
    "quality": "exact", "seed": 0, "reference_resize_mode": "max",
    "flow_shift": 12.0, "audio_flow_shift": 3.0,
    "image_reference_noise_timestep": 0.999, "audio_reference_noise_timestep": 1.0,
    "encoder_offload": "layerwise", "cpu": 8, "ram_gib": 256, "region": "in",
}


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def money(value: str) -> Decimal:
    try:
        result = Decimal(value)
        if not result.is_finite() or result < 0:
            raise ValueError
        return result
    except (InvalidOperation, ValueError, TypeError):
        raise Rejected("INVALID_BUDGET") from None


class Rejected(Exception):
    """Messages are fixed codes: never interpolate input or backend exceptions."""


@dataclass(frozen=True)
class Asset:
    asset_id: str
    kind: str
    sha256: str
    approval_evidence: str
    path: Path = field(repr=False, compare=False)


@dataclass(frozen=True)
class Plan:
    assets: tuple[Asset, ...]
    character_id: str
    identity_revision: str
    prompt: str = field(repr=False)
    dialogue: str = field(repr=False)
    runtime_spec_sha256: str
    image_digest: str
    configuration: dict = field(default_factory=lambda: dict(BASELINE))
    gross_budget_usd: str = "3.00"
    prior_cost_usd: str = "0.25970"
    storage_transfer_usd: str = "0.10"
    reserve_usd: str = "0.49319"
    hourly_compute_usd: str = "21.4711"
    server_timeout_s: int = 360
    deadline_s: float = 330.0
    command_timeout_s: int = 270
    cleanup_call_timeout_s: float = 5.0

    def fingerprint(self) -> str:
        semantic = asdict(self)
        for asset in semantic["assets"]:
            del asset["path"]
        return digest(semantic)


@dataclass(frozen=True)
class Authorization:
    authorization_id: str = field(repr=False)
    plan_fingerprint: str
    max_gross_usd: str
    operator_evidence: str = field(repr=False)
    approved: bool = False
    attempts: int = 1


@dataclass(frozen=True)
class Gates:
    runtime_verified: bool = False
    license_eligible: bool = False
    license_evidence: str = field(default="", repr=False)
    storage_compliant: bool = False
    assets_approved: bool = False


@dataclass(frozen=True)
class Outcome:
    status: str
    cleanup: str
    resource_status: str
    billing: str
    gross_cost_usd: str | None


def validate(plan: Plan, authorization: Authorization, gates: Gates) -> None:
    if not authorization.approved or not authorization.operator_evidence or authorization.attempts != 1:
        raise Rejected("AUTHORIZATION_REQUIRED")
    if not authorization.authorization_id or authorization.plan_fingerprint != plan.fingerprint():
        raise Rejected("AUTHORIZATION_MISMATCH")
    budget = money(plan.gross_budget_usd)
    if budget <= 0 or money(authorization.max_gross_usd) < budget:
        raise Rejected("BUDGET_NOT_AUTHORIZED")
    if money(plan.hourly_compute_usd) != Decimal("21.4711"):
        raise Rejected("RATE_UNVERIFIED")
    if (not math.isfinite(plan.deadline_s) or plan.deadline_s <= 0
            or plan.server_timeout_s <= 0 or plan.command_timeout_s <= 0
            or plan.command_timeout_s >= plan.deadline_s
            or plan.deadline_s > plan.server_timeout_s
            or not math.isfinite(plan.cleanup_call_timeout_s)
            or plan.cleanup_call_timeout_s <= 0):
        raise Rejected("INVALID_TIMEOUTS")
    estimate = (money(plan.prior_cost_usd) + money(plan.storage_transfer_usd)
                + money(plan.reserve_usd)
                + money(plan.hourly_compute_usd) * Decimal(plan.server_timeout_s) / 3600)
    if estimate > budget:
        raise Rejected("BUDGET_INFEASIBLE")
    if plan.configuration != BASELINE:
        raise Rejected("BASELINE_CHANGED")
    if not gates.license_eligible or not gates.license_evidence or not gates.storage_compliant:
        raise Rejected("LICENSE_UNRESOLVED")
    if (not gates.runtime_verified or not re.fullmatch(r"sha256:[0-9a-f]{64}", plan.image_digest)
            or not re.fullmatch(r"[0-9a-f]{64}", plan.runtime_spec_sha256)):
        raise Rejected("RUNTIME_UNRESOLVED")
    if not gates.assets_approved or not plan.character_id or not plan.identity_revision:
        raise Rejected("ASSET_APPROVAL_REQUIRED")
    if not plan.prompt.strip() or not plan.dialogue.strip():
        raise Rejected("INSTRUCTIONS_REQUIRED")
    if not {"image", "voice"} <= {asset.kind for asset in plan.assets}:
        raise Rejected("MISSING_ASSET")
    for asset in plan.assets:
        if (not asset.asset_id or not asset.approval_evidence
                or not re.fullmatch(r"[0-9a-f]{64}", asset.sha256)):
            raise Rejected("ASSET_APPROVAL_REQUIRED")
        try:
            with asset.path.open("rb") as stream:
                checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        except OSError:
            raise Rejected("MISSING_ASSET") from None
        if checksum != asset.sha256:
            raise Rejected("ASSET_MODIFIED")


class Ledger:
    """One durable exclusive marker per authorization. Never delete to retry.

    A failed/partial marker consumes the authorization. Intended for one local
    filesystem, not concurrent independent OneDrive replicas or multiple users.
    """
    def __init__(self, directory: Path):
        self.directory = directory

    def claim(self, authorization_id: str, fingerprint: str) -> str:
        self.directory.mkdir(parents=True, exist_ok=True)
        key = hashlib.sha256(authorization_id.encode()).hexdigest()
        path = self.directory / (key + ".claimed")
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            raise Rejected("DUPLICATE_AUTHORIZATION") from None
        with os.fdopen(fd, "wb") as stream:
            stream.write(json.dumps({"plan_sha256": fingerprint, "state": "CONSUMED"}).encode())
            stream.flush()
            os.fsync(stream.fileno())
        return key


async def run_once(plan: Plan, authorization: Authorization, gates: Gates,
                   backend, ledger: Ledger) -> Outcome:
    """Exercise a synthetic lifecycle only. No shipped live backend exists.

    Backend operations must be cancellation-cooperative and bounded. create
    must associate the attempt key before resource creation, so terminate/status
    can reconcile an allocation whose creation response was lost. Real RPC
    ambiguity and platform rescheduling remain unverified.
    """
    if getattr(backend, "synthetic", False) is not True:
        raise Rejected("LIVE_EXECUTION_DISABLED")
    plan = deepcopy(plan)  # freeze nested caller-owned configuration before awaits
    validate(plan, authorization, gates)
    key = ledger.claim(authorization.authorization_id, plan.fingerprint())
    loop = asyncio.get_running_loop()
    task = asyncio.current_task()
    expired = threading.Event()
    active = threading.Event()
    active.set()

    def cancel_active_task():
        if active.is_set():
            task.cancel()

    def expire():
        if active.is_set():
            expired.set()
            loop.call_soon_threadsafe(cancel_active_task)

    watchdog = threading.Timer(plan.deadline_s, expire)
    watchdog.daemon = True
    started = False
    status, cleanup, resource, billing, gross = "FAILED", "NOT_NEEDED", "NOT_CREATED", "UNKNOWN", None
    watchdog.start()  # independent of backend wait; before resource creation
    try:
        started = True
        await backend.create(key, gpu="H200", gpu_count=1, region="in",
                             cpu=(8, 8), memory=(262144, 262144),
                             timeout=plan.server_timeout_s)
        returncode = await backend.run(key, plan, timeout=plan.command_timeout_s)
        if returncode == 0:
            await backend.export(key)  # export inside deadline, then stop immediately
            status = "COMPLETED"
        else:
            status = "FAILED"
    except asyncio.CancelledError:
        status = "TIMED_OUT" if expired.is_set() else "CANCELLED"
    except Exception:
        status = "FAILED"  # never persist or print exception text or remote logs
    finally:
        active.clear()
        watchdog.cancel()
        if started:
            cleanup = "REQUESTED"
            try:
                await asyncio.wait_for(backend.terminate(key), plan.cleanup_call_timeout_s)
                cleanup = "TERMINATED_REQUESTED"
            except (Exception, asyncio.CancelledError):
                cleanup = "UNCONFIRMED"
            try:
                observed = await asyncio.wait_for(backend.status(key), plan.cleanup_call_timeout_s)
                resource = observed if observed in {"TERMINATED", "RUNNING", "NOT_FOUND"} else "UNKNOWN"
            except (Exception, asyncio.CancelledError):
                resource = "UNKNOWN"
            try:
                settled, raw_cost = await asyncio.wait_for(backend.billing(key), plan.cleanup_call_timeout_s)
                # Real aggregate workspace billing cannot establish attempt cost.
                # A future adapter must supply scoped, settled usage evidence.
                gross = str(money(raw_cost)) if raw_cost is not None else None
                billing = "SETTLED" if settled is True and gross is not None else "PENDING"
                if gross is not None and money(gross) > money(plan.gross_budget_usd):
                    billing = "OVER_BUDGET"
            except (Exception, asyncio.CancelledError):
                billing, gross = "UNKNOWN", None
            if resource == "TERMINATED" and cleanup == "TERMINATED_REQUESTED":
                cleanup = "CONFIRMED"
    return Outcome(status, cleanup, resource, billing, gross)


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline Step 3C.2 readiness inspection; no execution option")
    parser.parse_args()
    spec = json.loads(Path(__file__).with_name("runtime-spec.json").read_text(encoding="utf-8"))
    print(json.dumps({"mode": "NON_EXECUTING", "live_adapter": False,
                      "baseline": BASELINE, "gates": spec["gates"],
                      "decision": "NO-GO", "resources_created": 0}, sort_keys=True))
    return 0  # successful inspection, not readiness approval


if __name__ == "__main__":
    raise SystemExit(main())
