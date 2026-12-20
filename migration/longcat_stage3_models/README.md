# Stage 3 recovery executed: full read-back verified, VolumeCommit confirmed, models-ready published (single attempt, no retry); stopped before Stage 4

This isolated adapter downloads/verifies **only the original 40 model files**
(63,163,395,226 bytes). The single authorized recovery execution completed:
it revalidated the persisted prior verification receipt from the mounted Volume,
re-ran the full SHA-256 read-back verifier over all 40 cached files, performed
one bounded `VolumeCommit`, and published `models-ready.json` after a read-only
post-run termination check. It reuses image `im-w3a4hmYSGme9PCBYHDgFzK`, the
Stage 3 compatibility adapter mirroring the pinned Stage 1 read-back verifier,
adapted streaming/process helpers, and Stage 2's passed owner-loop/call/cleanup/
task-status/billing mechanism. Earlier Stage 1/2 files, runtime pins and
quality settings are unchanged. No rebuild, GPU, model loading, generation,
retry of any failed attempt or production promotion was performed. Stage 4
remains unauthorized.

The existing immutable manifest is
`../longcat_stage1_revision/preflight/step3c4/models.json`, SHA-256
`f3e4d9e402e82ab9dc88c3859d6af504b9aed433273de157da33a090d47aa072`.
Both pinned repositories/revisions, all file hashes/sizes/paths, original BF16,
FA2, eight-step recipe and native quality settings remain unchanged. See
`reuse-manifest.json` for adapted helper provenance (original source/function
hashes plus destination hashes), `pins.json` for read-only input hashes and
`manifests/fingerprints.json` for the resealed plan.

## Recovery execution completed (single authorized attempt; no retry)

The expired, unused approval was preserved and replaced with a renewed local
approval. Before execution, the plan was resealed to bind the recovery-path
change that re-invokes the already-proven full read-back verifier: plan
fingerprint `ecc9ac1a835edfefc096d6ec6a90d4c829e81dc1f53e1b7ab0723a2425fab0d1`
(SHA-256 `a3de6f46c0f20d5b170eb9e8ebd9a28be3c7cb31ff3652ad01c452c44b13cd01`,
adapter `3a0bb9312e411c16b6a4bb45341a24bb8d593c962a902d0ff4ffc7a1afd7b310`);
the previous plan was `afe93d945b6b8eda2bd560583af6ed3f2bda23d905ffd7048de685334308b83b`.
The renewed approval
`longcat-stage3-8e4b8362-3b20-464b-9ab4-fb6cf28f39fa` (SHA-256
`a70bf9a9a2f16be6c14e032890bc2071cf6f8ee0ff7049e143c69b983521b547`,
expires `2026-12-16T10:24:51.708795Z`) was consumed exactly once by claim key
`ec8756a579b1dfb0e4708e206ca9cdf840975499a76bfbd1ad524f992ab9e8e8`.

The execution started at `2026-12-16T06:25Z` and completed after
`240.345693s`: app `ap-AnsBQ1BvfMgFMZEH4EuVzr`, function
`fu-c8ySXTYuVX8PalAVKa5W68`, call `fc-01M9YRE3QCY3K7CBM90BCAT1HJ`, task
`ta-01M9YRE3Z716WTGNX7QW3ZEZ7R` (CPU, no GPU). Inside the container the pinned
prior receipt was revalidated from the mounted Volume, then
`stage3/verifier.py` re-read and SHA-256-verified all 40 cached files
(`63,163,395,226` bytes, manifest fingerprint
`a42744ba4ebf81ea04d803736f9b041694e31f168c9d4845e92880496ab7269c`); the
remote result records `downloaded=0`, `reused=40` and
`integrity_recheck.verified=true`. Exactly one bounded `VolumeCommit` used the
SDK 1.7.0 metadata-injecting `Retry(max_retries=0, ...)` path and returned
`commit_confirmed=true`.

The in-run cleanup sample saw `APP_STATE_STOPPING` and therefore recorded
`cleanup=UNCONFIRMED`, so `models-ready.json` was not published at that instant.
A separate read-only check at `2026-12-16T06:30:40.289036Z` then observed
`APP_STATE_STOPPED`, zero active tasks, zero containers, zero GPUs, a successful
CPU task and one succeeded input; the app stopped at
`2026-12-16T06:29:19.961233Z`. Local publication was then performed with the
validated remote result and the post-run termination record:
`outputs/ec8756a579b1dfb0e4708e206ca9cdf840975499a76bfbd1ad524f992ab9e8e8/models-ready.json`
SHA-256 `876ff585a5a3ac4f5703255dcd1727bde4433e03aa8dff4087eb9e6bd331363f`
(remote result SHA-256
`3efce6c97f5964350eec639b9d4761edf92a97a7f4ca267c18d22b388b931356`;
publication record SHA-256
`12dd788ff13163fea5f8028b09a79006690d05e8923ce6f38903361f8eb86cd6`;
termination evidence SHA-256
`8878b4e91fa49e11005d6946eb20b590d449b228b885c1dc09f0bcbf78f0c830`).
The marker is technical file verification only, not production approval.

Billing for the closed `2026-12-16T06:00:00Z–07:00:00Z` interval was reconciled
after 07:00 UTC with exactly one read-only `WorkspaceBillingReport` query for
app `ap-AnsBQ1BvfMgFMZEH4EuVzr` (`automatic_retries=0`, `query_count=1`, single
call with no manual retry loop; one-shot claim
`evidence/stage3-commit-recovery-billing.claimed` SHA-256
`1f503854bb827476ba826aa5d8e49a2c53409ae716dbd5396b0476309e3e9e07`). The
provider reported app-attributed cost `$0.00781357` (CPU `$0.00583858`, Memory
`$0.00197499`), status `PROVIDER_REPORTED_CLOSED_HOUR`; evidence is
`evidence/stage3-commit-recovery-billing.json` SHA-256
`8532d71e56cb30bbe06e9796acb56c355dd839770cf9d8f35766f39f79fd57e4`. No
further query or retry was performed. Updated conservative credit lower bound
is `$29.89837655` = `$29.90619012` − `$0.00781357`; final invoice settlement
remains `UNVERIFIED`. One targeted test covered the changed recovery path
(`targeted-full-recheck.json` SHA-256
`1fe980a66d38a4f33fdd0a0ef6f305ffd9d3061da25f84e4e51d2bff3c477d55`);
earlier suites were not repeated. Full summary:
`evidence/stage3-commit-recovery-20261216T0540Z/summary.json` SHA-256
`c16cbd2d95fdadfdb71b0997b22c30fc3821227746380907a3037657696a78b6`.
Stage 4 remains unauthorized and unstarted.

## Prior authorized attempt and reconciliation

The single prior Step 3 attempt under authorization
`longcat-stage3-dd87465a-1b99-4ef2-8a10-9e9ef73e090b` (claim key
`9c4ec91bc26916135c48be9af5009dcbf01218fe1db7f36a56ded575980b6927`) was
executed once and FAILED after 115.002729s before any model file was verified
or `VolumeCommit` was reached: 0/40 files, no remote result or `models-ready`
marker, empty Volume listing, and confirmed compute cleanup. The attempt is
consumed and must not be retried. Its historical authorization, claim, outputs
and failure assessment remain preserved; the consumed authorization content is
also copied under `evidence/stage3-remediation-20261215T1904Z/`.

The failed Stage 3 app `ap-zUkSEm9PF3hMnfigfQNOak` was reconciled after
19:00 UTC with exactly one read-only `WorkspaceBillingReport` query for
`2026-12-15T18:00:00Z`–`19:00:00Z` (`retry=None`, no manual retry loop,
`automatic_retries=0`, `query_count=1`; the SDK 1.7.0 server-streaming wrapper
has no retry parameter). The provider reported app-attributed cost
`$0.00325081` (CPU `$0.00242912`, Memory `$0.00082169`), status
`PROVIDER_REPORTED_CLOSED_HOUR`; evidence is
`evidence/stage3-closed-hour-billing.json` SHA-256
`ec2174a1dd009d15bf8cd1a401239fafa4088b07856b9788c4fe76a72e99792b`.
One-shot claim `evidence/stage3-billing-query.claimed` prevents rerun. Final
invoice settlement remains **UNVERIFIED**. The preserved Stage 2 closed-hour
billing evidence SHA-256
`abd9e90aa7b87fe2e33ef95227a57965d46ad789ea5921ffb6de39275ce966ea` is unchanged.

## Single corrected Stage 3 attempt executed and FAILED (consumed, no retry)

The single corrected CPU-only attempt under authorization
`longcat-stage3-6ff047ba-4eb7-4945-afe7-a90789360ab8` (claim key
`68cb7a8229fbd19884871c241452189f334122cee76f0709ab5f727fbe689cca`) was
executed once at `2026-12-15T19:13Z` and FAILED after `21.610624s`. App
`ap-LSysHYyDMTnEqFFljPfJKH`, function `fu-Zkn7GdVC6Y6Vkr1nCaYNcF`, call
`fc-01M9XHZDQWS1WQVGAMRKSB96TY`, task `ta-01M9XHZE2NR0QDMYF4KC7RRGNR`.

The bounded child exited 1 with `stage3.process.DiagnosticChildError:
DIAGNOSTIC_CHILD_FAILED` and sanitized stderr showing
`ValueError: SYMLINK_REJECTED` at `stage3/streaming.py` line 37 while checking
the first manifest entry `LongCat-Video-Avatar-1.6/base_model/config.json` and
its ancestors (including the mounted `/models` root). The check failed before
any temporary file, download, verification receipt or `VolumeCommit`; logs do
not record which ancestor matched. `0/40` model files were verified, and no
remote result, verification receipt or `models-ready.json` exists. App logs
also showed no task-context warnings. Compute cleanup is `CONFIRMED`, no GPU was
allocated, and the existing Volume persists. This attempt's `$0.00016723`
closed-hour cost was subsequently reconciled after 20:00 UTC (recorded below);
final invoice settlement remains `UNVERIFIED`. Evidence:
`evidence/stage3-corrected-attempt-20261215T1913Z/assessment.json` and
`app-logs.json`. The attempt is consumed and must not be retried.

## Mount-root symlink fix after the corrected attempt

The corrected attempt failed because `stream_models` checked
`[dest, *dest.parents]`, which included the caller-supplied mount root
`/models` as well as `/`. Modal's SDK code refers to the mounted Volume path
under `/__modal/volumes/<volume_id>`, consistent with the user-facing mount
path being a provider-created symlink. In the child, `/` is not a symlink and
no component below `/models` existed before the first `dest.parent.mkdir`, so
the matching ancestor was the trusted `/models` mount root, not a symlink
inside the model tree.

`stage3/streaming.py` now validates every manifest destination with
`relative_path` before any filesystem probe (rejecting absolute, `..`, `.`,
backslash, colon and non-canonical paths), then checks symlinks on `dest` and
every parent strictly below the caller-supplied root. The root itself is the
trusted mount point and may be the provider's mount symlink; symlinks at
`models/`, any nested directory or the destination file are still rejected
with `SYMLINK_REJECTED`. The statfs bypass, ENOSPC mapping, bounded
diagnostics, owner-loop RPC dispatch, Volume reuse-only verification and all
runtime/quality settings are unchanged. New `stage3/streaming.py` SHA-256
`8d72dc5a64a660145af357463e1dc52e3a45812a5f65259257fe114615d98d38`;
adapted provenance is updated in `reuse-manifest.json`.

Targeted mount-root tests in `evidence/targeted-mount-fix.json` / `.log`
passed 4 selected tests (`exit_code=0`, 1.324s): trusted mount-root symlink
allowed; symlink below the trusted root rejected; existing nested symlink
rejected; path traversal rejected. Earlier suites were preserved and not
repeated.

## Corrected failed-attempt closed-hour billing reconciliation

After 20:00 UTC, exactly one read-only `WorkspaceBillingReport` query was made
for corrected failed app `ap-LSysHYyDMTnEqFFljPfJKH` over
`2026-12-15T19:00:00Z`–`20:00:00Z` (`automatic_retries=0`, `query_count=1`,
single call with no manual retry loop; one-shot claim
`evidence/stage3-corrected-attempt-billing.claimed` SHA-256
`06e4626807b72493a1dd36058eb4d07aeb47628cfa2518cfde75a71fa9679a32`).
The provider reported app-attributed cost `$0.00016723` (CPU `$0.00012496`,
Memory `$0.00004227`), status `PROVIDER_REPORTED_CLOSED_HOUR`; evidence is
`evidence/stage3-corrected-attempt-billing.json` SHA-256
`44099138b80fecc5fe334bfffe289ddf6c1c15069ea00921813431572b38ec53`.
The claim prevents rerun; no further query or retry was performed. Final
invoice settlement remains `UNVERIFIED`. The prior Stage 2 and Stage 3 billing
evidence and claims are unchanged.

## Mount-fix Stage 3 attempt executed and FAILED (consumed, no retry)

The single CPU-only attempt under authorization
`longcat-stage3-6002712b-e588-404f-970a-af8d9f07c49d` (claim key
`ce06a849e0fc10a71cb4b82e53ceef00af1f9bcfb117acbe6c1a564d0824decf`) was
executed once at `2026-12-15T20:10Z` and FAILED after `584.090577s`. App
`ap-Rk7KBs66eKTJkoZwX5OuGr`, function `fu-hHt07grZ903swBN2WEk3V4`, call
`fc-01M9XN8HPTWP5AEH1DCTF6TZ1K`, task `ta-01M9XN8J6AKK5X7C7P4WYKMKER`.

Streaming completed all 40 manifest files with exact sizes totaling
63,163,395,226 bytes, but the post-download pinned Stage 1
`preflight.step3c4.models.verify` failed at `_target` with
`SYMLINK_IN_MODEL_STORE` on the trusted `/models` mount-root symlink. No
verification receipt, `VolumeCommit`, remote result or `models-ready.json` was
created. The local result recorded cleanup `UNCONFIRMED` because status was
sampled during `APP_STATE_STOPPING`; a subsequent read-only verification at
`2026-12-15T20:21:22Z` observed `APP_STATE_STOPPED`, empty `TaskList`, 0
containers and 0 GPUs. No GPU was allocated, and the existing Volume persists.
This attempt's `$0.02274109` closed-hour cost was subsequently reconciled after
21:00 UTC (below); final invoice settlement remains `UNVERIFIED`. Evidence:
`evidence/stage3-mount-fix-attempt-20261215T2010Z/assessment.json` SHA-256
`a7c1dcafae8c22eb5d10ed3e255a3681d72a7efe912cb46dbda115dd4d0aa47d` and
`read-only-verification.json` SHA-256
`18e85ee4d71c83e726a92141f98edc3b57ae49f5bf7479ea9d918a7de827f103`. The
attempt is consumed and must not be retried.

## Read-back verifier compatibility adapter (runtime image and Stage 1 unchanged)

The streaming mount-root fix covered `stage3/streaming.py`, but the pinned
read-back verifier in the runtime image still called Stage 1
`preflight.step3c4.models._target`, whose check walked `[p, *p.parents]`
through `root.parent` and therefore rejected the trusted `/models` mount-root
symlink. The verified runtime image and historical Stage 1 files remain
unchanged. New `stage3/verifier.py` (SHA-256
`9bc26dfd42b99f6f792586fbe36f9f0a63723d1379536d7dcff8c5449ee58050`) is a
Stage 3 compatibility adapter mirroring Stage 1 `verify`/`_target` while
allowing only the caller-supplied trusted root itself to be the Modal Volume
mount symlink. It still:

- validates every path with `relative_path` before filesystem probing,
  rejecting absolute, `..`, `.`, backslash, colon and non-canonical paths;
- rejects symlinks on the destination leaf and every parent strictly beneath
  the root (`models/` and all nested directories) with `SYMLINK_IN_MODEL_STORE`;
- preserves the resolved-root path-escape check (`MODEL_PATH_ESCAPE`), missing/
  modified-file checks (`MODEL_MISSING`, `MODEL_INTEGRITY_FAILED`), full size and
  SHA-256 read-back of every file, and the unchanged `longcat.models.v1` schema;
- never trusts a ready marker and never deserializes or loads model weights.

`stage3/worker.py` (SHA-256
`a6ead837030479376d5621a7f813ba7d6a089ffe00c5a885240800fe0e9dad55`) now calls
this Stage 3 verifier instead of Stage 1 `models.verify`; `stage3/streaming.py`
SHA-256 `8d72dc5a64a660145af357463e1dc52e3a45812a5f65259257fe114615d98d38`
is unchanged from the prior mount-root fix. Adapted provenance is recorded in
`reuse-manifest.json` (SHA-256
`a5950d28aa49929ac5e31be67aa5487068004cade429a10be9ae72c3c3271a19`).
Remaining verification paths were inspected: Stage 1 `manifest` performs path
validation only; streaming's symlink probe already excludes the trusted root;
Stage 1 `verify` is replaced by the Stage 3 adapter; the `/models/receipts/...`
write creates a fresh per-claim directory under the trusted root; parent
`execution.validate_result` and `core.owned` have no Volume mount-root symlink
probe; Stage 1 `populate`/`download` are not invoked by Stage 3.

Targeted read-back tests in `evidence/targeted-readback-fix.json` / `.log`
passed 5 selected tests (`exit_code=0`, 2.279s): cached-file reuse with zero
network fetches through a trusted mount-root symlink; full read-back allowing
that root; rejection of leaf and intermediate symlinks below the root and of
path traversal; corrupt read-back rejection; and updated plan/billing gates.
Earlier suites were preserved and not repeated.

## Latest failed-attempt closed-hour billing reconciliation

After 21:00 UTC, exactly one read-only `WorkspaceBillingReport` query was made
for mount-fix failed app `ap-Rk7KBs66eKTJkoZwX5OuGr` over
`2026-12-15T20:00:00Z`–`21:00:00Z` (`automatic_retries=0`, `query_count=1`,
single call with no manual retry loop; one-shot claim
`evidence/stage3-mount-fix-attempt-billing.claimed` SHA-256
`73b8642fae99ee8643a9db8c71d30e44eaba4cc86bb65a0a989338da350e0145`).
The provider reported app-attributed cost `$0.02274109` (CPU `$0.01492246`,
Memory `$0.00504777`, Network Egress `$0.00277086`), status
`PROVIDER_REPORTED_CLOSED_HOUR`; evidence is
`evidence/stage3-mount-fix-attempt-billing.json` SHA-256
`88941dd74f1edb183a2c8b99f96bb975173abde4a8870122e94009d3f460e492`.
The claim prevents rerun; no further query or retry was performed. Updated
conservative credit lower bound is `$29.91333946` = `$29.93608055` −
`$0.02274109`. Final invoice settlement remains `UNVERIFIED`; prior Stage 2
and Stage 3 billing evidence and claims are unchanged.

## Existing Volume persistence (read-only check) and cache reuse

A read-only `VolumeGetById` + recursive `VolumeListFiles2` check at
`2026-12-15T21:41:41Z` confirmed that all **40/40** manifest files persist in
existing Volume `longcat-stage3-original-models-v1` /
`vo-RdH0KJIvOy2hGSOmNMb7hp` with exact manifest paths and sizes totaling
**63,163,395,226 bytes**; no files are missing, unexpected or size-mismatched.
Evidence: `evidence/stage3-readback-fix-20261215T2140Z/volume-persistence.json`
SHA-256 `882c61af890c30829ccd6e89626ba497b93a9666e776e51a0681db0984f884ad`
(script `verify_volume_persistence.py` SHA-256
`9888435b8765ee6dbb7f71da381e43ebff36a9a0d08ec14bf7e8dd28ed54f464`).
The read-only listing proves path/size persistence only; content checksums are
not verified by listing. A later read-only follow-up after the read-back
attempt again confirmed all 40 model files persisted with exact paths/sizes and
also confirmed the persisted prior verification receipt described above. The
fresh recovery approval at that time used a sealed receipt-bound path without
repeating content rehash. Before the single execution, the operator directed
reuse of the full read-back verifier instead; the executed recovery validated
the receipt, re-ran the full verifier over all 40 files, then performed one
bounded `VolumeCommit` (see the current section). Any future non-recovery CPU
attempt would still run `stream_models` and full read-back verification,
failing closed on corrupt cached files without overwrite. No cloud compute or
model download was performed in that earlier remediation turn.

## Read-back Stage 3 attempt executed and FAILED at VolumeCommit (consumed, no retry)

The single CPU-only attempt under authorization
`longcat-stage3-46a99045-4cd2-4074-ac2e-3b4edd724a32` (claim key
`3521427bdf0e668ed5ed9b9a755f366d729b43c9c0e38243750ee02cde070602`) executed
once at `2026-12-15T21:49:30Z` and FAILED after `219.380925s`. App
`ap-oB4Xn9nuJlsaciEtvPnqRD`, function `fu-Q2PiklBw3JtdF4juPKG9dl`, call
`fc-01M9XTXBG8RQSRW9PFNK2JS3MT`, task `ta-01M9XTXBSCXD0D5Q6C7CG2MEZR`.

The attempt completed cached-file streaming and full read-back verification of
all 40 files and persisted the verification receipt on the existing Volume, then
failed at `stage3.remote.prepare` calling `VolumeCommit` through a raw
`client._stub` call with `retry=None`:
`modal.exception.InvalidError: failed to retrieve x-idempotency-key from
metadata`. No remote result or `models-ready.json` exists, commit is unconfirmed
and local result recorded `FAILED`/`NOT_VERIFIED`/`UNCONFIRMED`. A read-only
follow-up observed `APP_STATE_STOPPED`, empty `TaskList`, CPU-only task with no
GPU, and all 40/40 model files present with exact manifest paths/sizes with no
missing, unexpected or size-mismatched files. Evidence:
`evidence/stage3-readback-attempt-20261215T2149Z/assessment.json` SHA-256
`36aaacacaa0570e2bbb33c5c94cb86ae9f8251e69c54ce5957e1a3b835771d1d`. The attempt
is consumed and **must not be retried**.

## Read-only verification receipt inspection and recovery validation

A read-only `VolumeGetFile2` signed-URL retrieval of
`receipts/3521427bdf0e668ed5ed9b9a755f366d729b43c9c0e38243750ee02cde070602/verification.json`
from existing Volume `vo-RdH0KJIvOy2hGSOmNMb7hp` succeeded (HTTP 200, exact
7,358 bytes, SHA-256
`108650186a38d8093ddc94f5716ddbee13b2a7a81f76cff12356d36da5ea8be2`); a copy is
preserved at
`evidence/stage3-commit-fix-20261215T2205Z/verification-receipt.readonly.json`.
No Volume mutation was made.

The receipt validates completely against the pinned manifest: top-level keys
only `plan_fingerprint` and `files`; `plan_fingerprint`
`577195c00695f1c112c13ab221cd73e524056b71443fdf1d9fb7014159b5324c` (the prior
plan fingerprint); `files.schema=longcat.models.v1`, `verified=true`,
`downloaded=0`, `reused=40`, `files=40`, `bytes=63163395226`,
`manifest_fingerprint`
`a42744ba4ebf81ea04d803736f9b041694e31f168c9d4845e92880496ab7269c` equal to the
canonical fingerprint of the pinned manifest, and all 40 `entries` exactly equal
the manifest `destination`/`sha256`/`bytes` entries.

The persisted successful verification can therefore be safely recovered without
repeating download or read-back SHA-256 work. `stage3/remote.py` pins the
recovery metadata in the sealed plan and, on the recovery path, validates the
receipt path safety, exact receipt bytes/SHA-256, plan fingerprint, manifest
fingerprint and exact 40-entry verification payload, then revalidates every
cached model path for path-escape/symlink safety and exact manifest size before
performing only one bounded `VolumeCommit`. It invokes no child process, no
model download and no content rehash. On any mismatch or unsafe path it fails
closed. The downstream result-validation and local `models-ready.json`
publication gates remain unchanged.

This section records the pre-execution recovery design. Before the single
authorized execution, the operator directed reuse of the previously successful
full read-back verifier; `stage3/remote.py` was changed to re-run it in a
bounded child after receipt validation, the plan was resealed, and the renewed
approval was executed once (see the current recovery-execution section above).

## VolumeCommit idempotency-metadata defect fix (SDK 1.7.0 bounded single attempt)

Pinned Modal SDK `1.7.0` `Volume.commit` calls `client._stub.VolumeCommit(req,
retry=Retry(max_retries=90))`, which routes through `_retry_transient_errors`
and supplies the required `x-idempotency-key` plus `x-retry-attempt`,
`x-throttle-retry-attempt` and `x-modal-timestamp` metadata. Raw `retry=None`
bypasses that metadata injection, causing the prior failure.

`stage3/remote.py` now calls
`client._stub.VolumeCommit(req, retry=Retry(max_retries=0, attempt_timeout=30,
total_timeout=0.05, attempt_timeout_floor=30))` on the SDK owner loop. The
non-`None` retry uses the supported metadata path with zero client retries and a
bounded 30s attempt timeout; `total_timeout=0.05s` is below the SDK's minimum
0.1s server-throttle delay so a server retry instruction is final and cannot
trigger an automatic retry. Other raw RPCs remain `retry=None, timeout=30` on
the owner loop. The request mechanism was verified in the targeted synthetic
test below; no cloud `VolumeCommit` was executed during this remediation.

## Read-back failed-attempt closed-hour billing reconciliation

After 22:00 UTC, exactly one read-only `WorkspaceBillingReport` query was made
for read-back failed app `ap-oB4Xn9nuJlsaciEtvPnqRD` over
`2026-12-15T21:00:00Z`–`22:00:00Z` (`observed_at_utc`
`2026-12-15T22:05:11.980211+00:00`, `automatic_retries=0`, `query_count=1`,
single call with no manual retry loop; one-shot claim
`evidence/stage3-readback-attempt-billing.claimed` SHA-256
`7cf79bad755cc13f2ba360ecf02e9b6b3f94a685e44f3f5ff42c17f7307a6ea8`). The
provider reported app-attributed cost `$0.00714934` (CPU `$0.00534224`, Memory
`$0.00180710`), status `PROVIDER_REPORTED_CLOSED_HOUR`; evidence is
`evidence/stage3-readback-attempt-billing.json` SHA-256
`9ceda98aef1e1312a5ba2cfb9d5297c928161e0286b79d39fe749556a906a8d4`. The claim
prevents rerun; no further query or retry was performed. Updated conservative
credit lower bound is `$29.90619012` = `$29.91333946` − `$0.00714934`. Final
invoice settlement remains `UNVERIFIED`; prior Stage 2 and Stage 3 billing
evidence and claims are unchanged.

## Final commit-recovery closed-hour billing reconciliation

After 07:00 UTC, exactly one read-only `WorkspaceBillingReport` query was made
for the final recovery app `ap-AnsBQ1BvfMgFMZEH4EuVzr` over
`2026-12-16T06:00:00Z`–`07:00:00Z` (`observed_at_utc`
`2026-12-16T07:18:44.565379+00:00`, `automatic_retries=0`, `query_count=1`,
single call with no manual retry loop; one-shot claim
`evidence/stage3-commit-recovery-billing.claimed` SHA-256
`1f503854bb827476ba826aa5d8e49a2c53409ae716dbd5396b0476309e3e9e07`). The
provider reported app-attributed cost `$0.00781357` (CPU `$0.00583858`, Memory
`$0.00197499`), status `PROVIDER_REPORTED_CLOSED_HOUR`; evidence is
`evidence/stage3-commit-recovery-billing.json` SHA-256
`8532d71e56cb30bbe06e9796acb56c355dd839770cf9d8f35766f39f79fd57e4`. The claim
prevents rerun; no further query or retry was performed. Updated conservative
credit lower bound is `$29.89837655` = `$29.90619012` − `$0.00781357`. Final
invoice settlement remains `UNVERIFIED`; prior Stage 2 and Stage 3 billing
evidence and claims are unchanged.

## Confirmed fixes made before the corrected attempt

- **SDK owner-loop dispatch:** `stage3/remote.py` schedules all raw RPCs
  (`DictGetOrCreate`, `DictUpdate`, `VolumeGetById`) onto the cached SDK
  client's cancellation/owner event loop via `_rpc_on_owner_loop`, retaining
  `retry=None, timeout=30`. This eliminates the cross-loop `made outside of task
  context` warnings and preserves the SDK cancellation context while keeping
  pinned Modal SDK `1.7.0` retry behavior unchanged. `VolumeCommit` is likewise
  dispatched on the owner loop but now uses the bounded metadata-injecting
  `Retry(max_retries=0, ...)` path described above. Stage 2's relation to the
  failure remains unproven.
- **Bounded child diagnostics:** `stage3/process.py::bounded` now raises
  `DiagnosticChildError` (subclass of `ValueError`) with fixed code, exit code
  and bounded 2048-character sanitized stdout/stderr summaries (URLs, bearer
  and token/secret-like values redacted); timeout uses fixed code
  `DIAGNOSTIC_CHILD_TIMEOUT`. Raw output still never crosses the worker
  boundary. The exact prior child exception was discarded and remains unknown;
  no rerun of the failed attempt was performed.
- **Modal Volume statfs placeholder:** Modal Volumes report placeholder
  `statfs`/`statvfs` values, so `/models` free-space checks via
  `shutil.disk_usage` are unreliable. `stage3/streaming.py::stream_models`
  now accepts `check_free_space=True` (default retained for real local
  filesystems) and the mounted Volume child passes `check_free_space=False`.
  Volume capacity relies on provider enforcement and explicit ENOSPC mapping
  to `INSUFFICIENT_MODEL_DISK` on write/flush/fsync. Missing bytes + 5 GiB
  margin remains the local-filesystem check; actual Volume capacity/throughput
  remain untested.
- **Existing Volume reuse only:** The plan pins Volume v2
  `longcat-stage3-original-models-v1` / `vo-RdH0KJIvOy2hGSOmNMb7hp` with
  `reuse_existing=true`, `create_if_missing=false` and `delete_allowed=false`.
  Host startup and remote prepare verify it with read-only `VolumeGetById`
  (ID, name and v2 version; no `VolumeGetOrCreate`, no `from_name` creation and
  no deletion). The host hydrated handle is built from the read metadata with
  `skip_reload=True`, avoiding an extra default-retry read RPC. Storage review
  remains due `2026-12-18T18:10:07.706915Z`; no automatic cloud deletion exists.

## Safe local validation

`prepare.py` only reseals this proposal locally from verified inputs, preserved
Stage 2 results/termination/closed-hour billing, and all prior Stage 3
closed-hour billing evidence (first, corrected, mount-fix and read-back
attempts). Changed code, inputs or predecessor billing require refreshed
review/fingerprints, not automatic approval. Historical Stage 1/2 records and
the prior Stage 3 outputs are read-only inputs. The current resealed plan
fingerprint is
`ecc9ac1a835edfefc096d6ec6a90d4c829e81dc1f53e1b7ab0723a2425fab0d1` (adapter
`3a0bb9312e411c16b6a4bb45341a24bb8d593c962a902d0ff4ffc7a1afd7b310`) and pins
`verification_recovery` to the prior receipt SHA-256/bytes, prior plan
fingerprint and manifest fingerprint. The executed recovery re-ran the full
read-back verifier before its single bounded `VolumeCommit`. The previous plan
fingerprints were
`afe93d945b6b8eda2bd560583af6ed3f2bda23d905ffd7048de685334308b83b` and
`577195c00695f1c112c13ab221cd73e524056b71443fdf1d9fb7014159b5324c`.

```powershell
$stage3Python = 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe'
& $stage3Python -B -m stage3 validate
```

This is offline and reports `stage2_billing`, `stage3_failed_billing` (first
failed app, `18:00–19:00Z`), `stage3_corrected_failed_billing` (corrected failed
app, `19:00–20:00Z`), `stage3_mount_fix_failed_billing` (mount-fix failed app,
`20:00–21:00Z`) and `stage3_readback_failed_billing` (read-back failed app,
`21:00–22:00Z`) as `PROVIDER_REPORTED_CLOSED_HOUR`. Final invoice settlement is
never inferred.

## Proposed attempt and storage

- One ephemeral Function: **GPU=None, 2 physical cores / 4 GiB RAM** with equal
  requests/limits; max one container, min/buffer zero, single-use, retries=0.
- Existing image plus six allowlisted startup source mounts (including
  `verifier.py`), `copy=False`. No package installs or build methods. Source
  snapshots are hash-verified.
- One existing named **Volume v2** `longcat-stage3-original-models-v1` in
  `main`, verified by ID and reused without creation or deletion. No output
  Volume or new replay Dict.
- `/models/models/<original destination>` holds one binary per unique manifest
  entry. Downloads stream directly into a temporary file on the same Volume,
  verify size/SHA-256 and rename into place. No hardlinks, local 63 GB copy or
  duplicate object tree. Valid cached files are rehashed and reused; corrupt
  files fail without overwriting. No automatic retries, resume or substitutions.
  The volume path skips the unreliable statfs free-space check and maps ENOSPC.
- The Stage 3 compatible read-back verifier (mirroring pinned Stage 1
  `models.verify` with the trusted mount-root symlink allowance) reads all 40
  completed files again before success; already-persisted files are rehashed
  and reused with zero network downloads when all hashes match, and corrupt
  files fail closed. Model weights are never deserialized or loaded. The sealed
  plan pins the prior persisted receipt; the recovery path validates its exact
  bytes/SHA-256, plan and manifest bindings, all 40 entries, and every cached
  path for symlink/escape safety and exact size, then re-runs the same full
  SHA-256 read-back verifier in a bounded child before one commit. It performs
  no download or rebuild.
- Server 2700s, startup 120s, independent deadline 2670s, child at most 2520s,
  absolute approval expiry, process-group TERM/KILL cleanup and App termination.
- Existing named replay Dict; durable local Stage 3 claim and separate atomic
  remote dispatch/body claims. Ambiguous writes fail closed without retry.
- One bounded `VolumeCommit` on the SDK owner loop through the SDK 1.7.0
  metadata-injecting request path:
  `client._stub.VolumeCommit(req, retry=Retry(max_retries=0, attempt_timeout=30,
  total_timeout=0.05, attempt_timeout_floor=30))`. This sends
  `x-idempotency-key` metadata with zero client retries and no automatic server
  throttle retry; it does not call the SDK's high retry-count commit helper.
  Per-attempt Volume evidence is not a ready or production approval. A local
  `models-ready.json` is published only after full result validation, confirmed
  commit and resource termination. It is technical file verification, not
  model-fit, video-quality or production approval. Future loading must still
  verify the mounted files; never trust a marker alone.
- A failed/crashed attempt can leave valid or partial billable storage because
  Volumes can background-commit. Cleanup stops compute, **not storage billing**.
  No model Volume or historical file is automatically deleted.

Proposed gross ceiling **$1.50**: $0.25 CPU allowance + $1.25 storage reserve.
Captured provider rates imply about $0.100225 for 2850s at these CPU/RAM requests,
and $5.2943/month for the full 58.8255 GiB at $0.09/GiB/month. Three days are
about $0.5294; seven chargeable days about $1.2353, without free allowances.
The extra four days are a conservative retained deletion-tail scenario, not a
verified current upper bound. Startup, actual transfer/hash speed, Volume and
network metering are unmeasured. A bounded attempt is not guaranteed completion
or an absolute invoice cap. Retaining the cache longer consumes more credits.

## Historical fresh approval consumed by the corrected attempt

The prior sealed plan fingerprint was
`836925b2ea8113f08424f7cf799d89be55eb6b6c2b4c6ed971a970a778f3c7c2`.
The authorization `longcat-stage3-6ff047ba-4eb7-4945-afe7-a90789360ab8`
(expires `2026-12-15T20:04:28.763294Z`, storage review due
`2026-12-18T18:10:07.706915Z`) was consumed by the single corrected attempt.
Its preserved output copy and evidence copy are under
`outputs/68cb7a8229fbd19884871c241452189f334122cee76f0709ab5f727fbe689cca/` and
`evidence/stage3-corrected-attempt-20261215T1913Z/authorization.consumed.local.json`;
the exact previous canonical local file is preserved at
`evidence/stage3-mount-fix-20261215T2001Z/authorization.previous-canonical-consumed.local.json`.
The mount-fix attempt authorization
`longcat-stage3-6002712b-e588-404f-970a-af8d9f07c49d` (SHA-256
`4010f218881dc5c37cd14a03d44ce54636450291da97c47a95a31df591cb4fa2`) is also
consumed; its exact previous canonical copy is preserved at
`evidence/stage3-readback-fix-20261215T2140Z/authorization.previous-canonical-consumed.local.json`.
The read-back attempt authorization
`longcat-stage3-46a99045-4cd2-4074-ac2e-3b4edd724a32` (SHA-256
`d524cc27532244910be749a359ed79246430a191f10edc7b5b7e7820f9a60b94`) is
consumed; its exact previous canonical copy is preserved at
`evidence/stage3-commit-fix-20261215T2205Z/authorization.previous-canonical-consumed.local.json`.
All four historical Stage 3 attempts are consumed and **must not be retried**.

## Historical fresh local approval (expired unused, NOT_RUN; superseded)

This approval expired unused at `2026-12-16T00:11:29.991578Z`; it was preserved
as evidence and replaced by the renewed approval that was executed once (see
the current recovery-execution section above).

`plans/models.approval.template.json` remains **approved=false**. The
historical local-only recovery approval `plans/models.approval.local.json`
(SHA-256 `32e766740716942e309a85cc74f438c9d12c58e252d22595398053e6b0a4fab1`)
was created and validated locally with `stage3.core.validate`
(`PASS_LOCAL_ONLY`) against the then-current resealed plan:

- Authorization `longcat-stage3-d25f17cb-b55e-4d98-849a-b91601ada07b`, claim
  key `ea537101cc2c3c6edec00d02bf544c7112254bfba5f24a2c8800269dfee661e4`,
  exact new fingerprint, `approved=true`, `attempts=1`, `max_gross_usd=$1.50`,
  expires `2026-12-16T00:11:29.991578Z`, storage review due unchanged
  `2026-12-18T18:10:07.706915Z`; all five risk acknowledgements are true.
- Account evidence retains the operator dashboard screenshot (Credits $29.99,
  Spend limit $0) and the 18:08:30Z provider checks minus cycle metered cost
  $0.05050141, prior closed-hour failed cost $0.00325081, corrected closed-hour
  cost $0.00016723, mount-fix closed-hour cost $0.02274109 and read-back
  closed-hour cost $0.00714934: conservative credit lower bound
  **$29.90619012**, paid spend limit $0.00. Pinned SDK 1.7.0 exposes no
  balance/spend-limit RPC; no new dashboard screenshot, account RPC or pricing
  RPC was performed beyond the single authorized read-back-attempt billing
  report and read-only receipt retrieval. Retained pricing evidence confirms
  CPU $0.04730, memory $0.00800/GiB-hr, volume storage $0.09000/GiB-month and
  egress $0.04000/GiB match the resealed plan. Final invoice settlement remains
  UNVERIFIED.
- The approval is **NOT_RUN** and unconsumed: no claim file
  `state/ea537101cc2c3c6edec00d02bf544c7112254bfba5f24a2c8800269dfee661e4.claimed`
  and no `outputs/ea537101cc2c3c6edec00d02bf544c7112254bfba5f24a2c8800269dfee661e4/`
  directory exist. No Stage 3 execution, model loading or video generation is
  authorized; Stage 4 remains unauthorized. Models remain `NOT_VERIFIED` and
  production approval remains `UNREVIEWED`/blocked.

Remediation evidence summary:
`evidence/stage3-commit-fix-20261215T2205Z/summary.json` SHA-256
`a044285fb57ab4433b8d0d80e605579521b3e6d3a15c190de258900ab705115d`
(local validation `evidence/stage3-commit-fix-20261215T2205Z/local-validation.json`
SHA-256 `8480d8a5c1c4e10710f8444e3bf10a028734ef1ad19d79bb48ad1881d1b90a43`).
Prior remediation summaries:
`evidence/stage3-readback-fix-20261215T2140Z/summary.json` SHA-256
`30cf5cde11aff5a5a5670a8466f0e3792c3ef370b02af3805751e658b580e200` and
`evidence/stage3-mount-fix-20261215T2001Z/summary.json` SHA-256
`0a9cd483cec8f2156cc76c44ec545f935ce82c3b07488e59c7724a1f0a7ed290`.

## Necessary tests only

`tools/local_tests.py` runs selected synthetic tests in retained Python 3.11.18
/ SDK 1.7.0 with network disabled, no credentials/GPU devices, and read-only
project/runtime; `--select`/`--name` support targeted remediation evidence
files without overwriting prior evidence. Fixtures are tiny synthetic byte
streams, never approved production assets. After the VolumeCommit/recovery fix,
5 selected commit/recovery/billing/gate tests ran once in
`evidence/targeted-commit-recovery-fix.json` / `.log` (4 passed, 1 synthetic
success-path fixture error because the fake client also raised on its success
call). After correcting only that test fixture, the single failed test was run
in `evidence/targeted-commit-recovery-commit.json` / `.log` and passed (exit 0,
2.427s), including verification that the SDK wrapper sends `x-idempotency-key`
metadata with zero retries in exactly one RPC. Earlier targeted suites for the
read-back compatibility fix (`targeted-readback-fix.*`, 5 tests, exit 0),
mount-root fix (`targeted-mount-fix.*`, 4 tests, exit 0), 13 remediation tests
(`targeted-remediation.*`, exit 0, 5.508s) and earlier 31-test evidence
(`targeted-tests.*`, `targeted-startup.*`) were preserved and not repeated.
The failed first runner invocation remains preserved as
`targeted-remediation-attempt1.*`.

After adding the full read-back recheck to the recovery path, only the changed
test `test_recovery_prepare_rechecks_integrity_and_commits_once` was run once:
1 test, exit 0, 0.688s, PASS. It verifies one full-verifier child invocation and
one bounded `VolumeCommit`. Evidence:
`evidence/stage3-commit-recovery-20261216T0540Z/targeted-full-recheck.json`
SHA-256 `1fe980a66d38a4f33fdd0a0ef6f305ffd9d3061da25f84e4e51d2bff3c477d55`.
Earlier suites were not repeated.
