# Isolated LongCat runtime, Step 3C.4

This directory is independent of locked Step 2/2.1 and Step 3C.2. The default
commands inspect files only. No output is automatically approved. Read
`../../docs/step3c4-longcat-runtime-implementation.md` for verification limits,
cost assumptions and missing inputs. No operation below has been authorized
merely by its inclusion in these instructions.

## Local checks; safe to run now

Run from the project root in PowerShell:

```powershell
$lcPython = 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe'
& $lcPython -B -m preflight.step3c4 inspect
& $lcPython -B -m preflight.step3c4 audit
& $lcPython -B -m unittest discover -s preflight/step3c4/tests -v
```

The model-store tests create tiny synthetic bytes in temporary directories and
use real hardlinks. The restricted Windows filesystem session denies hardlinks;
the same suite passes in the ordinary local filesystem. Do not replace hardlinks
with copies just to make a restricted run pass. No test contacts Modal or loads
model weights. The synthetic approvals are temporary test data only.

## Plans and explicit authorization

```powershell
& $lcPython -B -m preflight.step3c4 plan --phase prepare --output preflight/step3c4/state/prepare.local.json
& $lcPython -B -m preflight.step3c4 plan --phase download --output preflight/step3c4/state/download.local.json
& $lcPython -B -m preflight.step3c4 plan --phase first --output preflight/step3c4/state/first-draft.local.json
```

These commands write plans and `*.authorization.local.json` templates with
`approved: false`. They do not contact a service. Complete inputs locally, then
seal an edited draft under a new filename:

```powershell
& $lcPython -B -m preflight.step3c4 seal --plan preflight/step3c4/state/first-draft.local.json --output preflight/step3c4/state/first.local.json
& $lcPython -B -m preflight.step3c4 validate --plan preflight/step3c4/state/first.local.json
```

Sealing does not approve a plan. It recomputes its semantic SHA-256 and writes a
new **unapproved** authorization template. Generation sealing fails until all
required assets/runtime evidence exist. Never fill an unknown evidence field
with a guessed value. A changed implementation requires a new plan and review.

Only an operator may supply `approved: true`, a unique `authorization_id`,
`operator_evidence`, `attempts: 1`, matching phase/fingerprint and the approved
`max_gross_usd`. Approval JSON is local evidence, not authentication. One claim
is durable and consumed before the operation, including failures. Do not delete
claims or reuse an authorization on another machine or OneDrive replica.

## Phase A — future separately authorized setup

Local Docker Linux-amd64 engine with BuildKit support is required; none is
installed here. The context is this directory only. The build downloads runtime
packages and pinned source **but no model weights**. It compiles FA2 without a
GPU, checks imports, and writes a build receipt. It does not push a registry or
build/deploy on Modal.

```powershell
& $lcPython -B -m preflight.step3c4 build --execute --plan preflight/step3c4/state/prepare.local.json --authorization preflight/step3c4/state/prepare.authorization.local.json --output preflight/step3c4/build
```

After a successful build, review the actual image size, import receipt and
licenses; authorize registry upload and Modal CPU-only image import separately
within the setup budget. Record both the immutable registry digest and returned
Modal image ID. Phase B uses **Image.from_id**, never a lazy registry build.
No registry-upload or Modal-image-import automation is implemented: the host,
registry and builder cost have not been selected/verified. This is a remaining
setup gate rather than an implicit cloud-build permission.

The download command below fetches only the 40 listed files, verifies every
size/SHA-256, reuses content-addressed objects, and refuses corrupt caches. Use a
hardlink-capable local filesystem **outside OneDrive** with at least 64 GiB free
(model payload plus 5 GiB margin); allow more for runtime images separately.
The CLI never changes OneDrive settings. Set all three `plan.setup` names and
`create_storage: true` only if creating those scoped Modal objects was explicitly
approved. Otherwise it only prepares a local cache, or uses existing objects.
Reseal edited plans before approval.

```powershell
& $lcPython -B -m preflight.step3c4 download --execute --plan preflight/step3c4/state/download.local.json --authorization preflight/step3c4/state/download.authorization.local.json --store C:/AI-Video-Cache/longcat-step3c4
& $lcPython -B -m preflight.step3c4 verify-models --store C:/AI-Video-Cache/longcat-step3c4
```

Downloading and uploading models are CPU/network preparation operations; they
never allocate a GPU. No automatic HTTP retries/resume. A failed attempt needs
new operator authorization; verified objects remain reusable. Modal upload is
optional and may incur storage/transfer charges. Authorize retention separately.
The default deadline does not guarantee completing a 63.16 GB transfer.

## Required first-generation plan

Supply `operator.character_id`, `identity_revision`, exact `prompt` and
`dialogue`. `assets` must contain exactly two explicit approvals:

* `role: image`: approved PNG, portrait 9:16, at least 736x1248 pixels (for
  example 1080x1920), stable `asset_id`, path, SHA-256 and approval evidence.
* `role: speech`: approved **exactly 12.000 s**, 48 kHz mono PCM WAV, 16- or
  24-bit; original voice and dialogue rights, stable ID/hash/evidence. Silence
  fixtures never satisfy creative approval.

`runtime_receipt` must contain actual `imports_passed`, `models_verified`,
`commercial_mdx_only`, `no_gpu_build` evidence, matching `bundle_sha256` and
`models_manifest_sha256`, `image: registry/repository@sha256:...`,
`modal_image_id: im-...`, `app_name`, `model_volume`, `output_volume`.
Copy these from actual setup results, not this documentation. Model receipt
alone cannot certify runtime imports; the runtime rehashes all 40 files again.

Approve the native bucket preprocessing and `delivery.crop_approved: true`
explicitly: 736x1248 native output is display-cropped to 702x1248 (9:16), without
rescaling or re-encoding video. The delivery path is unverified on actual model
output. Failed frame/crop/AV-timeline checks stop rather than change quality.

## Phase B — future separately authorized generation

```powershell
& $lcPython -B -m preflight.step3c4 generate --execute --plan preflight/step3c4/state/first.local.json --authorization preflight/step3c4/state/first.authorization.local.json --output preflight/step3c4/outputs
```

One named H200 Sandbox, eight-step BF16 inference, four segments, no retries.
Three bounds: 2520 s command (+5 s kill grace), 2670 s independent deadline,
2700 s server lifetime. Termination runs from `finally`; outputs are retrieved
only after termination is confirmed. `result.json`, `resource.json`, and
`billing.json` keep status and evidence; native/delivery files are verified
against SHA-256 metadata. There is no production import or quality approval.

If status is UNCONFIRMED, use the recorded app/name/ID to inspect and terminate
**only that Sandbox**, before another attempt. Process death/network failure
can prevent cleanup; the server timeout is a backstop, not an invoice guarantee.
The local controller has no generation retries; SDK transport/platform retry
semantics have not been live-certified.

Billing snapshots are workspace aggregates, not settled attempt costs. Until
scoped settlement is checked, `actual_cost_usd` stays unknown. Inspect the
Modal dashboard for this resource and reconcile charges, credits, storage and
any other workspace activity before treating a run as financially closed.

After successful setup, a new `recurring` plan avoids model/network setup but
still includes cold start/loading/hash verification. The optional `warm20`
profile requires a measured successful same-runtime receipt (elapsed <=1000 s)
and fresh authorization. No runtime is invented and no profile is selected
automatically.
