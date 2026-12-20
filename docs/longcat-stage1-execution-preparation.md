# Stage 1 — CPU cloud image execution preparation

**15 December 2026, Asia/Calcutta. Local preparation: PASS. Execution: NOT RUN / NOT AUTHORIZED.**

The execution-capable revision is [migration/longcat_stage1_revision](../migration/longcat_stage1_revision/README.md).
It enables **only CPU cloud image preparation after a separate fresh approval**.
The active implementation and the accepted migration candidate are unchanged.
There is no production promotion, GPU allocation, model download or generation.

## Exact Stage 1 plan

The complete, sealed [plans/image.json](../migration/longcat_stage1_revision/plans/image.json)
is the execution contract. It contains no approved authorization and no assets.

| Setting | Exact proposal |
| --- | --- |
| Schema / phase / revision | `longcat.stage1.cpu-image.v1` / `image` / `longcat-stage1-revision-v1` |
| Gross ceiling / attempts | **$1.00 / one explicitly approved attempt** |
| CPU installer | **2 physical CPU cores, 8 GiB requested RAM, GPU=None** |
| Installer server timeout | **1,650 seconds** |
| Nested preparation | At most **1,600 seconds**, further reduced to remaining absolute expiry minus cleanup margin |
| Independent active-attempt deadline | **1,770 seconds**, clamped to the approval expiry |
| `profile.timeout=1800` | Planning envelope only; **no app-wide server timeout is claimed** |
| Receipt-probe Function | GPU=None; 0.125 cores / 128 MiB; timeout/startup 60s; retries 0; max 1 / min 0 / buffer 0; single-use |
| Cleanup/status/billing bounds | 30s / 20s / 20s; ready-receipt publication additionally bounded to 10s |
| Target environment / builder | `main` / operator-confirmed **2026.10**; current server setting not queried |
| Replay control metadata | Create/use Dict **`longcat-stage1-cpu-replay-v1`** in `main`; no model/output Volumes |
| Outputs | Scoped attempt records, resource/status/billing evidence and an actual CPU `image-ready.json` only after confirmed checks |
| Explicitly excluded | GPU execution, model downloading, video generation, source compilation, production promotion and subsequent-stage dispatch |

The accepted runtime remains byte-identical: Python **3.11.18**, Modal **1.7.0**,
original **91** LongCat versions plus **25** pinned SDK-only packages, accepted
**42** Ubuntu packages, same CUDA base and official FA **2.7.4.post1** wheel:

```text
58853b28a5a926cae14402bfd8d4d93a45ebf8f9e79533f37ab09d0d77a99c05
```

All model weights/revisions, original BF16, eight steps, adapters/mix schedule,
native resolution, frame counts, conditioning and quality settings are unchanged.
The Stage 1 adapter cannot dispatch those generation functions.

## Reviewed diff and provenance

The accepted migration diff, fingerprints and wheel provenance were reviewed
and their input hashes recorded in [reviewed-migration-and-provenance.json](../migration/longcat_stage1_revision/evidence/reviewed-migration-and-provenance.json).
The new [adapter diff](../migration/longcat_stage1_revision/manifests/adapter-changes.diff)
and [file-hash manifest](../migration/longcat_stage1_revision/manifests/adapter-changes.json)
show **43 unchanged reference files, eight modified adapter files, two added
control modules and removal of the copied prior-suite test file from this new
revision only**. The accepted candidate's test file remains intact.

Changes are limited to Stage 1 configuration/CLI, the CPU adapter and installer
wrapper, replay guard, safe resource IDs, stricter local output paths, deadline
handling and scoped receipt publication. Model/GPU branches were removed from
the new adapter and remote entry module; the copied legacy CLI remains blocked.

The official wheel has a locally calculated, pinned SHA-256, **not an available
publisher-signed digest or public build attestation**. The accepted GitHub asset
digest was null and the public attestation query returned 404. No independent
source-to-binary authentication is newly claimed. The same limitation is
explicit in the plan and must be acknowledged in the future approval.
[Retained provenance](../migration/longcat_stage1_revision/provenance/official-wheel-provenance.json).

## Fresh fingerprints

| Identity | Value |
| --- | --- |
| Runtime, unchanged | `acdd3d562bdec267a2041774b5ea5dc414607539b5689651341d29843ddef6bf` |
| Validated source bundle, unchanged | `299840f7fc0679b6e8abb0bfabbb91c4424ca79a35053a307a199a5c764d5f49` |
| New Stage 1 adapter bundle | `72283ba2ef77d2bf90b79a4d11190f1a421d40a6b0dd8580fb816ef02f7f5084` |
| **New image-plan fingerprint** | **`b78c88e6ed65c933a2ff6ee8e7d4d0774d0259e7000787f96d2d70ab473a0848`** |
| Complete revision bundle | `8ed9683adfc36e918a79312eae61b32f58eb1b337120f263ba4f02cfc2672808` |

The accepted image plan was `c48e739cdd95df0ef71c2284c5cd1d018133f72397065fa72ac2de31549f985f`;
it is not an approval for this revision. Full identities and indexed source bytes
are in [manifests/revision.json](../migration/longcat_stage1_revision/manifests/revision.json).
Per-attempt builder arguments include the new adapter fingerprint so changes to
helper code cannot silently reuse the SDK's function-source-only cache key.
The new claim key and expiry also distinguish this attempt's installation layer;
base-image/Python/source layers may still be cached. No automatic rebuild retry.

## Authorization, replay and termination controls

1. The CLI validates exact Stage 1 scope, runtime/source/adapter hashes and the
   **fresh** approval before constructing an SDK adapter. Only owned revision
   state/output paths are writable; active/accepted trees and symlink ledgers
   are rejected. No resource or budget overrides are accepted.
2. A durable exclusive local claim precedes cloud calls. IDs must be new canonical
   `stage1-cpu-<UUIDv4>` values. Historical approval formats are rejected; matching
   prior claim filenames in project ledgers also block execution. A failed
   attempt consumes its ID. Approval JSON is operator evidence, not a
   cryptographic identity system.
3. After approval only, the adapter verifies the authenticated workspace against
   the approval, takes billing evidence and creates/hydrates only the named
   replay Dict. An atomic `put(skip_if_exists=True)` occurs **before installation**.
   Duplicate or ambiguous claim outcomes stop without retrying installation.
   The remote deadline is checked before/after that claim and before publication.
4. The installer child process has its own session/process group. Timeout/failure
   cleanup sends TERM and then KILL if needed. Its preparation bound is reduced
   by remaining attempt expiry. An independent local timer cancels the overall
   attempt; a late result is rejected even if timer delivery races with completion.
5. In `finally`, the adapter cancels the owned probe, stops only its own App,
   exits its context and cleans its temporary source context. Safe ID access
   handles partially hydrated objects without losing the failure receipt.
6. Termination confirmation requires stopped App state, no Servers and zero
   runners/inputs for registered **and CPU-builder Functions**. Builder handles
   are tracked through the locally verified, private SDK 1.7.0 dependency graph.
   Unknown handles or status errors remain UNCONFIRMED; no ready image receipt
   is published. An empty App alone is insufficient evidence.
7. Receipt publication verifies actual runtime/adapter/claim fields, Python/SDK/
   wheel identity, import flags and a real built image ID. It does not overwrite
   mismatched observed values with plan assertions. Results remain UNREVIEWED.

Modal Dict data expires after seven days without access; it is not a permanent
ledger. The short absolute expiry and durable local claims remain necessary.
Never delete claims or run concurrent OneDrive replicas. [Official Dict behavior](https://modal.com/docs/guide/dicts).

The SDK 1.7.0 `Image.run_function` API has **no public retries=0 parameter**.
Application submissions are not retried, and the atomic guard blocks duplicate
installation bodies; it cannot prohibit every provider replacement allocation
or bootstrap charge. Actual resource termination remains a future provider check.

## Local verification only

**35 targeted CPU tests passed in 41.419 seconds**, process exit 0. The accepted
118-test suite and completed native runtime validations were **not repeated**.
Tests used retained Python 3.11.18 / SDK 1.7.0, a read-only revision, network
namespace without connectivity, no GPU devices and synthetic local approvals.

Coverage includes unapproved/stale/wrong-scope/over-budget approvals; UUID/expiry/
workspace requirements; local replay; concurrent remote claims; ambiguous claim
failure; actual small CPU child success/timeout cleanup; independent deadline;
late-result race; failure/partial-start cleanup; unhydrated IDs; builder stats;
receipt mismatch; installed SDK image declarations without hydration; and fixed
CPU/no-Volume adapter configuration. No image was built or software installed.
[Test log](../migration/longcat_stage1_revision/evidence/stage1-control-tests.log),
[command/isolation receipt](../migration/longcat_stage1_revision/evidence/stage1-control-tests.json).

The exact plan validates on Windows and Linux; the unapproved template is
rejected. All **392 pre-existing workspace files**, including the accepted
candidate, original plans/authorizations and production database, are unchanged.
All **5,290** retained compilation files are unchanged; no owned runtime processes
remain. Database: 0 records, SHA-256
`d02af1c627d20961d0453940aaac722a8b31c4c977215e088e4864daaedd1e1f`.
[Revision/preservation checks](../migration/longcat_stage1_revision/evidence/revision-verification.json),
[local resource/artifact check](../migration/longcat_stage1_revision/evidence/local-stop-and-boundaries.json),
[final plan checks](../migration/longcat_stage1_revision/evidence/final-plan-checks.json).

Reproduce only the new controls with:

```powershell
$stage1Linux = '/mnt/c/Users/ctrld/OneDrive/Documents/AI-Video-System/migration/longcat_stage1_revision'
wsl.exe -d Ubuntu -- /usr/bin/python3 -B "$stage1Linux/tools/local_controls.py" --revision $stage1Linux
```

## $1 budget and remaining blockers

The **$1 gross ceiling is retained**, with no current spending authorization.
At published CPU/RAM Function rates, the installer request over a conservative
1,830-second planning interval is approximately **$0.080447**, before bootstrap,
probe, platform variation and other unmeasured charges. The remaining allowance
is reserve, not a measured quote. CPU/RAM are requests, not a verified hard cap
for every image-builder task. [Official rates](https://modal.com/pricing).

**This is not an absolute invoice guarantee or a completed-image guarantee.**
There is no app-wide server deadline. Bootstrap/image-builder behavior, provider
rescheduling, network loss and unknown resource IDs can prevent immediate
verification. The reported $0 paid spend limit is not treated as zero-billing
assurance. Current available credits/account permissions were not queried.

Remaining blockers before execution:

- **No fresh operator approval exists.** Every acknowledgement is false, the ID
  is unresolved, and workspace/builder/expiry/evidence are missing.
- The intended workspace, `main` environment and actual builder **2026.10** must
  be verified and explicitly confirmed. SDK **1.7.0** is enforced before service
  access; no automatic upgrade/substitution or account-setting change.
- Actual cloud build success, account permissions, resource-stop behavior and
  billing attribution cannot be established by CPU mocks. Failures stop the one
  attempt; no automatic correction/retry or later-stage launch is authorized.
- Publisher signature/attestation remains unavailable in the checked evidence;
  execution needs explicit acknowledgement of that accepted provenance limit.

After any authorized attempt, record real image/App/builder/probe IDs and verify
termination. Workspace billing snapshots are **not settled attempt costs**:
resource-level charges and final gross/net credit treatment must be reconciled
before any further approval. Unknown termination or cost blocks progression.

## Fresh authorization requirements and future command

The [template](../migration/longcat_stage1_revision/plans/image.authorization.template.json)
is deliberately **approved=false**. It was not turned into an authorization.
Only after a separate explicit operator decision, create
`plans/image.authorization.local.json` with:

- The exact Stage 1 schema/revision, phase `image` and fingerprint above.
- `approved=true`, `attempts=1`, **`max_gross_usd="1.00"`**, a genuinely new
  canonical `stage1-cpu-<UUIDv4>` ID and genuine written operator evidence.
- The verified target workspace, environment `main`, and
  `confirmed_image_builder="2026.10"`.
- A timezone-aware UTC expiry with **more than 1,770 seconds remaining** and no
  more than **24 hours** remaining when validated.
- Explicit true acknowledgements for the unsigned-wheel provenance limitation,
  nonabsolute budget protection and named replay-Dict creation/use.

The operator client may use the existing authenticated Windows interpreter/SDK;
the image runtime remains the pinned Python 3.11.18. No credentials belong in
the plan or approval JSON. No previous approval ID/file may be reused.

**Future execution command — not run and not authorized by this preparation:**

```powershell
Set-Location C:\Users\ctrld\OneDrive\Documents\AI-Video-System\migration\longcat_stage1_revision
$stage1Python = 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe'
& $stage1Python -B -m preflight.longcat_cost run --execute --plan plans/image.json --authorization plans/image.authorization.local.json
```

**PASS — execution-capable Stage 1 revision prepared and its local controls verified.**
**NO-GO for execution until fresh approval and confirmations above.** No cloud
execution, spending, permanent production promotion, GPU operation, model download
or video generation was performed. Stop at this review point.
