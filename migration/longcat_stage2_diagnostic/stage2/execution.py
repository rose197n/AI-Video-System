"""One explicitly authorized diagnostic attempt, independent deadline and finally cleanup."""
import asyncio
from datetime import datetime, timezone
import math
import threading
import time

from .core import ROOT, atomic, owned, require, claim, validate_run


def validate_result(value, plan, key):
    require(value.get('schema') == 'longcat.stage2.native-result.v1' and value.get('plan_fingerprint') == plan['fingerprint'] and
            value.get('claim_key') == key and value.get('runtime_fingerprint') == plan['runtime_fingerprint'] and
            value.get('diagnostic_sha256') == plan['diagnostic_sha256'] and
            isinstance(value.get('task_id'), str) and value['task_id'].startswith('ta-'), 'REMOTE_RESULT_BINDING_FAILED')
    n = value['numerical']; tol = plan['tolerance']
    expected = {f'dense-{length}-{dim}' for length in [93, 256] for dim in [64, 128, 256]} | {'varlen-35-93-128'}
    require(n['stage'] == 'H200_NATIVE_BF16_NUMERICS' and n['precision'] == 'bf16' and n['tolerance'] == tol and
            n['torch'] == '2.6.0+cu124' and n['cuda'] == '12.4' and 'H200' in n['device'] and
            n['native_module'].endswith('.so') and {x['case'] for x in n['tests']} == expected and len(n['tests']) == 7,
            'NATIVE_BF16_DIAGNOSTIC_REQUIRED')
    for row in n['tests']:
        e = row['errors']
        require(e['finite'] is True and e['allclose'] is True and
                math.isfinite(e['relative_rms']) and 0 <= e['relative_rms'] <= tol['relative_rms_max'] and
                math.isfinite(e['max_abs']) and e['max_abs'] >= 0, 'NUMERICAL_GATE_FAILED')
    require(all(isinstance(n[x], (int, float)) and math.isfinite(n[x]) and n[x] >= 0 for x in ['elapsed_s', 'gpu_peak_allocated', 'gpu_peak_reserved']), 'MEASUREMENT_REQUIRED')


async def run(plan, auth, receipt, backend):
    validate_run(plan, auth, receipt)
    key, expiry = claim(auth, 'stage2', plan)
    directory = owned(ROOT/'outputs'/key); directory.mkdir(parents=True, exist_ok=False)
    atomic(directory/'plan.json', plan); atomic(directory/'authorization.local.json', auth)
    atomic(directory/'recovery-acceptance.local.json', receipt)
    loop, task = asyncio.get_running_loop(), asyncio.current_task()
    active = threading.Event(); active.set(); timed_out = threading.Event()
    end = min(expiry, time.time()+plan['profile']['deadline_s'])
    def cancel():
        if active.is_set():
            timed_out.set(); loop.call_soon_threadsafe(lambda: task.cancel() if active.is_set() else None)
    timer = threading.Timer(max(0, end-time.time()), cancel); timer.daemon = True; timer.start()
    started = time.monotonic()
    result = dict(execution='FAILED', diagnostic='NOT_PASSED', cleanup='UNCONFIRMED',
                  billing='UNVERIFIED', invoice_settlement='UNVERIFIED', progression='BLOCKED', production_approval='UNREVIEWED')
    try:
        await backend.start(plan, key, end)
        atomic(directory/'resource.json', backend.identity())
        value = await backend.work(plan, key, end)
        require(not timed_out.is_set() and time.time() < end, 'LATE_RESULT_REJECTED')
        atomic(directory/'remote-result.json', value)
        validate_result(value, plan, key)
        result.update(execution='COMPLETED', diagnostic='PASS')
    except asyncio.CancelledError:
        result['execution'] = 'TIMED_OUT' if timed_out.is_set() else 'CANCELLED'
    except Exception:
        result['execution'] = 'TIMED_OUT' if timed_out.is_set() else 'FAILED'
    finally:
        active.clear(); timer.cancel()
        stopped = False
        try:
            await asyncio.wait_for(backend.stop(), plan['profile']['cleanup_s']); stopped = True
        except (Exception, asyncio.CancelledError): pass
        try:
            status = await asyncio.wait_for(backend.status(), plan['profile']['status_s'])
            if stopped and status == 'STOPPED': result['cleanup'] = 'CONFIRMED'
        except (Exception, asyncio.CancelledError): pass
        try: atomic(directory/'resource.json', backend.identity())
        except Exception: pass
        try:
            bill = await asyncio.wait_for(backend.billing(), plan['profile']['billing_s'])
            atomic(directory/'billing.json', bill); result['billing'] = 'PENDING_CLOSED_HOUR_RECONCILIATION'
        except (Exception, asyncio.CancelledError): pass
        result['elapsed_s'] = round(time.monotonic()-started, 6)
        atomic(directory/'result.json', result)
    return result
