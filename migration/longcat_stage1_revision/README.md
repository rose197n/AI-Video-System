# Stage 1 execution-capable revision — NOT AUTHORIZED TO RUN

This isolated revision enables **only CPU cloud image preparation**, after a
new explicit approval. Active production and the accepted 118-test migration
candidate are unchanged. GPU execution, model downloads, video generation,
legacy build commands and permanent production promotion stay blocked.

The runtime is byte-identical to the accepted candidate: Python 3.11.18, Modal
1.7.0, original 91 LongCat versions plus 25 pinned SDK-only packages, the accepted
42 Ubuntu packages and official FA 2.7.4.post1 wheel SHA-256
`58853b28a5a926cae14402bfd8d4d93a45ebf8f9e79533f37ab09d0d77a99c05`.
No publisher-signed checksum/public attestation was available; the local artifact
pin is not independently authenticated source-to-binary provenance.

## Safe review (no cloud requests)

Run from this revision, using the existing installed SDK only where needed:

```powershell
python -B -m preflight.longcat_cost validate --plan plans/image.json
python -B -m preflight.longcat_cost authorization-check --plan plans/image.json --authorization plans/image.authorization.template.json
```

The second command must BLOCK: the template is unapproved. Test commands and
actual results are recorded in `evidence/` and the report
`../../docs/longcat-stage1-execution-preparation.md`.

## Future command — DO NOT RUN under this preparation instruction

After separate explicit approval only, create `plans/image.authorization.local.json`
from the unapproved template, confirming the exact plan fingerprint and $1 gross
scope, a fresh `stage1-cpu-<UUIDv4>` ID, one attempt, genuine operator evidence,
target workspace, `main` environment, actual builder 2026.10 and a UTC expiry
with more than 1,770 seconds remaining and at most 24 hours in the future.
Explicit acknowledgements cover the unsigned-wheel limitation, nonabsolute
billing protection and creation/use of the scoped replay Dict.

```powershell
Set-Location C:\Users\ctrld\OneDrive\Documents\AI-Video-System\migration\longcat_stage1_revision
$stage1Python = 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe'
& $stage1Python -B -m preflight.longcat_cost run --execute --plan plans/image.json --authorization plans/image.authorization.local.json
```

This is an execution-capable revision, not an execution authorization. The
local file is not created/approved by preparation. Never reuse prior approvals,
delete claims, or run concurrent OneDrive replicas. Git ignore does not control
OneDrive synchronization.

## Controls and their limits

One durable local claim precedes cloud calls. One remote atomic Dict claim
precedes installation; ambiguous claim failures are not retried. The new named
Dict `longcat-stage1-cpu-replay-v1` is control metadata only, not a model/output
Volume or persistent compute deployment. Its future creation is in the approval
scope; it is intentionally retained. Dict expiry is not a permanent ledger;
durable local claims and a short absolute remote expiry remain mandatory.

CPU installer: 2 cores / 8 GiB requested, 1,650-second server timeout and maximum
1,600-second nested preparation bounded by remaining expiry. Probe Function:
0.125 cores / 128 MiB, timeout/startup 60 seconds, retries 0, single-use/max-one,
no warm pool. Independent active-attempt deadline: 1,770 seconds. The 1,800-second
profile value is a **planning envelope**, not an app-wide server timeout.

Cleanup cancels the owned call, stops only its App, exits its context and verifies
App state plus both registered and CPU-builder Function stats. Pinned SDK 1.7.0
private dependency introspection identifies builder handles; tests cover it
without hydration. Unknown handles or active runners/inputs fail closed; a ready
receipt is not emitted. Workspace billing snapshots require resource-level
reconciliation after termination, not an assumed settled attempt cost.

Image.run_function has no public retries=0 parameter in SDK 1.7.0. The atomic
guard prevents duplicate installation bodies, not every provider allocation or
bootstrap charge. No $1 absolute invoice guarantee is claimed. Image builder
resource peaks, actual stop behavior, account access/credits and build completion
remain unverified until a separately authorized attempt. Do not retry or proceed
to another stage after failure or unconfirmed resource/billing status.
