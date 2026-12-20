"""One authorized LongCat attempt, with injectable CPU-only backend tests."""
from __future__ import annotations

import asyncio
from copy import deepcopy
from dataclasses import asdict, dataclass
from pathlib import Path
import threading
import time

from .core import Blocked, amount, atomic_json, check_authorization, claim, validate
from .models import isolated_directory


@dataclass(frozen=True)
class Result:
    execution: str = "FAILED"
    cleanup: str = "NOT_CREATED"
    resource: str = "NOT_CREATED"
    outputs: str = "NOT_RETRIEVED"
    billing: str = "UNKNOWN"
    actual_cost_usd: str | None = None
    production_approval: str = "UNREVIEWED"
    elapsed_s: float = 0.0


async def run(plan: dict, auth: dict, backend, ledger: Path, outputs: Path,
              *, cleanup_timeout=15.0) -> Result:
    # All gates run before adapter.prepare, including lazy SDK import.
    plan, auth = deepcopy(plan), deepcopy(auth)
    validate(plan, generation=True)
    check_authorization(plan, auth)
    outputs = isolated_directory(outputs)
    ledger = isolated_directory(ledger)
    key = claim(ledger, auth["authorization_id"], plan["plan_fingerprint"])
    outputs = outputs / key
    if outputs.exists():
        raise Blocked("OUTPUT_DIRECTORY_EXISTS")
    outputs.mkdir(parents=True)
    atomic_json(outputs / "attempt.json", {"key": key, "plan_sha256": plan["plan_fingerprint"], "state": "CLAIMED"})
    loop, task = asyncio.get_running_loop(), asyncio.current_task()
    active, expired = threading.Event(), threading.Event()
    active.set()

    def cancel_active():
        if active.is_set():
            task.cancel()

    def expire():
        if active.is_set():
            expired.set()
            loop.call_soon_threadsafe(cancel_active)

    timer = threading.Timer(plan["deadline_s"], expire)
    timer.daemon = True
    allocated = False
    execution, cleanup, resource = "FAILED", "NOT_CREATED", "NOT_CREATED"
    retrieved, billing, cost = "NOT_RETRIEVED", "UNKNOWN", None
    start = time.monotonic()
    timer.start()
    try:
        await backend.prepare(key, plan, outputs)
        allocated = True  # create can succeed remotely and lose its response
        await backend.create(key, plan)
        # Independent whole-attempt timer plus an enforced command-call bound.
        code = await asyncio.wait_for(backend.execute(key, plan), timeout=plan["command_timeout_s"] + 5)
        execution = "COMPLETED" if code == 0 else "FAILED"
    except asyncio.TimeoutError:
        execution = "TIMED_OUT"
    except asyncio.CancelledError:
        execution = "TIMED_OUT" if expired.is_set() else "CANCELLED"
    except Exception:
        execution = "FAILED"  # no exception text or remote stdout enters receipts
    finally:
        active.clear()
        timer.cancel()
        if allocated:
            cleanup = "UNCONFIRMED"
            try:
                await asyncio.wait_for(backend.terminate(key), cleanup_timeout)
                cleanup = "REQUESTED"
            except (Exception, asyncio.CancelledError):
                pass
            try:
                state = await asyncio.wait_for(backend.status(key), cleanup_timeout)
                resource = state if state in {"TERMINATED", "RUNNING", "NOT_FOUND"} else "UNKNOWN"
            except (Exception, asyncio.CancelledError):
                resource = "UNKNOWN"
            if cleanup == "REQUESTED" and resource == "TERMINATED":
                cleanup = "CONFIRMED"
            else:
                cleanup = "UNCONFIRMED"
            if hasattr(backend, "identity"):
                try:
                    atomic_json(outputs / "resource.json", backend.identity(key))
                except Exception:
                    pass
        # Retrieve only after shutdown; never hold a GPU during local review.
        if execution == "COMPLETED" and cleanup == "CONFIRMED":
            try:
                await asyncio.wait_for(backend.retrieve(key, outputs), 120)
                retrieved = "VERIFIED"
            except (Exception, asyncio.CancelledError):
                retrieved = "FAILED"
        try:
            evidence = await asyncio.wait_for(backend.billing(key), cleanup_timeout)
            if evidence.get("scope") == "attempt" and evidence.get("settled") is True:
                cost = str(amount(evidence["gross_usd"]))
                billing = "OVER_BUDGET" if amount(cost) > amount(plan["budget_usd"]) else "SETTLED"
            elif evidence.get("scope") == "workspace":
                billing = "PENDING_WORKSPACE_AGGREGATE"
            else:
                billing = "PENDING"
        except (Exception, asyncio.CancelledError):
            pass
        if hasattr(backend, "billing_evidence"):
            atomic_json(outputs / "billing.json", backend.billing_evidence)
        result = Result(execution, cleanup, resource, retrieved, billing, cost,
                        elapsed_s=round(time.monotonic() - start, 6))
        atomic_json(outputs / "result.json", asdict(result))
    return result
