# Stage 2 startup timeout correction — 15 December 2026

**Local correction: PASS. Corrected cloud/GPU execution: NOT RUN / awaiting fresh approval.** The historical Stage 2 TIMED_OUT/NOT_PASSED result, Stage 1 FAIL, consumed authorizations and existing cloud image are preserved. No timeout was increased, rebuild or GPU retry launched, model downloaded, dependency changed or additional spending authorized.

## Root cause

The controller mixed two event loops around Modal SDK 1.7.0's **process-wide raw client singleton**. `asyncio.run(execution.run(...))` created `_Client.from_env()` on the controller's outer loop. Public `App.run.aio()` subsequently entered Modal/synchronicity's SDK loop while reusing that client's loop-affine gRPC state.

The captured AppCreate and EnvironmentGetOrCreate warnings are the installed SDK's exact **“made outside of task context”** warning. SDK `client.py` records the client cancellation-context owner in `_open`, caches the singleton in `from_env`, and emits that warning in `_call_safely` when the caller is outside the owning context/loop. Synchronicity's `_run_function_async` schedules public `.aio()` work on its own managed loop. `runner._init_local_app_new` waits for App creation and environment lookup before attaching the App and starting heartbeats.

The captured server App `ap-rDulUlMxSs6lc27CLWsPo8` was created at **16:27:29.547251 UTC** and stopped after client disconnection at **16:30:29.697952 UTC**: **180.150701 seconds**. The controller never obtained the App/Function/call IDs or reached diagnostic spawn; its independent deadline recorded TIMED_OUT at **330.062584 seconds**. This is a client/App startup defect, not measured GPU kernel slowness or evidence that a longer H200 timeout is needed.

Evidence: [captured shell log](../migration/longcat_stage2_diagnostic/evidence/stage2-timeout-verification-20261215T1655Z/execution-shell.log), [captured assessment](../migration/longcat_stage2_diagnostic/evidence/stage2-timeout-verification-20261215T1655Z/assessment.json), [installed SDK source locations/hashes and analysis](../migration/longcat_stage2_diagnostic/evidence/stage2-startup-fix-20261215/root-cause.json).

The precise blocked network-frame stack was not captured. The negative local reproduction uses a deterministic loop-affine **fake transport** through the installed SDK's real `_call_safely` and synchronizer, reproducing the warning and pre-heartbeat stall. It is not a live-network replay. The corrected cloud startup remains unverified.

## Minimum correction

- `stage2/__main__.py`: after the existing approval/recovery gates, invoke the unchanged controller using `synchronizer.create_blocking(run)(...)`, replacing `asyncio.run(...)`. Raw client creation, public App/Function calls, heartbeats, independent deadline cancellation, cleanup, status and billing now share the SDK loop.
- `stage2/backend.py`: reject off-SDK-loop entry before client access, and reject a cached client whose recorded owner differs before any RPC. No credentials are inspected or reset.
- Three existing startup-test harnesses now enter that same loop and supply a loop-owned fake client. New regression tests cover the boundary previously hidden by mocks.

[Exact source/test diff](../migration/longcat_stage2_diagnostic/evidence/stage2-startup-fix-20261215/minimum-correction.diff). There is no redesign or inference-code change.

Unchanged: image `im-w3a4hmYSGme9PCBYHDgFzK`; Python 3.11.18; SDK 1.7.0; all locked packages/system closure; exact official FlashAttention wheel; original BF16, FA2, eight-step model recipe, resolution, frame rate, seed, conditioning and revisions; native diagnostic source/tolerances; mounted remote source bytes; GPU/CPU/RAM; **180s server, 120s startup, 150s child, 330s independent deadline**, all cleanup/status/billing limits, and **$0.75 gross** proposal. No fallback, quantization or quality reduction.

## Targeted tests only

| Run | Actual result |
| --- | --- |
| Ten new startup-loop tests, installed Windows SDK 1.7.0 | **10 passed**, 0.454s |
| Same new tests, retained Linux Python 3.11.18 / SDK 1.7.0 | **10 passed**, 3.651s; wrapper 5.339s |
| Three directly affected startup-control tests, Linux | **3 passed**; wrapper 3.380s |
| Prior full 56 / 118 / 35 suites and complete native CPU runtime validation | **Not repeated** |
| GPU/cloud execution | **Not run** |

The tests exercise the real SDK App context and TaskContext with mocked transport/hydration helpers: old warning/stall, corrected ownership through enter/heartbeat/body/exit, public declarations without hydration, off-loop/stale-client rejection, authorization gates before one controller call, unchanged timeout/quality settings, and independent deadline/finally cleanup. The affected tests preserve workspace/replay rejection and dispatch-before-GPU checks. Test approvals/resources/outputs are synthetic and temporary.

Linux tests ran with network disabled, no GPU devices or credentials, and read-only project/retained-environment mounts. No installation or source compilation occurred. An initial test-harness adaptation passed a bound method to the SDK wrapper, which SDK 1.7.0 does not accept; it was corrected to an async function, and only those three tests were rerun. The already-passing new Linux tests were not repeated.

Commands:

```powershell
wsl.exe -d Ubuntu -- /usr/bin/python3 -B /mnt/c/Users/ctrld/OneDrive/Documents/AI-Video-System/migration/longcat_stage2_diagnostic/tools/local_startup_tests.py --revision /mnt/c/Users/ctrld/OneDrive/Documents/AI-Video-System/migration/longcat_stage2_diagnostic
# Rerun only the affected three after their harness correction:
wsl.exe -d Ubuntu -- /usr/bin/python3 -B /mnt/c/Users/ctrld/OneDrive/Documents/AI-Video-System/migration/longcat_stage2_diagnostic/tools/local_startup_tests.py --revision /mnt/c/Users/ctrld/OneDrive/Documents/AI-Video-System/migration/longcat_stage2_diagnostic --affected-only
```

[New tests](../migration/longcat_stage2_diagnostic/tests/test_startup_loop.py), [Linux loop-test log](../migration/longcat_stage2_diagnostic/evidence/stage2-startup-fix-20261215/new-startup-loop.log), [affected-test log](../migration/longcat_stage2_diagnostic/evidence/stage2-startup-fix-20261215/affected-startup-controls.log), [summary](../migration/longcat_stage2_diagnostic/evidence/stage2-startup-fix-20261215/targeted-results.json), [isolation record](../migration/longcat_stage2_diagnostic/evidence/stage2-startup-fix-20261215/targeted-linux-affected.json).

## Exactly one closed-hour billing query

One workspace-wide **WorkspaceBillingReport** query requested **16:00–17:00 UTC**, hourly resolution, after 17:00. It completed at **17:05:57.138504 UTC** on 15 December 2026, with no automatic retry. No other account/resource query or cloud mutation was requested in this correction.

Provider result: **no workspace usage rows and no row attributed to `ap-rDulUlMxSs6lc27CLWsPo8`**. Reported owned-row sum: **$0**. Thus the closed-hour report shows **no provider-reported usage for the failed attempt at observation time**. This is not an explicitly settled $0 invoice, proof against later adjustments, or a renewed budget. **Invoice settlement remains UNVERIFIED.** No second query or invoice lookup was made.

[Exact query/result](../migration/longcat_stage2_diagnostic/evidence/stage2-startup-fix-20261215/closed-hour-billing.json). The historical open-hour report and failed result's billing field were not overwritten. Resource-state evidence remains the captured 16:59:39 UTC observation: App STOPPED, empty TaskList, zero active environment resources reported. No new resource-state check was performed.

## Fresh fingerprints and preservation

| Identity | Fingerprint |
| --- | --- |
| Runtime, unchanged | `acdd3d562bdec267a2041774b5ea5dc414607539b5689651341d29843ddef6bf` |
| Recovery contract, unchanged | `4cb9093869c0f093ae1ee0a4c8bd72fb2159dab833b10b1a789d5d2f9f928647` |
| Corrected adapter | `54c4d5374fcc0e79293eb1089fe0fe7c1cf951a8068c4454cbb7241d95d55180` |
| **Corrected execution plan** | **`0766c8921717737bf1e65c44af3c9211b031a72b4ff18a2af83d08480686d0e0`** |
| Input hash manifest, unchanged | `1008638db40d57fc17c188afeb79f5ed7458ce8f96400902397e5fdbbbef6031` |
| Updated review bundle | `d0914eb456067a1389ba5760ceaea9028bfd7102421eab2b09acf7e6ac9ed105` |

All changed original source/test/plan/template/manifests/README bytes are archived under [before/](../migration/longcat_stage2_diagnostic/evidence/stage2-startup-fix-20261215/before/), checked against the **547-file** pre-change snapshot. Permitted changes are two implementation files, one affected test harness, README and four review/plan manifests. Historical outputs, approval files, consumed claims, accepted recovery receipt, earlier evidence/reports, Step 2/2.1 production implementation/database and all runtime/model locks remain unchanged. [Preservation result](../migration/longcat_stage2_diagnostic/evidence/stage2-startup-fix-20261215/preservation-after.json).

## Fresh execution approval boundary

The accepted recovery receipt still matches the same recovery contract and image; do not recreate it. The failed Stage 2 approval `longcat-stage2-2b9627cf-f95b-432b-b474-80190060aa81` and its claim remain consumed. **Do not reuse or overwrite `plans/stage2.approval.local.json`.** No new live approval or execution claim was created.

A future attempt needs a new `longcat-stage2-<UUIDv4>`, corrected fingerprint, one-attempt **$0.75 gross** authorization, actual operator evidence, bounded UTC expiry, existing recovery-receipt fingerprint, current account/pricing confirmations and all existing risk acknowledgements. The refreshed template is unapproved. The same unsigned-wheel, numerical-tolerance, nonabsolute billing-protection and cloud-runtime limitations remain; no production readiness is claimed.

After that separate explicit approval only, from `migration/longcat_stage2_diagnostic`:

```powershell
$stage2Python = 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe'
& $stage2Python -B -m stage2 run --execute --approval plans/stage2.loopfix.approval.local.json --recovery outputs/recovery/b82fa72c64776295777b62e10d51a8d284c103f2cfa024b57bc005192e756956/acceptance.local.json
```

**This command was not run. Local correction PASS; live corrected startup UNVERIFIED; execution BLOCKED pending fresh approval.** Stop here; no rebuild, additional GPU attempt or subsequent stage.
