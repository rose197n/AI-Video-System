# LongCat cost preflight — additive implementation

All Step3C.4 and production files stay locked. This package uses their unchanged
BF16/eight-step/native-resolution baseline and inference entry point. Its new
execution path uses ephemeral Modal Functions and direct CPU image preparation.
It introduces no new installed inference dependencies or production approvals.

Nothing here authorizes cloud activity. Read
`../../docs/longcat-cost-optimization.md` for cost assumptions and limitations.

## Safe local commands

Run from the verified project root:

```powershell
$lcPython = 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe'
& $lcPython -B -m preflight.longcat_cost economics
& $lcPython -B -m unittest preflight.longcat_cost.test_cost -v
& $lcPython -B -m preflight.longcat_cost validate --plan preflight/longcat_cost/state/image.json
```

The supplied `state/image.json` plan and `state/image.authorization.local.json`
are **unapproved**. The plan specifies CPU-only image preparation, not weight
downloads or a GPU. These files are ignored by Git; OneDrive synchronization is
unaffected. Never put credentials into a plan, authorization or input prompt.

## Next execution command — ONLY after separate image-budget authorization

Review the supplied image plan, its source fingerprints, the **$2 gross** setup
proposal and the remaining builder billing uncertainty. Only the operator can
provide `approved: true`, `attempts: 1`, a unique `authorization_id`, and genuine
`operator_evidence` in the matching authorization file. Leave the phase,
fingerprint and gross allowance bound to the reviewed plan. The program does
not authenticate the person editing JSON.

```powershell
& $lcPython -B -m preflight.longcat_cost run --execute --plan preflight/longcat_cost/state/image.json --authorization preflight/longcat_cost/state/image.authorization.local.json
```

**Do not run this under the current zero-expenditure instruction.** It would
create an ephemeral CPU-only Modal build/probe app. It needs no local Docker,
private registry or registry credentials. The bootstrap uses the same pinned
CUDA/Python inputs; pip/FA2/source staging and import checks run in a CPU step
requested at4 cores/32GiB, maximum6900seconds. Whole local deadline7170seconds.
The $2 allowance covers a two-hour full-request compute scenario plus reserve;
provider bootstrap/builder behavior is still unverified and it is not a hard
invoice cap. Raw cloud logs are not printed by this CLI.

After completion, inspect `outputs/<authorization-hash>/result.json`,
`resource.json`, `billing.json`, and `image-ready.json`. Do not proceed unless
the result has completed, cleanup is confirmed, and the image import checks
passed. A missing or failed receipt is a blocker. Retain the immutable Modal
image ID and source fingerprints; no registry digest is fabricated.

## Separate CPU model preparation — future $0.25 proposal

Create an unapproved draft:

```powershell
& $lcPython -B -m preflight.longcat_cost plan --phase models --output preflight/longcat_cost/state/models-draft.json
```

Edit the draft locally: copy the **actual** `image-ready.json` object into
`image_receipt`. Review all three dedicated `storage` names. Set `storage.create`
to true only when creating these newly scoped objects has been authorized; the
default is false. The three objects are a model Volume, output Volume and small
claim Dict. They never point to the production library.

```powershell
& $lcPython -B -m preflight.longcat_cost seal --plan preflight/longcat_cost/state/models-draft.json --output preflight/longcat_cost/state/models.json
```

This writes `models.authorization.local.json` with **approved:false**. After
separate operator approval only:

```powershell
& $lcPython -B -m preflight.longcat_cost run --execute --plan preflight/longcat_cost/state/models.json --authorization preflight/longcat_cost/state/models.authorization.local.json
```

It would fetch the40 pinned model files on CPU into the dedicated Volume,
stream-check sizes/SHA-256 and commit a models-ready receipt. No GPU is requested.
The selected manifest has40 unique hashes: one persistent binary per file,
without relying on hardlink support in Modal Volumes. Matching existing files
are rehashed and reused; corrupt files stop execution. Interrupted partials
never become ready files. No automatic download retry or precision change.
The45min window is not a throughput measurement or completion guarantee.

## First generation — future $6 diagnostic proposal

```powershell
& $lcPython -B -m preflight.longcat_cost plan --phase first --output preflight/longcat_cost/state/first-draft.json
```

Supply actual image/models receipts, and these missing operator inputs:

* Character ID and immutable identity revision.
* Approved 9:16 female fitness-character PNG, at least736x1248, stable asset ID,
  path, SHA-256 and explicit approval evidence.1080x1920 is suitable input geometry.
* Approved exact12.000s speech: mono48kHz PCM WAV,16/24bit, ID/path/hash/evidence,
  exact transcript and usage rights. There is no generated voice substitute.
* Exact prompt with expression, movement and camera instructions, and dialogue.
* Explicit `delivery.crop_approved:true` for736x1248 native-bucket conditioning
  and702x1248 exact9:16 display crop, unchanged from the reference implementation.
* `acknowledge_platform_rescheduling:true` after reviewing the Function caveat.

```powershell
& $lcPython -B -m preflight.longcat_cost seal --plan preflight/longcat_cost/state/first-draft.json --output preflight/longcat_cost/state/first.json
& $lcPython -B -m preflight.longcat_cost validate --plan preflight/longcat_cost/state/first.json
```

The newly written `first.authorization.local.json` is unapproved. Only after
its separate one-attempt$6 approval and completed setup:

```powershell
& $lcPython -B -m preflight.longcat_cost run --execute --plan preflight/longcat_cost/state/first.json --authorization preflight/longcat_cost/state/first.authorization.local.json
```

This is a **diagnostic ceiling**, not a quoted recurring video cost. One H200,
4CPU/256GiB, original BF16,8steps,mix4/1, four segments/native736x1248/25FPS.
No warm pool, no compilation/quantization change, no deployment kept running.
One input, max1 container, single-use container, application retries0;
2520s subprocess bound,2670s independent local deadline,2700s Function timeout.

An atomic remote Dict claim before model imports prevents a restarted input
from generating again. The original durable local authorization claim also
remains consumed after failure. The Dict expires after7 days of inactivity and
is not a permanent ledger; an absolute per-attempt expiry is checked remotely.
Do not delete/reuse local claims or run concurrent copies through OneDrive.
Modal may still allocate/restart a container before the remote guard runs, so
this does not guarantee exactly one billable allocation or absolute spending.
GPU non-preemptible Functions are unsupported. No automatic fallback/retry.

`finally` cancels the owned call and stops only its ephemeral app. Latest App
state plus zero live Function runners/inputs is required for confirmed cleanup.
Unconfirmed shutdown blocks automatic retrieval and needs scoped inspection
before another authorization. The server timeout is per invocation, not a
hard app-wide invoice deadline. Network/process/provider failures remain risks.

After confirmed stop, native/delivery files are retrieved with checksums.
`resource-measurements.json` reports sampled GPU memory, cgroup host-memory
peak and combined hash/load/inference/export time where available; missing
measurements stay unknown. Device samples are not exact Torch peak counters.
Workspace billing snapshots are not settled per-attempt cost; reconcile the
recorded app/function/call IDs and final charges before another test.

No output is imported into production automatically. Technical completion does
not approve quality; all outputs remain UNREVIEWED. Human review and the locked
three-decision process remain unchanged.

## Changing hardware or testing accelerations

The runnable first profile deliberately accepts only the reviewed configuration.
The calculator's128GiB/H100/A100/L40S/RTX scenarios are **not executable profiles**.
A measured resource/time result and fresh reviewed implementation/authorization
are required before selecting them. Do not relabel a hypothetical row as an
approved configuration. Warm in-memory model reuse is not implemented: the
current stock subprocess loads models again for each attempt, even if its
Volume/image cache is warm.

To make a new blank plan, use a new output filename. The CLI refuses overwrites.
`seal` updates fingerprints and writes another **unapproved** template; it never
changes parameters, optimizes a prompt or grants permission.
