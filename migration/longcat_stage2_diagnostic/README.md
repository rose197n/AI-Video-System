# Stage 2 startup correction - fresh execution approval required

The corrected plan is **not approved for execution**. The accepted recovery,
failed Stage 2 result and consumed authorization remain historical records. This
correction made one authorized read-only billing query; no rebuild or additional
GPU attempt occurred.

## Current correction and approval boundary

The controller now enters Modal SDK 1.7.0's managed loop before creating its raw
client. Guards reject off-loop execution and cached foreign-loop clients. No
runtime, timeout, resource, image or quality setting changed. See the
[root-cause report](../../docs/longcat-stage2-startup-fix-20261215.md).

Corrected plan fingerprint:
`0766c8921717737bf1e65c44af3c9211b031a72b4ff18a2af83d08480686d0e0`.
The same $0.75 gross ceiling remains a proposal, not a renewed authorization.
Do not recreate the accepted recovery receipt or overwrite the consumed
`plans/stage2.approval.local.json`.

After a fresh one-attempt execution approval only, complete a new
`plans/stage2.loopfix.approval.local.json` using the unapproved template, corrected
fingerprint, new UUID, real operator evidence, bounded UTC expiry, existing
recovery receipt fingerprint, account/pricing confirmations and acknowledgements.
This new approval file has not been created. Future command, **not run**:

```powershell
$stage2Python = 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe'
& $stage2Python -B -m stage2 run --execute --approval plans/stage2.loopfix.approval.local.json --recovery outputs/recovery/b82fa72c64776295777b62e10d51a8d284c103f2cfa024b57bc005192e756956/acceptance.local.json
```

Ten new loop-regression tests and three affected startup-control tests passed
locally in isolated Python 3.11.18 / SDK 1.7.0. Full prior suites below were not
rerun. Live corrected GPU startup remains unverified. The closed-hour billing
query reports no usage row for the failed attempt; invoice settlement remains
UNVERIFIED. Original changed source/plan/manifests are archived under
`evidence/stage2-startup-fix-20261215/before/`.

## Original preparation notes (historical)

The following describes the original formats and preparation. Do not repeat
accepted recovery, rerun consumed approvals or interpret these notes as new
permission. Use the corrected command and fingerprint above.

The recovered provider evidence supports a **new operator recovery decision** for
image `im-w3a4hmYSGme9PCBYHDgFzK`. The historical Stage 1 FAIL, consumed authorization
and absence of its `image-ready.json` remain intact. A new recovery acceptance is
not a retroactive success receipt and does not approve production/model quality.

The complete decision, limitations, cost assumptions and results are in
[the report](../../docs/longcat-stage1-recovery-stage2-preparation.md).

## Safe local commands

From this directory, use the installed Windows interpreter and SDK 1.7.0:

```powershell
$stage2Python = 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe'
& $stage2Python -B -m stage2 review
& $stage2Python -B -m stage2 validate
```

These read captured evidence and check seals; they do not import a service client
or call Modal. `prepare.py` is an authoring/sealing tool, not a routine execution
prerequisite: changing its inputs requires fresh fingerprints and review.

## Two distinct future operator approvals

1. **Recovery only, $0**: explicitly accept the captured terminal-task proof and
   the closed-hour provider-attributed $0.00909327 usage, with invoice settlement
   still UNVERIFIED. Preserve historical FAIL/consumed authorization and accept
   the unsigned-wheel provenance limitation. Complete
   `plans/recovery.approval.template.json` into an ignored `.local.json` only after
   that genuine approval. Use a new `longcat-recovery-<UUIDv4>`, exact contract
   fingerprint, actual operator evidence, `approved=true`, one acceptance, a UTC
   expiry no more than 24 hours away, and the explicit acknowledgement fields.
   No cloud authorization follows from this decision.
2. **Stage 2 only, proposed $0.75 gross / one H200 attempt**: a different fresh
   `longcat-stage2-<UUIDv4>` approval binds the sealed Stage 2 plan **and** the
   resulting recovery-acceptance fingerprint. Confirm actual current available
   credits (at least $0.75), paid spending limit $0.00, and evidence for those
   confirmations; the account was not queried during this preparation. Confirm
   the current H200/CPU/RAM per-second rates against the retained plan values
   and provide pricing evidence; changed prices require a reviewed new plan.
   Current prices were not fetched under this no-cloud-call instruction. Confirm
   `nitish-70583` / `main`, one attempt, genuine operator evidence, UTC expiry
   with more than 330 seconds remaining and at most 24 hours. One hour is a
   reasonable proposed validity. Acknowledge nonabsolute budget protection,
   existing Dict use, uncalibrated initial numerical tolerances, unsigned-wheel
   provenance, historical FAIL and provider usage versus final invoice status.
   Template: `plans/stage2.approval.template.json`. All fields remain unapproved.

The approval records express operator evidence; they are not cryptographic human
identity proofs. Do not copy synthetic test approvals, reuse previous IDs, delete
claims or run concurrent OneDrive replicas. Git ignore does not affect OneDrive.

## Commands after their separate approvals only â€” NOT RUN

```powershell
# Local recovery acceptance only, after its explicit approval:
& $stage2Python -B -m stage2 accept-recovery --approval plans/recovery.approval.local.json

# Then, after a separate Stage 2 execution approval only:
& $stage2Python -B -m stage2 run --execute --approval plans/stage2.approval.local.json --recovery outputs/recovery/<SHA256-of-recovery-authorization-ID>/acceptance.local.json
```

The first command writes a new, scoped receipt and exclusive local recovery
claim. It makes no cloud call. Its receipt fingerprint must be entered into the
separate Stage 2 approval. The second consumes that different authorization and
creates an ephemeral diagnostic App only after all local gates pass.

## Adapter scope and controls

- Existing image lookup only; no image build method, installer, model loading,
  weight download, generation, Volume or deployment path. The original BF16/
  FA2/eight-step/native-resolution model recipe remains unchanged in the plan.
- Two hash-verified source snapshots (`stage2/__init__.py`, `stage2/remote.py`)
  are mounted at `/opt/stage2/` using **copy=False** at startup. The SDK 1.7.0
  implementation preserves the base image ID. Module-based dispatch avoids
  shipping Python 3.14 bytecode to Python 3.11. No whole-workspace source upload.
- One H200; 2 physical CPUs with equal request/limit; 8 GiB RAM with equal
  request/limit; no warm pool; max one container; single-use; retries=0.
- Existing `longcat-stage1-cpu-replay-v1` only, never recreated automatically.
  A raw atomic dispatch claim precedes GPU submission, and a separate atomic
  body claim precedes heavy imports. Both writes set retry=None and a 10s RPC
  timeout. Ambiguous claim results fail closed. Dict expiry is not a permanent
  ledger; durable local claims and absolute expiry remain essential.
- Independent 330s deadline; server timeout 180s; startup timeout 120s; child
  diagnostic at most 150s (also bounded by expiry); finally cancellation/App stop/
  context exit with per-action bounds; no resubmission, fallback or quality change.
- Network blocking requested on the Function; HF offline flags; no Secrets or
  model/output Volumes. Internal Modal control-plane reachability under network
  blocking is **not cloud-validated**. Failure stops the attempt; no relaxation.
- Native diagnostic code already in the image is checked by hash and invoked
  unchanged. It performs six dense and one variable-length native FA2 BF16 cases
  against an FP32 mathematical oracle. That oracle is a diagnostic reference,
  never a generation attention fallback. Existing tolerances stay 0.02 absolute,
  0.02 relative, and relative RMS <=0.01; they are not H200-calibrated yet.
- Termination requires stopped App, empty active-task list, zero resources in
  `main`, and terminal records for all discovered owned task IDs. Missing task
  records, no discovered tasks, unknown status or failed stop remain UNCONFIRMED.
  A failed/OOM task may be terminal for cleanup while the diagnostic still fails.
- Results record actual device, kernel provenance path, numerical errors, elapsed
  time and Torch peak memory. No model-fit or visual-quality conclusion follows.
  Immediate billing is explicitly pending closed-hour reconciliation. Empty rows
  never mean zero cost. No automatic progression, even after numerical success.

SDK internals (protobuf RPCs, dict serialization and image dependency inspection)
are pinned/tested locally, not guaranteed stable. SDK transport/provider replacement
allocation can still incur overhead despite application retries=0 and atomic body
guards. Cleanup and budget logic do not provide an absolute invoice guarantee.

## Targeted tests only

The final Linux run passed **56 tests**, no skips, in **48.480s** (50.047s
wrapper wall time). Results are in `evidence/targeted-linux.json` and its test
log. The runner uses retained Python 3.11.18 / SDK 1.7.0 in a read-only project
mount with network disabled, no GPU devices and no credentials mounted. Old
118-test and 35-test suites and full CPU runtime imports were not repeated.

```powershell
wsl.exe -d Ubuntu -- /usr/bin/python3 -B /mnt/c/Users/ctrld/OneDrive/Documents/AI-Video-System/migration/longcat_stage2_diagnostic/tools/local_controls.py --revision /mnt/c/Users/ctrld/OneDrive/Documents/AI-Video-System/migration/longcat_stage2_diagnostic
```

See `evidence/targeted-linux.log`, `evidence/targeted-linux.json`, `pins.json`,
`manifests/fingerprints.json` and the preservation inventory. Cloud Function
startup, native GPU behavior, actual H200 runtime and cost remain untested.
