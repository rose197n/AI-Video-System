# Kandinsky S2V 1.0 Pro Distilled — one isolated 15 s test

Status: **ATTEMPT 3 COMPLETED LIVE — 15 s MP4 DELIVERED LOCALLY AND SHA-256 VERIFIED; POST-RUN LOCAL RETRIEVAL DEFECT RECOVERED AND FIXED; CREATIVE QUALITY UNREVIEWED; NO ATTEMPT 4 AUTHORIZED**
Creative quality: **UNREVIEWED** (operator review of the delivered MP4 pending)
Current plan fingerprint: `65c063386890292a169ea698c517463fbe2d0bfeeb82d4b88c9494183065aa08` (post-run fix; attempt 3 executed under `55746e741f806887f7900a2d1fd4364f52e1db7d37c6e6c4e8e7a2cb78c72039`)

## Attempt 3 live outcome (2026-12-20)

Explicit operator authorization `kandinsky-s2v-attempt-3-20261220T134103Z`
(stated Modal balance $19.99, ceiling $2.00, minimum remaining $17.99) was
validated and attempt 3 ran once in Python UTF-8 mode with the unchanged
official config, approved inputs, and no retries.

- Image build succeeded: Python 3.13.18, torch 2.13.0+cu130, CUDA 13.0,
  flash-attn-3 3.0.0 via official `uv sync --frozen --no-dev`.
- CPU staging verified and committed all 27 pinned weight files,
  67,810,047,856 bytes, in 265.627 s.
- One H100 80GB HBM3 worker (driver 620.70.10) probed `flash_attention_3`,
  torch 2.13.0+cu130 / CUDA 13.0, ran the official CLI once in 603.975 s
  (worker total 629.351 s), and committed a structurally validated output.
- Delivered local file:
  `operator-input/kandinsky-s2v-pro-distill-15s-once-attempt-3/result.mp4`
  — 3,619,144 bytes, SHA-256
  `b80ab8d26ff16d1f8d7b5336552c087e457641adba041a0d92a422c32c0bf686`
  — 512x768, 25 fps, 375 frames, 15.0 s container, H.264 yuv420p + AAC
  48 kHz mono (audio 15.019 s, 704 decoded frames).
- Execution time: start `13:41:12.227Z` → GPU result `13:57:22.783Z`
  = **970.556 s (16 min 10.6 s)**; local controller exited at
  `13:57:33.157Z` (980.93 s from start). Local file recovery finished at
  `13:58:31Z`.
- Live metered cost for the attempt-3 app `ap-rzFg7aLlULv0hu6OX7Z788` from
  Modal's daily billing report: **$0.93631659** (H100 $0.75341325, memory
  $0.14012380, CPU $0.04179181, network egress $0.00098773) — below the
  $2.00 authorized ceiling and the $1.98509 modeled maximum, with
  $1.06368341 headroom. Volume storage is billed separately; both
  attempt-3 Volumes were deleted after verified local delivery (result
  Volume 14:01:59Z, models Volume 14:02:50Z) to stop further accrual.
  See `cost-receipt.json` and `recovery.json` in the run directory.
- GPU termination: app state `stopped` with `0` tasks (`stopped_at`
  2026-12-20 19:27:31+05:30 = 13:57:31Z); `modal container list` returned
  `[]`; no retries or further containers were created.

### Attempt-3 post-completion local retrieval defect and recovery

The GPU worker completed and committed `result.mp4`, but the local
controller then called `result_volume.reload()` outside a running Modal
function, raising `RuntimeError: reload() can only be called from within
a running function`. The wrapper wrote `failure.json` and retained both
Volumes. The defect was local only: the committed result was downloaded
with the local Modal client `Volume.from_name(..., version=2).read_file`,
matched the worker receipt byte-for-byte (3,619,144 bytes and SHA-256
`b80ab8d2...0bf686`), and was written exclusively with fsync as
`result.mp4`. `gpu-result.json`, `receipt.json`, `cost-receipt.json`, and
`recovery.json` were reconstructed in the run directory; the original
`failure.json`, `run.jsonl`, `stage-result.json`, and
`authorization.used.json` were left unchanged. Both attempt-3 Volumes
were deleted after verification, and preserved attempt-2 Volumes were
left untouched. The wrapper now omits the invalid local `reload()` call;
the 10-group mocked validation suite passed again (10/10) after the fix.

### Prior attempts (evidence preserved unchanged)

Attempt 1's run directory `operator-input/kandinsky-s2v-pro-distill-15s-once`
is preserved unchanged (`failure.json`, `run.jsonl`,
`authorization.used.json`). It failed in the Windows Modal client before
`app_running`, image build, weight download, staging, or GPU allocation:
Python's default `cp1252` stdout could not encode Modal's `✓` progress
glyph (`UnicodeEncodeError`). Python UTF-8 mode (`python -B -X utf8 ...`)
is required to prevent that failure.

Attempt 2's run directory
`operator-input/kandinsky-s2v-pro-distill-15s-once-attempt-2` is preserved
unchanged (`failure.json`, `run.jsonl`, `authorization.used.json`; the
used authorization is
`operator-input/kandinsky-s2v-pro-distill-authorization-attempt-2.local.json`).
It passed the UTF-8 gate and created two fresh Volumes and a Modal app,
then failed during Modal image build (`ImageBuildError`) before staging or
GPU allocation: importing `/root/experiment.py` executed a top-level local
repository path calculation (`EXPERIMENT_DIR.parents[1]`) and raised
`IndexError: 1`. Attempt 2's two empty retained Volumes (`...-models` and
`...-result`) remain on Modal and must not be modified or deleted without
separate operator instruction. Attempt 3's fresh run directory
`operator-input/kandinsky-s2v-pro-distill-15s-once-attempt-3` holds the
completed run and recovery evidence. A future separately authorized run
would use attempt 4 (`operator-input/kandinsky-s2v-pro-distill-15s-once-attempt-4`).

Nothing in `LongCat` or the correction pipeline is imported, changed, or
reused.

## Attempt-3 pre-run fixes (live-validated) and post-run fix

The confirmed attempt-2 remote-import failure was fixed before attempt 3
without changing the official model/config, approved inputs, manifest pins,
cost model/ceiling, or prior attempt evidence:

- Local repository path discovery is isolated in `LocalController.discover()`
  and called only by local commands (`plan`, `preflight`, `run_experiment`).
  The module top level computes no local paths; importing `/root/experiment.py`
  has no local repository/filesystem dependency and does no I/O.
- `stage_weights` and `infer` are registered with `include_source=True,
  serialized=False`, so Modal mounts `/root/experiment.py` and remote workers
  import the module rather than relying on pickle-by-reference. The image-builder
  function uses the same source-mounted module. Remote workers never call
  `LocalController` or reference repository paths.
- A failed `call.cancel(terminate_containers=True)` is logged as `cancel_error`
  and cannot mask the original spawn/wait exception.
- Empty `nvidia-smi` stdout now fails with an explicit error instead of an
  uncaught `IndexError` during worker validation.

Local simulated/mocked validation passed (no network, no Modal RPCs, no real
run directory created):

- Isolated import of a copy of `experiment.py` with no repository siblings and
  no local parent layout; `LocalController.discover()` refuses cleanly if called.
- `__main__`-mode source inspection for `build_runtime`, `stage_weights`, and
  `infer`: module `experiment`, source mount `/root/experiment.py`, and builder
  function/image dependency metadata.
- CPU staging success (files, SHA-256/size checks, receipt, commit), duplicate
  claim refusal, and failure paths (size/SHA/Content-Length mismatch, existing
  or unsafe destination, network failure) without commit or leftover `.part`.
- GPU worker success (nvidia-smi/probe/CLI/validator order, pinned input checks,
  staging-receipt checks, output structural validation, result commit) and
  failure paths (GPU/driver/probe/input/receipt/CLI/timeout/validator failures,
  duplicate claim refusal) without commit.
- Modal argument serialization/deserialization with the actual preferred
  `DATA_FORMAT_PICKLE` format and mocked spawn input routing: stage arguments
  are inline (~5.6 KB), GPU arguments (~4.0 MB) use the blob-upload path, and
  hydrated Volume/Dict handles and input bytes round-trip intact.
- Full mocked local `run_experiment` success (Volume creation/hydration,
  source-mounted function registration, both spawns/claims, result retrieval and
  hashing, local file writes, receipt generation, deletion of both new Volumes)
  and failure paths (image-build error, stage/GPU errors, timeout cancellation,
  cancel-error preservation, mismatched transferred bytes, partial cleanup
  errors, authorization rejections before Modal actions or run-dir creation).
  The pre-run fake Volume allowed `reload()`, so this mock did not catch the
  local post-completion `reload()` misuse.
- Inspected installed Modal 1.7.0 signatures for Volume create/delete/from_name/
  hydrate/reload/read_file/mount options, Dict.ephemeral, App.run/function, and
  call get/cancel; all invoke signatures are valid. After attempt 3, the local
  controller no longer calls `reload()`.

Attempt 3 then live-validated image build, dependency install, pinned weight
staging, H100/FA3 probing, one official CLI generation, structural MP4
validation, and Volume commit. The post-run local `reload()` defect was fixed
by removing that call, and all 10 mocked validation groups passed again (10/10).
Live measured wall time, cost, GPU probe, and output structure are recorded in
the attempt-3 run directory (`receipt.json`, `cost-receipt.json`,
`recovery.json`). Creative quality remains **UNREVIEWED**.

## What this runs

- Official repository: `https://github.com/kandinskylab/kandinsky-s2v.git`
  at commit `d2a7cc24697c3ce6c150052a857455fe9995d0db` (MIT code).
- Runtime: fresh Modal image on `debian_slim` Python 3.13. Installs `uv==0.14.0`,
  checks out the exact commit, verifies `pyproject.toml`, `uv.lock`, and the
  official config hashes, then runs `uv sync --frozen --no-dev` against the
  official lock and PyTorch `cu130` index.
- Config: `s2v_pro_distill.local.yaml` is byte-for-byte the official
  `src/kandinsky_s2v/configs/s2v_pro_distill.yaml` except for the four
  `paths:` entries, which point at the staged local files under `/models`.
  No generation, sampler, offload, attention, or compile setting is changed.
- Inputs (unchanged, pinned):
  - Portrait: `library/blobs/sha256/bf/bf8cb83a227c0963c8c8c750f78db6d11b2d8804bd44f640ba7247f18fc5cb83`
    — 936x1664 RGB PNG, SHA-256 `bf8cb83a...18fc5cb83`.
  - Speech: `operator-input/fitness-001-first-video/speech-15s.wav`
    — mono 48 kHz 24-bit PCM, 720,000 frames = 15.0 s, SHA-256 `fb89c99e...1e336a8b8`.
- Inference: one H100 worker, `block_network=True`, offline Hugging Face env,
  `retries=0`, `max_containers=1`, `single_use_containers=True`. It invokes the
  official CLI once:
  `python -B -m kandinsky_s2v.cli generate --config ... --audio ... --image ... --out ... --device cuda`.

Official inference settings (verified by the worker probe before generation):

| Setting | Value |
|---|---|
| `attention.engine` | `flash_attention_3` |
| `offload.strategy` | `module` |
| `offload.vae_tiling` | `false` (default) |
| `compile.strategy` | `none` (default) |
| `generation.num_steps` / `guidance_weight` | 16 / 1.0 |
| `piflow` | enabled, `n_grid=5`, `num_policy_substeps=128`, `final_step_size_scale=0.5`, `shift=10.0`, `eps=1e-6` |
| `fps` / `latent_frames` | 25 fps / 32 (125 frames = 5.0 s per chunk) |
| `seed` | 5 |
| Prompts | Official `s2v_pro_distill.yaml` default prompt and negative prompt |

## Expected output and resolution trade-off

- Expected output: `512x768` MP4 (H.264/yuv420p from libx264 CRF 18, AAC 192 kb/s
  mono 48 kHz), 25 fps, 375 frames, 15.0 s, three 5.0 s chunks.
- Official SD resolution selection for the 9:16 portrait (936x1664): the allowed
  grid is `[(512,512),(768,512),(512,768)]`, so matching aspect is `(h,w)=(768,512)`.
  Cover-resize to 512x910 followed by center-crop to 512x768 removes **142 of 910
  scaled rows (~15.6% of vertical content)** and reduces pixels from 1,557,504 to
  393,216 (about 25.2% of source pixels). Output aspect is 2:3, not 9:16.
- Official HD config comparison (not run here): selects 768x1280 (983,040 pixels),
  removes ~6.2% of scaled height, requires VAE tiling (upstream documents faint
  tile seams) and an 80 GB GPU class (55 GiB peak per README). Its GPU-only time
  for 15 s is at least ~2,055 s (137 s per 1 s of video x 15) = **$2.45 at H100
  GPU list rate alone**, before CPU, RAM, load, and startup, so HD as configured
  cannot meet the $1–$2 target.
- Creative quality and whether the SD framing/crop is acceptable are
  **UNREVIEWED** until the operator inspects the actual MP4.

## Pinned model weights (staged once into a fresh Modal Volume)

Minimal set actually read by the official loaders: **27 files, 67,810,047,856
bytes = 63.153 GiB**. See `manifest.json` for exact repo, revision, path, size,
and SHA-256 of every file. Revisions are pinned; unneeded READMEs, duplicate
CLIP `.bin`/TF/Flax weights, unused HunyuanVideo encoders, and Qwen
`spk_dict.pt` (loaded only by the full talker path, not the Thinker) are excluded.

| Group | Repo @ revision | Files | Bytes |
|---|---|---:|---:|
| DiT | `kandinskylab/Kandinsky-S2V-1.0-Pro-distill@2af54f2c...` | 1 | 42,730,858,768 |
| VAE | `hunyuanvideo-community/HunyuanVideo@e8c2aaa6...` | 2 | 985,944,586 |
| CLIP text | `openai/clip-vit-large-patch14@32bd6428...` | 8 | 1,714,256,474 |
| Qwen2.5-Omni Thinker | `Qwen/Qwen2.5-Omni-7B@ae9e1690...` | 16 | 22,378,988,028 |

Staging downloads each file directly from the pinned Hugging Face revision URL,
enforces expected `Content-Length`/size and SHA-256, writes to `.part`, atomically
renames, commits the Volume, and records a receipt that the GPU worker verifies
before loading the official CLI.

Licensing notes for production review (not a blocker to this engineering test):
- Kandinsky code is MIT; the Pro Distill weights card states MIT.
- Qwen2.5-Omni-7B is Apache-2.0.
- `hunyuanvideo-community/HunyuanVideo` is an unofficial Diffusers conversion;
  the base `tencent/HunyuanVideo` carries the Tencent Hunyuan Community License
  with territorial/use restrictions.
- `openai/clip-vit-large-patch14` exposes no license metadata in its model card.

### Dependency advisory

The official `uv.lock` pins `av==18.1.0`. Its PyPI Linux wheel is now yanked with
the advisory: "Memory corruption (double free) when decoding audio with custom
channel layouts. Upgrade to 18.1.1." This experiment keeps the official frozen
lock unchanged and only encodes/decodes standard mono layouts (official mux uses
`layout="mono"`; structural validation decodes that standard mono stream). The
authorization must explicitly set `acknowledge_official_lock_av_18_1_0_yanked:
true`. If you prefer to avoid the yanked wheel, patch to `av==18.1.1` and
regenerate the plan/template before authorizing.

## Resource bounds, time, and cost

Rates observed from `https://modal.com/pricing` on 2026-12-20:
H100 SXM5 `$0.001192/s`, CPU `$0.0000131/physical-core/s`, memory
`$0.00000222/GiB/s`, network egress `$0.04/GiB` (1 TiB/month included),
Volumes `$0.09/GiB-month` with up to 1 TiB/month included.

| Phase | Resources (Modal side) | Hard limits | Expected wall time | Modeled max USD |
|---|---|---|---:|---:|
| Image build | 4 CPU, 8 GiB builder; `run_function` timeout 900 s, modeled at 3x function rate | 900 s builder timeout | 240–600 s | 0.189432 |
| Weight staging (CPU) | 2 CPU, 8 GiB; startup 180 s, timeout 1800 s, 30 s cleanup margin; network only for HF downloads | 1800 s function timeout; client wait up to 3600 s including build | 300–1200 s | 0.088360 |
| H100 worker | H100 SXM5, 4 CPU, 96 GiB RAM; startup 180 s, timeout 960 s, 30 s cleanup margin; network blocked | CLI 855 s, probe 45 s, validation 30 s, nvidia-smi 15 s | 700–850 s (622.5 s core benchmark + cold load/probe/validation) | 1.705298 |
| Output egress | ~few MiB MP4 transferred via Volume read | 0.05 GiB allowance | seconds | 0.002000 |
| Volume storage | ~63.2 GiB, only while the run exists; deleted after verified delivery | within 1 TiB/month included allowance | minutes | 0.000000 |
| **All-in modeled maximum** | | | **~1,500–2,700 s (25–45 min) end-to-end typical** | **1.985090** |

- Modeled maximum formula: `0.189432 + 0.0883596 + 1.7052984 + 0.002 = 1.98509`.
- Authorized ceiling is fixed at **`2.00`** and must be `>= 1.98509` and `<= 2.00`.
  The fresh template uses `2.00` plus `minimum_remaining_credits_usd: "17.99"`, so
  observed available credits must be at least `19.99`.
- Expected isolated-run cost: **~$1.15–$1.45** if the builder is billed at 1x
  function CPU+RAM rates and staging/GPU finish within expected times. The
  modeled maximum uses 3x builder allowance, all timeouts, and paid egress.
- Attempt 3's live metered cost was **$0.93631659** (see `cost-receipt.json`),
  below the modeled expected range and the `$2.00` authorized ceiling.
  Image-builder billing treatment and the included-volume allowance treatment
  were not separately isolated by the daily billing report; the app-level live
  total is authoritative for the run's compute and egress. Volume storage is
  billed separately, and both attempt-3 Volumes were deleted after verified
  delivery.
- Any future attempt 4 would require fresh explicit authorization and a new
  live balance observation within 12 hours showing enough credits to keep at
  least `$17.99` after the `$2.00` ceiling (at least `$19.99` available).

## Runtime safety gates

- `preflight` / `plan` are local-only: they re-hash inputs, verify the official
  config copy and exact four path substitutions, validate the 27-file weight
  inventory, and compare the authorization template to the plan fingerprint.
- Attempt 3 `run` requires Python UTF-8 mode (`-X utf8`) and verifies UTF-8
  stdout/stderr before importing Modal or creating any resource. On Windows,
  default `cp1252` stdout fails on Modal's `✓` progress glyph, as seen in
  preserved attempt 1. After authorization validation, the local controller
  discovers repository paths; remote workers import source-mounted
  `/root/experiment.py` and never reference local repository paths.
- `run` validates, before any Modal call:
  schema, `approved: true`, non-empty authorization ID/operator/evidence,
  matching plan fingerprint, workspace `nitish-70583`, environment `main`,
  `gpu: H100`, `attempts: 1`, `retries: 0`, all booleans true, ceiling in
  `[1.98509, 2.00]`, `minimum_remaining_credits_usd >= 17.99`, fresh credit
  observation with `available_credits_usd - gross_ceiling_usd >=
  minimum_remaining_credits_usd`, and expiry between 90 minutes (5400 s) and
  24 hours from run start.
- The attempt-3 run directory is fixed at
  `operator-input/kandinsky-s2v-pro-distill-15s-once-attempt-3`; creation is
  exclusive, so any second local attempt is refused. Attempt 1 and attempt 2
  fixed directories remain preserved. Inside the run, local claim files plus a
  fresh Modal Dict enforce one staging call and one GPU call (`retries=0`,
  `max_containers=1`, single-use containers). Every spawned call has a bounded
  client wait; on timeout/error it is cancelled with `terminate_containers=True`
  and no retry is attempted. A cancel RPC failure is logged as `cancel_error`
  without masking the original exception.
- The H100 worker checks `nvidia-smi` (H100, driver >= 580), torch
  `2.13.0+cu130`/CUDA 13, FA3 resolution and import, and all official config
  settings before running the CLI. It validates the output stream geometry,
  fps, frame count, codecs, pixel format, audio rate/channels, and durations,
  commits the MP4 to the result Volume, and returns its SHA-256/size.
- After the app exits, the local driver downloads `result.mp4` via
  `Volume.read_file` (no local `reload()`; that call is valid only inside a
  running Modal function and was removed after attempt 3), re-hashes it, writes
  `result.mp4` and `receipt.json` into the fixed run directory, then deletes the
  two newly created Volumes. On any failure, `failure.json` is written and both
  Volumes are retained for inspection; manual inspection/cleanup is required
  because no automatic retry is permitted. Attempt 3 hit the pre-fix local
  `reload()` error after GPU completion and was recovered as documented above.

## Exact commands

Local-only verification (no network, no Modal spend):

```powershell
python -B -X utf8 migration/kandinsky_s2v_pro_distill/experiment.py preflight
python -B -X utf8 migration/kandinsky_s2v_pro_distill/experiment.py plan
```

Attempt 3 has already been executed once. `authorization.template.json` is now
a fresh attempt-4 template (`approved: false`, all flags `false`) for a future
run only if the operator explicitly authorizes one after reviewing the delivered
MP4. To do so, copy `authorization.template.json` to
`operator-input/kandinsky-s2v-pro-distill-authorization-attempt-4.local.json`,
fill in `approved: true`, authorization ID, operator, approval evidence, a fresh
observed `available_credits_usd`/`balance_checked_at_utc`, an expiry 90 min–24 h
ahead, and set all nine permission/acknowledgment flags to `true`. Keep
`plan_fingerprint`, `workspace`, `modal_environment`, `gpu`, `attempts`,
`retries`, `gross_ceiling_usd: "2.00"`, and
`minimum_remaining_credits_usd: "17.99"` unchanged. Then execute once:

```powershell
python -B -X utf8 migration/kandinsky_s2v_pro_distill/experiment.py run --authorization operator-input/kandinsky-s2v-pro-distill-authorization-attempt-4.local.json
```

If any pinned file (`manifest.json`, `s2v_pro_distill.local.yaml`,
`experiment.py`, the official config copy, portrait, or audio) changes, the
plan fingerprint changes: regenerate `authorization.template.json` and re-run
preflight before authorizing.

## Attempt-3 conclusion and remaining follow-ups

Attempt 3 is complete and delivered:

- The official SD path ran end-to-end in **970.556 s** (16 min 10.6 s) from
  start to worker result, at a live metered app cost of **$0.93631659**
  (`$1.06368341` headroom under the `$2.00` ceiling). The Python 3.13 /
  CUDA 13 / FA3 image build, pinned weight staging, H100 probe, official CLI
  generation, structural validation, and Volume commit all succeeded live.
- Delivered MP4: 512x768, 25 fps, 375 frames, 15.0 s, H.264 yuv420p + AAC
  48 kHz mono, 3,619,144 bytes, SHA-256
  `b80ab8d26ff16d1f8d7b5336552c087e457641adba041a0d92a422c32c0bf686`;
  local path
  `operator-input/kandinsky-s2v-pro-distill-15s-once-attempt-3/result.mp4`.
- The GPU is terminated: app `ap-rzFg7aLlULv0hu6OX7Z788` is `stopped` with `0`
  tasks and no running containers. Both attempt-3 Volumes were deleted after
  verified delivery; preserved attempt-2 Volumes remain untouched.

Remaining items (not execution blockers):

1. **Creative quality is UNREVIEWED.** Operator must inspect the delivered MP4
   for the SD path's 512x768 output, ~15.6% vertical center-crop, motion/audio
   sync, identity consistency, and artifacts. Structural validity does not
   establish creative acceptability.
2. **No attempt 4 is authorized or needed for this one-test objective.**
   `authorization.template.json` is prepared as an unapproved attempt-4
   template tied to the post-run fingerprint; any further run requires fresh
   explicit operator authorization and a fresh credit observation (at least
   `$19.99` so `$2.00` leaves at least `$17.99`).
3. **Preserved attempt-2 Volumes** (`kandinsky-s2v-20261220-124701-0303066f-models`
   and `...-result`) remain on Modal for separate operator inspection/cleanup;
   they were not touched by attempt 3.

Feasibility summary:

- Measured live app cost for the official SD path was `$0.93631659` for this
  one-off 15 s run, confirming `$1–$2` is achievable on the SD path as
  configured. A future run would need fresh staging (`$0.088` modeled maximum)
  and H100 time (observed H100 cost here `$0.75341325`) plus memory/CPU/egress,
  which fits the same envelope.
- The official HD path at 768x1280 was not run and cannot meet `$1–$2` as
  configured: GPU time alone is at least ~`$2.45` per 15 s before CPU/RAM,
  startup, build, or staging, and it uses VAE tiling with documented seam risk.
- The remaining decision is therefore operator acceptance of the SD path's
  512x768 cropped output quality.
