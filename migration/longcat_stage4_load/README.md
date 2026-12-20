# Stage 4 H200 model loading

**The corrected controller passed offline regression checks. Execution awaits fresh approval.**

Attempt 1 failed before app creation. The previous adapter accessed a private
field hidden on the public Modal Volume. Its consumed authorization and failure
remain in place. The [original summary](evidence/attempt1-summary.json) records
zero active GPUs, containers and tasks after that attempt. No invoice settlement
is inferred. The original plan and previous versions of changed files are in
[evidence/attempt1-original](evidence/attempt1-original/). Its hash inventory
also covers originals still in place.

## SDK correction and evidence

The Windows controller keeps the public Volume returned by
`with_mount_options(read_only=True)` for `app.function`. Only the validation
helper translates the handle through the SDK synchronizer. It uses Modal
1.7.0's own `_volume_to_mount_proto` serializer and checks the approved ID
against both the handle and the plan, requires exactly `/models`, refuses
subpaths and requires read-only protection. Until this passes, the local
resource report leaves the mount mode and path unknown. The check describes
the serialized request. Server enforcement remains untested. The translation
and serializer are private interfaces tied to this exact SDK version.

The offline Windows test constructs real public Volume, Image, App and Function
objects. Synthetic metadata substitutes for remote resources. An in-memory
stub intercepts the SDK's FunctionCreate request, then the test decodes the
wire bytes and compares its only Volume mount with the validated protobuf.
It also checks the reused image, five source mounts, worker entry point, GPU,
CPU, memory, timeouts, network block, zero retries and single-container limits.
The public async method signatures for run, spawn, get, cancel and stop match
the controller. The status and billing tests use real protobuf responses with
synthetic values. Worker SDK client handling remains unchanged. The Stage 2
terminal H200 task record matches the GPU type and count checks.

**10 distinct targeted checks passed.** No prior suite ran. The Windows
[initial run](evidence/mount-fix-windows.log) passed seven of eight checks.
The request test initially lacked synthetic MountHandleMetadata. After that
fixture correction the serialized request passed, and [signature inspection](evidence/mount-fix-wire.log)
required the explicit receiver on the SDK wrapper. Only that test ran again
and [passed](evidence/mount-fix-wire-final.log). The two updated
[startup tests](evidence/mount-fix-startup.log) passed in the isolated Linux
Python 3.11.18 environment with network and GPU access disabled. Both replaced
the permissive Volume mock with the real public handle path.

A local module name collision during resealing invoked the Stage 2 preparation
script, rewriting its pins, four plan/template files and fingerprint manifest
with identical bytes. File timestamps may have changed. All 723 pre-Stage-4
hashes still match. The correct seal was then generated with the explicit
Stage 4 script path. No prior authorization or execution record was rewritten.

## Corrected approval boundary

- Plan [load.json](plans/load.json) has fingerprint `52e1f7ccd0479723878dc57b72cc9d55b39c2d53a30305844eb64f30d8e09661`.
- Adapter fingerprint is `525eb447a72abbb78461d0bd4e693a1e93d22fcaf9f728469b407d44119eaee6`.
- [Fresh request](plans/load.mount-fix.request.json) has ID `longcat-stage4-260c7888-633b-4555-83e2-05d5f89c3709`.
- The attempt 1 approval in `plans/load.approval.local.json` is consumed and must remain untouched.

Only the plan and adapter fingerprints changed in the sealed execution plan.
The new request is unapproved. After fresh operator approval, reconfirm the
workspace, zero paid limit, sufficient credits and matching prices. Record
the new evidence, expiry and six acknowledgements in a separate
`plans/load.mount-fix.approval.local.json`. The six cover read-only reuse,
ongoing storage until deletion, nonabsolute budget protection, provider usage
versus final invoice, loading only and the unsigned wheel. A proposed one-hour
window begins at approval. The controller requires more than 870 seconds
remaining, at most 24 hours and expiry before the existing storage review.

Only after those gates pass, use the authenticated Windows controller from
this directory. The cloud image keeps its own Python 3.11.18 runtime.

```powershell
& 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe' -B -m stage4 run --execute --approval plans/load.mount-fix.approval.local.json
```

This command has not been run. Stop after the single attempt, verify resource
termination and reconcile app usage after the billing hour closes. Any
unresolved status requires evidence review. Stage 5 remains unauthorized.

## Exact proposed attempt

| Item | Sealed value |
|---|---|
| Workspace / environment | `nitish-70583` / `main` |
| Existing image | `im-w3a4hmYSGme9PCBYHDgFzK` |
| Existing Volume | `longcat-stage3-original-models-v1` / `vo-RdH0KJIvOy2hGSOmNMb7hp` |
| Mount | `/models`, read-only; no creation, deletion, writes or commits |
| Resources | One H200, 4 physical CPU cores, 256 GiB RAM |
| Bounds | 900 s server, 120 s startup, 870 s independent controller deadline, 840 s maximum child runtime |
| Cleanup / status / billing bounds | 30 s / 30 s / 20 s |
| Attempts | One; no automatic application retry; single-use container, maximum one container |
| Proposed ceiling | **$2.25 gross**, currently unapproved |
| Network / credentials | Worker network blocked; no Modal Secrets passed to worker |
| Scope | GPU model loading only; no generation, download, rebuild or promotion |

Python 3.11.18, Modal SDK 1.7.0, the original 91 LongCat package versions,
116 total runtime packages, the 42-package system closure and official
FlashAttention 2.7.4.post1 wheel are unchanged. Wheel SHA-256:
`58853b28a5a926cae14402bfd8d4d93a45ebf8f9e79533f37ab09d0d77a99c05`.
Its locally verified SHA-256 and official release origin do not constitute a
publisher-signed digest or attestation; that limitation remains accepted only
within previously tested scope and must be acknowledged for this attempt.

The loader follows the pinned official runner through `pipe.to(0)` and stops:
single-rank NCCL/context parallel setup; BF16 tokenizer/text encoder/VAE/
scheduler/DiT; original DMD and OPSD LoRAs (rank 128, alpha 64, mix alpha 1,
mix steps 4); unchanged Whisper load; strict existing CUDA MDX wrapper;
`avatar-v1.6` mapped internally to `avatar-v1.5`; eight-step pipeline setup.
It verifies FA2 and both LoRAs' step-zero state. It never invokes the pipeline.
No quantization, compilation, attention fallback or encoder precision change.

The complete baseline is copied unchanged from Stage 3: native 736Ã—1248,
25 FPS, 93-frame chunks, 13-frame overlap, four segments / 333 workload frames,
seed 42, eight inference steps, CFG values 1, reference index 10 and mask range 0.
These generation settings are retained as metadata, not exercised in Stage 4.

At execution, the already-passed verifier will independently re-read/hash the
mounted files before loading. This is an execution-time integrity requirement,
not a repeated local Stage 3 test. The `/models` mount-root symlink handling and
bounded subprocess helper are byte-identical copies of Stage 3. The SDK owner
loop and cached-client handling are reused. The existing replay Dict
`longcat-stage1-cpu-replay-v1` receives fresh dispatch/body claims.

Metrics returned locally include full-file hashing time, per-component loading
time, process/cgroup peaks, sampled NVML memory, Torch allocated/reserved peaks
and remaining VRAM. A minimum 10 GiB post-load margin is an engineering screen;
it cannot establish inference fit, image quality or production readiness.

## Estimated budget, not a measured runtime

Captured provider rates from 2026-12-15 are H200 **$4.99/hour**, CPU
**$0.04730/core-hour**, memory **$0.008/GiB-hour**, storage **$0.09/GiB-month**,
egress **$0.04/GiB**. Current pricing/account state must be reconfirmed before
execution; no fresh provider query was made in this preparation.

The full-resource scenario conservatively charges GPU/CPU/RAM for
900 + 120 + 30 = **1,050 seconds**:

- GPU $1.455417 + CPU $0.055183 + memory $0.597333 = **$2.107933**.
- Pro-rata existing model storage for that interval, assuming a 30-day month:
  **$0.002145**. One MiB exported metrics adds about **$0.000039**.
- Combined scenario: **$2.110117**, approximately **$0.139883** below $2.25.
- The older rounded per-second validation rates gave $2.107056. The correct
  headroom for the captured hourly compute scenario is $0.142067, correcting
  an arithmetic typo in OpenCode's handoff.

No runtime is invented: hashing/loading may exceed the bound, GPU availability
may delay startup, and one bounded attempt may finish without a loaded model.
Timeouts, stop requests and the account's $0 paid limit do not guarantee an
absolute billing cap. The ceiling is a proposed operator limit, not a provider
hard reservation. Any failure consumes the authorization; no automatic retry.

Storage at list price before included allowances would be approximately
**$0.17648/day**, outside the attempt interval. Its existing review deadline is
**2026-12-18 18:10:07.706915 UTC**; no extension or deletion is performed here.
This is a development diagnostic budget, not evidence that finished videos cost
$1 or less. Generation costs must be reconsidered using measured Stage 4 data.

