"""Isolated CPU-only synthetic fixtures. No production approval or live SDK."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import controller as c


class SyntheticBackend:
    synthetic = True

    def __init__(self, mode="success", *, settled=True, cost="0.25"):
        self.mode, self.settled, self.cost = mode, settled, cost
        self.calls = []
        self.resource = "NOT_FOUND"
        self.create_args = None

    async def create(self, key, **kwargs):
        self.calls.append("create")
        self.create_args = kwargs
        self.resource = "RUNNING"
        if self.mode == "create_failure":
            raise RuntimeError("FAKE_SENSITIVE_INPUT")
        if self.mode == "create_hang":
            await asyncio.Event().wait()

    async def run(self, key, plan, timeout):
        self.calls.append("run")
        if self.mode == "failure":
            raise RuntimeError("FAKE_SENSITIVE_INPUT")
        if self.mode == "hang":
            await asyncio.Event().wait()
        if self.mode == "cancel":
            raise asyncio.CancelledError
        return 7 if self.mode == "nonzero" else 0

    async def export(self, key):
        self.calls.append("export")
        if self.mode == "export_failure":
            raise RuntimeError("FAKE_SENSITIVE_INPUT")
        if self.mode == "export_hang":
            await asyncio.Event().wait()

    async def terminate(self, key):
        self.calls.append("terminate")
        if self.mode == "cleanup_failure":
            raise RuntimeError("FAKE_SENSITIVE_INPUT")
        if self.mode == "cleanup_hang":
            await asyncio.Event().wait()
        self.resource = "TERMINATED"

    async def status(self, key):
        self.calls.append("status")
        return self.resource

    async def billing(self, key):
        self.calls.append("billing")
        if self.mode == "billing_failure":
            raise RuntimeError("FAKE_SENSITIVE_INPUT")
        return self.settled, self.cost


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="step3c2-synthetic-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        assets = []
        for kind in ["image", "voice"]:
            path = self.root / (kind + ".fixture")
            data = ("SYNTHETIC TEST ONLY " + kind).encode()
            path.write_bytes(data)
            assets.append(c.Asset("synthetic-" + kind, kind, hashlib.sha256(data).hexdigest(),
                                  "SYNTHETIC TEST APPROVAL ONLY", path))
        self.plan = c.Plan(tuple(assets), "synthetic-character", "synthetic-rev-1",
                           "SYNTHETIC TEST PROMPT ONLY", "SYNTHETIC TEST DIALOGUE ONLY",
                           "a" * 64, "sha256:" + "b" * 64, deadline_s=0.05,
                           command_timeout_s=0.02, cleanup_call_timeout_s=0.05)
        self.gates = c.Gates(True, True, "SYNTHETIC LICENSE ONLY", True, True)
        self.ledger = c.Ledger(self.root / "ledger")

    def auth(self, plan=None, **kwargs):
        return replace(c.Authorization("SYNTHETIC-AUTHORIZATION", (plan or self.plan).fingerprint(),
                                       "3.00", "SYNTHETIC ONLY", True), **kwargs)

    def run_case(self, backend=None, plan=None, auth=None, gates=None):
        return asyncio.run(c.run_once(plan or self.plan, auth or self.auth(plan),
                                      gates or self.gates, backend or SyntheticBackend(), self.ledger))

    def rejection(self, code, *, plan=None, auth=None, gates=None, backend=None):
        backend = backend or SyntheticBackend()
        with self.assertRaisesRegex(c.Rejected, "^" + code + "$"):
            self.run_case(backend, plan, auth, gates)
        self.assertEqual(backend.calls, [])
        self.assertFalse(self.ledger.directory.exists())

    def test_success_exports_then_immediately_terminates(self):
        backend = SyntheticBackend()
        result = self.run_case(backend)
        self.assertEqual(result, c.Outcome("COMPLETED", "CONFIRMED", "TERMINATED", "SETTLED", "0.25"))
        self.assertEqual(backend.calls, ["create", "run", "export", "terminate", "status", "billing"])
        self.assertEqual(backend.create_args, {"gpu": "H200", "gpu_count": 1, "region": "in",
                                             "cpu": (8, 8), "memory": (262144, 262144), "timeout": 360})

    def test_execution_failure_cleanup_no_retry(self):
        backend = SyntheticBackend("failure")
        result = self.run_case(backend)
        self.assertEqual((result.status, result.cleanup), ("FAILED", "CONFIRMED"))
        self.assertEqual(backend.calls.count("create"), 1)
        self.assertEqual(backend.calls.count("run"), 1)
        self.assertNotIn("export", backend.calls)

    def test_nonzero_exit_cleanup(self):
        result = self.run_case(SyntheticBackend("nonzero"))
        self.assertEqual((result.status, result.cleanup), ("FAILED", "CONFIRMED"))

    def test_independent_timeout_when_backend_run_never_returns(self):
        backend = SyntheticBackend("hang")
        result = self.run_case(backend)
        self.assertEqual((result.status, result.cleanup), ("TIMED_OUT", "CONFIRMED"))
        self.assertEqual(backend.calls.count("run"), 1)

    def test_timeout_during_creation_reconciles_by_attempt_key(self):
        result = self.run_case(SyntheticBackend("create_hang"))
        self.assertEqual((result.status, result.cleanup), ("TIMED_OUT", "CONFIRMED"))

    def test_creation_response_failure_still_cleans_up(self):
        backend = SyntheticBackend("create_failure")
        result = self.run_case(backend)
        self.assertEqual((result.status, result.cleanup), ("FAILED", "CONFIRMED"))
        self.assertNotIn("run", backend.calls)

    def test_export_failure_cleans_up(self):
        result = self.run_case(SyntheticBackend("export_failure"))
        self.assertEqual((result.status, result.cleanup), ("FAILED", "CONFIRMED"))

    def test_export_timeout_cleans_up(self):
        result = self.run_case(SyntheticBackend("export_hang"))
        self.assertEqual((result.status, result.cleanup), ("TIMED_OUT", "CONFIRMED"))

    def test_external_cancellation_cleans_up(self):
        result = self.run_case(SyntheticBackend("cancel"))
        self.assertEqual((result.status, result.cleanup), ("CANCELLED", "CONFIRMED"))

    def test_cleanup_failure_not_misreported_as_confirmation(self):
        result = self.run_case(SyntheticBackend("cleanup_failure"))
        self.assertEqual((result.cleanup, result.resource_status), ("UNCONFIRMED", "RUNNING"))

    def test_hung_cleanup_is_bounded_and_reported(self):
        result = self.run_case(SyntheticBackend("cleanup_hang"))
        self.assertEqual((result.cleanup, result.resource_status), ("UNCONFIRMED", "RUNNING"))

    def test_billing_pending_not_treated_as_zero(self):
        result = self.run_case(SyntheticBackend(settled=False, cost=None))
        self.assertEqual((result.billing, result.gross_cost_usd), ("PENDING", None))

    def test_billing_failure_does_not_hide_termination(self):
        result = self.run_case(SyntheticBackend("billing_failure"))
        self.assertEqual((result.cleanup, result.billing), ("CONFIRMED", "UNKNOWN"))

    def test_settled_over_budget_is_visible(self):
        result = self.run_case(SyntheticBackend(cost="3.01"))
        self.assertEqual(result.billing, "OVER_BUDGET")

    def test_duplicate_execution_prevented_across_controller_instances(self):
        self.run_case()
        self.ledger = c.Ledger(self.root / "ledger")
        backend = SyntheticBackend()
        with self.assertRaisesRegex(c.Rejected, "DUPLICATE_AUTHORIZATION"):
            self.run_case(backend)
        self.assertEqual(backend.calls, [])

    def test_exclusive_claim_under_concurrent_threads(self):
        def claim():
            try:
                return self.ledger.claim("same-synthetic-approval", "a" * 64)
            except c.Rejected:
                return "duplicate"
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: claim(), range(2)))
        self.assertEqual(results.count("duplicate"), 1)

    def test_partial_claim_is_not_reused(self):
        self.ledger.directory.mkdir()
        key = hashlib.sha256(self.auth().authorization_id.encode()).hexdigest()
        (self.ledger.directory / (key + ".claimed")).write_bytes(b"")
        backend = SyntheticBackend()
        with self.assertRaisesRegex(c.Rejected, "DUPLICATE_AUTHORIZATION"):
            self.run_case(backend)
        self.assertEqual(backend.calls, [])

    def test_claim_survives_separate_python_execution(self):
        self.run_case()
        code = ("import sys; from pathlib import Path; from controller import Ledger,Rejected; "
                "ledger=Ledger(Path(sys.argv[1]));\n"
                "try: ledger.claim('SYNTHETIC-AUTHORIZATION','a'*64)\n"
                "except Rejected: print('DUPLICATE')\n")
        result = subprocess.run([sys.executable, "-B", "-c", code, str(self.ledger.directory)],
                                cwd=Path(__file__).parent, capture_output=True, text=True, timeout=10,
                                env={"SYSTEMROOT": "C:\\Windows"} if sys.platform == "win32" else {})
        self.assertEqual((result.returncode, result.stdout.strip()), (0, "DUPLICATE"))

    def test_missing_asset_rejected(self):
        self.plan.assets[0].path.unlink()
        self.rejection("MISSING_ASSET")

    def test_modified_asset_rejected(self):
        self.plan.assets[0].path.write_bytes(b"MODIFIED SYNTHETIC FIXTURE")
        self.rejection("ASSET_MODIFIED")

    def test_missing_voice_not_silently_omitted(self):
        self.rejection("MISSING_ASSET", plan=replace(self.plan, assets=self.plan.assets[:1]))

    def test_unapproved_assets_rejected(self):
        self.rejection("ASSET_APPROVAL_REQUIRED", gates=replace(self.gates, assets_approved=False))

    def test_missing_dialogue_rejected(self):
        self.rejection("INSTRUCTIONS_REQUIRED", plan=replace(self.plan, dialogue=""))

    def test_budget_authorization_required(self):
        self.rejection("AUTHORIZATION_REQUIRED", auth=self.auth(approved=False))

    def test_insufficient_budget_authorization_rejected(self):
        self.rejection("BUDGET_NOT_AUTHORIZED", auth=self.auth(max_gross_usd="2.99"))

    def test_multiple_attempt_authorization_rejected(self):
        self.rejection("AUTHORIZATION_REQUIRED", auth=self.auth(attempts=2))

    def test_plan_change_invalidates_authorization(self):
        self.rejection("AUTHORIZATION_MISMATCH", plan=replace(self.plan, dialogue="CHANGED"), auth=self.auth())

    def test_extended_lifetime_fails_three_dollar_budget(self):
        self.rejection("BUDGET_INFEASIBLE", plan=replace(self.plan, server_timeout_s=600))

    def test_nan_budget_rejected(self):
        self.rejection("INVALID_BUDGET", auth=self.auth(max_gross_usd="NaN"))

    def test_underpriced_resources_rejected(self):
        self.rejection("RATE_UNVERIFIED", plan=replace(self.plan, hourly_compute_usd="0"))

    def test_invalid_timeout_order_rejected(self):
        self.rejection("INVALID_TIMEOUTS", plan=replace(self.plan, command_timeout_s=1))

    def test_unresolved_license_rejected(self):
        self.rejection("LICENSE_UNRESOLVED", gates=replace(self.gates, license_eligible=False))

    def test_us_storage_unresolved_rejected(self):
        self.rejection("LICENSE_UNRESOLVED", gates=replace(self.gates, storage_compliant=False))

    def test_runtime_unresolved_rejected(self):
        self.rejection("RUNTIME_UNRESOLVED", gates=replace(self.gates, runtime_verified=False))

    def test_mutable_image_rejected(self):
        self.rejection("RUNTIME_UNRESOLVED", plan=replace(self.plan, image_digest="latest"))

    def test_quality_baseline_cannot_be_lowered(self):
        self.rejection("BASELINE_CHANGED", plan=replace(self.plan, configuration={**c.BASELINE, "steps": 20}))

    def test_live_backend_disabled_even_with_synthetic_approvals(self):
        backend = SyntheticBackend()
        backend.synthetic = False
        self.rejection("LIVE_EXECUTION_DISABLED", backend=backend)

    def test_fingerprint_excludes_local_asset_paths(self):
        copy = self.root / "image-copy.fixture"
        copy.write_bytes(self.plan.assets[0].path.read_bytes())
        moved = replace(self.plan, assets=(replace(self.plan.assets[0], path=copy), self.plan.assets[1]))
        self.assertEqual(self.plan.fingerprint(), moved.fingerprint())

    def test_credentials_and_remote_logs_not_read_or_persisted(self):
        class PoisonEnvironment:
            def __getattr__(self, _):
                raise AssertionError("ENVIRONMENT_ACCESS_FORBIDDEN")
            def __getitem__(self, _):
                raise AssertionError("ENVIRONMENT_ACCESS_FORBIDDEN")
        auth = self.auth(authorization_id="FAKE_SENSITIVE_INPUT")
        async def exercise():
            # Create the stdlib event loop before installing the strict guard;
            # asyncio itself reads PYTHONASYNCIODEBUG during loop construction.
            with patch.object(c.os, "environ", PoisonEnvironment()):
                return await c.run_once(self.plan, auth, self.gates,
                                        SyntheticBackend("failure"), self.ledger)
        result = asyncio.run(exercise())
        persisted = "".join(p.name + p.read_text() for p in self.ledger.directory.iterdir())
        self.assertNotIn("FAKE_SENSITIVE_INPUT", persisted + repr(result))

    def test_inspection_entry_point_cannot_execute(self):
        result = subprocess.run([sys.executable, "-B", str(Path(c.__file__)), "--execute"],
                                capture_output=True, text=True, timeout=10,
                                env={"SYSTEMROOT": "C:\\Windows"} if sys.platform == "win32" else {})
        self.assertEqual(result.returncode, 2)
        self.assertIn("unrecognized arguments", result.stderr)

    def test_checked_in_spec_remains_blocked_and_preserves_baseline(self):
        spec = json.loads(Path(c.__file__).with_name("runtime-spec.json").read_text())
        self.assertEqual(spec["baseline"], c.BASELINE)
        self.assertTrue(all(value is False for value in spec["gates"].values()))
        self.assertIsNone(spec["runtime"]["full_runtime_image_digest"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
