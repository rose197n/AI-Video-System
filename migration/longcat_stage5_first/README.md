# Stage 5 first LongCat video

Local preparation passed. The asset-bound plan awaits separate GPU approval.
The protected Stage 4 evidence records a successful load, zero active resources after termination
and $0.32212983 in gross app usage. Stage 5 validates the evidence and uses the same image
`im-w3a4hmYSGme9PCBYHDgFzK` and read-only Volume
`vo-RdH0KJIvOy2hGSOmNMb7hp` at `/models`. It verifies all 40 cached files before loading.

The runner is the original hash-pinned LongCat source at
`58eb336edc5c8c63389838727e40b8c18434e54e`. It uses one H200, original BF16, FA2,
both DMD and OPSD LoRAs, the four-step mix with alpha 1, eight inference steps per segment,
seed 42, native 736×1248 at 25 FPS and four 93-frame segments with 13-frame overlaps.
The locked configuration has text and audio guidance 1, reference index 10, mask range 0,
and both compile switches and quantization disabled. The 333 generated frames describe
the workload. The upstream mux uses the supplied 12-second audio and may stop the native
file at 300 frames, as the synthetic test did.

The previous draft entry point expected writable `/outputs` cloud storage and used a
verifier that rejects Modal's trusted mount root symlink. This adapter uses Stage 4's
verifier and serialized read-only Volume check. It starts the original runner inside a
private temporary directory with the same single-rank NCCL loopback pattern as Stage 4.
Source files and input bytes use startup mounts with `copy=False`. The worker uses offline
mode, a network block and no Modal Secrets. The backend checks workspace, environment,
idle resources, the original image, the existing Volume and account rates before dispatch.

## Inputs and operator decision

The production SQLite library had zero records on the original read-only inspection.
The Stage 5 inputs are supplied directly by the operator. Use [inputs.template.json](inputs.template.json) to record:

1. Character ID and identity revision, with an explicitly approved upright, single-frame
   **9:16 PNG** showing the intended person, outfit, scene and framing. Use at least
   736×1248 pixels and exact 9:16, for example 900×1600. The upstream bucket code selects
   the 736×1248 native frame from that aspect ratio. The upload limit is 32 MiB.
2. Approved **12.000-second mono PCM WAV**, 48 kHz, 16 or 24 bit, exactly 576,000 samples,
   with the final performance and the exact dialogue transcript. Provide the approval
   evidence for both the image and speech. The final clip uses this recording.
3. Exact prompt with expression, movement, framing and camera instructions. The plan
   proposes a **702×1248** delivery display crop (16 pixels left, 18 right) and the
   300-frame delivery. The runner applies its native bucket preprocessing and uses
   the supplied recording.

Store the operator submission as `inputs/operator.local.json` and reference the local
file paths. The plan binds both media checksums, the exact instructions and the
proposed crop. The selected files and prompt are sent to the user's Modal workspace
only when an approved attempt starts. The approved speech and identity image should be
authorized for that processing. Store private input and output outside synced folders
if needed. Git ignore does not control OneDrive sync.

## Budget and stop conditions

Stage 4 measured 57.54 seconds across timed loading components, 87.20 seconds for file
verification, 166.57 seconds on the H200 and a **$0.32212983** app charge. The load used
49.97 GiB peak sampled GPU memory and left 90.16 GiB free. Inference, VAE decode and
export resource use have yet to be measured.

The captured Modal rates from the Stage 4 renewal are $4.99/H200-hour,
$0.04730 per CPU core-hour and $0.008 per GiB-hour. The sealed configuration retains
four CPU cores and 256 GiB RAM for the first generation. At the full $7.22720/hour,
adding 5, 10 or 20 minutes of generation and export to the measured Stage 4 charge
gives compute scenarios of about $0.92, $1.53 or $2.73 respectively.
First-run and recurring costs require actual inference measurements.

The existing **$6.00 proposed gross ceiling** allows the first attempt under the
following conservative scenario:

| Basis | Estimate |
|---|---:|
| 2,700 s server + 120 s startup + 30 s termination at full resources | $5.72153 |
| Existing Volume prorated at captured list rate for 2,850 s | $0.00582 |
| Up to 256 MiB of video egress at captured list rate | $0.01000 |
| Total scenario | **$5.73735** |

The local deadline is 2,670 seconds. The child is limited to the lesser of 2,520 seconds
or time remaining minus a 90-second transfer reserve. Normal finish, error and
cancellation all proceed to app shutdown. The replay Dict and local durable claim
permit one request and one generation body. Modal's SDK rejects a retry argument on
generator functions, which do not support application retries. Provider scheduling
and rate assumptions can affect charges. The budget and the account spend setting do
not guarantee an absolute billing limit. The existing model-cache review deadline is
2026-12-18 18:10:07.706915 UTC. Approval must extend beyond the run deadline and end
before that review time.

## Retrieval and acceptance

The worker checks the pinned FFmpeg binary and uses the image's narrow format-duration
FFprobe shim. It preserves the native MP4. Delivery copies the H.264 video, applies only
the approved SPS display crop and muxes the original speech as AAC. The media probe decodes
the clip with the explicit PyAV unaligned-crop flag to enforce the exact crop. It checks
dimensions, 25 FPS, per-frame timing, 300 delivered frames, decodable audio and the
start/duration tolerance of 50 ms. The CPU fixture confirmed the exact crop and timeline
with the original codec options. Playback in the user's delivery player remains a review item.

Modal's generator data plane returns ordered 256 KiB chunks, with the runtime's negotiated
inline limit checked before generation. This avoids a single oversized function result
and the corresponding object-storage upload path. The controller checks order, size and
SHA-256, then publishes `native.mp4`, `delivery.mp4` and `receipt.json` together under
`outputs/<claim>/video/`. Missing or corrupted transfer data cannot produce a published
pair. No persistent cloud output storage is required. Full inference, native encoding of
actual model output and remote transfer remain untested in the cloud.

Review the delivered clip for identity, lip synchronization, speech fidelity, visible
artifacts, natural movement and framing. The technical receipt records `UNREVIEWED`.
Production registration and human approval remain separate operator actions.

## Local commands and approval boundary

From this directory using the authenticated Modal 1.7.0 Windows controller:

```powershell
$python = 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe'
& $python -B -m stage5 review
& $python -B -m stage5 prepare --inputs inputs/operator.local.json
```

The first command is an asset-free review. The second validates the submitted image and
speech, writes the asset-bound plan and creates an unapproved request with a fresh
Stage 5 identifier. Review the bound plan before approving it. Complete a separate
`plans/first.approval.local.json` using that request and the explicit operator evidence,
expiry, sufficient live credits, $0 paid limit, matching rates and acknowledgements.
Record explicit consent to use and upload the exact asset checksums in
`confirmed_asset_sha256` and to apply the exact delivery crop in `confirmed_delivery`.
Both fields remain empty until final consent. The execution gate compares both
confirmations with the sealed plan.
The acknowledgement fields cover read-only reuse, existing storage, budget limitations,
usage versus final invoice, the unsigned wheel, input upload and retrieval, and the
unmeasured first inference. Recheck the account and rates before execution.

Only after the new request is approved:

```powershell
& $python -B -m stage5 run --inputs inputs/operator.local.json --approval plans/first.approval.local.json --execute
```

Use the claim directory and `resource.json` to identify the app. If immediate cleanup
was unconfirmed, the read-only verifier below checks the stopped app and terminal H200
task. Add `--billing` once every hour touched by the app has closed. The billing mode
captures one attributed usage report and preserves invoice settlement as unverified.

```powershell
& $python -B -m stage5.reconcile <claim-key>
& $python -B -m stage5.reconcile <claim-key> --billing
```

Five distinct targeted checks passed in the retained CPU runtime under the existing
offline harness. The first run passed both transfer checks. The SDK and media checks
found a generator retry-parameter incompatibility and PyAV crop alignment issue.
The two corrected checks passed. The input and approval check also passed.
See the logs in `evidence/`. The harness was first invoked before the evidence directory
existed, so that invocation ran no tests. No previous suite was repeated. No cloud
execution or GPU allocation occurred.
