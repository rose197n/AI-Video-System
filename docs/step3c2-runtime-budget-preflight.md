# Step 3C.2 — Runtime & budget preflight

**14 December 2026, Asia/Calcutta.** Authoritative starting point: [Step 3C.1](step3c1-modal-minimax-readiness.md). The working directory and Git root were verified as `C:\Users\ctrld\OneDrive\Documents\AI-Video-System`. No existing project file is changed.

## Decisions

| Gate | Decision | Actual basis |
| --- | --- | --- |
| Runtime specification | **FAIL — not fully reproducible yet** | Core Python/CUDA/Torch compatibility, wheel identities, loader routing, reference defaults and offload semantics were verified from metadata/source. A complete immutable inference image, dependency closure, host-driver match and exact peak resource use are not established. |
| Controller verification | **PASS — CPU mocks only** | **41 tests passed**. Independent deadline, server timeout request, try/finally cleanup, duplicate prevention, approval/asset/license rejection and credential handling exercised. No live adapter exists. |
| Budget feasibility | **FAIL for a reliably completed $3 first video** | $3 accommodates a calculated bounded six-minute attempt, not a demonstrated full cold-start/load/50-step/export cycle. A conditional **$10 diagnostic envelope** is calculated below; it is not authorized or a completion guarantee. |
| License eligibility | **FAIL / NO-GO** | Exact H3 license retains territorial restrictions. Modal residency controls do not establish eligibility of the complete proposed flow. No applicable written permission was supplied. |
| Execution readiness | **FAIL / NO-GO** | Runtime, license, assets, scoped billing integration and explicit budget authorization remain unresolved. |

These decisions do not rank production models or approve creative quality. Original BF16, one H200, 768×1344, 124 frames at 24 fps and 50 steps remain unchanged.

## 1. Changes isolated from locked production memory

Only these four files are new:

| File | Purpose |
| --- | --- |
| [controller.py](../preflight/step3c2/controller.py) | Standard-library, non-executing controller contract with synthetic-backend injection; inspection-only command-line entry point |
| [test_controller.py](../preflight/step3c2/test_controller.py) | Isolated CPU-only synthetic test suite |
| [runtime-spec.json](../preflight/step3c2/runtime-spec.json) | Explicit baseline, verified metadata pins, missing fields and closed readiness gates |
| This report | Evidence, decisions, commands, budget and blockers |

No Modal import, network client, container builder, subprocess inference call or live execution adapter is present in the controller. Its command line has **no execution option**. `--execute` is rejected. The synthetic backend lives only in the test module. Test authorization and asset approval strings are explicitly synthetic; they are never registered as production assets.

The JSON file deliberately uses `null` for the missing full-runtime image digest and operator assets, and `false` for every readiness gate. It is not an executable deployment specification or an approved lockfile.

## 2. Runtime blockers resolved through targeted evidence

### Torch-family compatibility: resolved at metadata level

The Step 3C.1 concern about different Torch/TorchAudio versions does **not** establish a dependency conflict. Official TorchAudio documentation says the 2.11 series uses PyTorch's stable ABI and supports PyTorch 2.11 and later. Exact package metadata confirms:

- `torch 2.15.0`: Python >=3.11; CPython 3.12 Linux x86_64 wheel exists.
- `torchaudio 2.11.1`: Python >=3.10; requires `torch>=2.11`.
- `torchvision 0.29.2`: Python >=3.10 except 3.14.1; requires `torch>=2.14.0`.

Thus **Linux Python 3.12 + Torch 2.15.0 + TorchAudio 2.11.1 + TorchVision 0.29.2** has documented core-version compatibility. This does not verify every SGLang dependency or a loaded model. [Official TorchAudio compatibility](https://docs.pytorch.org/audio/stable/installation.html), [Torch metadata](https://pypi.org/pypi/torch/2.15.0/json), [TorchAudio metadata](https://pypi.org/pypi/torchaudio/2.11.1/json), [TorchVision metadata](https://pypi.org/pypi/torchvision/0.29.2/json).

The pinned SGLang project explicitly chooses the **cu134** index on Linux. Its comments distinguish the default PyPI Torch build from that CUDA selection. Using plain PyPI resolution without respecting those indexes would not reproduce the intended environment. [Pinned dependency declarations and index routing](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/pyproject.toml).

### Exact core CUDA wheel identities — metadata only

The official CUDA 13.4 indexes advertise the following files and SHA-256 values. Only HTML/JSON metadata was fetched; **no wheels or model weights were downloaded**.

| Wheel | SHA-256 |
| --- | --- |
| `torch-2.15.0+cu134-cp312-cp312-manylinux_2_28_x86_64.whl` | `1c19ba829e928b6eed2f3d7d7013ce9c981328cc3f7910d7b8b362a617eb4bff` |
| `torchaudio-2.11.1+cu134-py3-none-manylinux_2_28_x86_64.whl` | `f9a07c6a362c9ff88643374ee3dc7fa225e8a4204ccae535d7f80dfc3aba05a0` |
| `torchvision-0.29.2+cu134-py3-none-manylinux_2_28_x86_64.whl` | `dcb34b1e60629f0d99a9f1cbce3abd61c519a52aad0483d6dfc16c0f551cf1e3` |

Sources: official [Torch cu134 index](https://download.pytorch.org/whl/cu134/torch/), [TorchAudio cu134 index](https://download.pytorch.org/whl/cu134/torchaudio/), [TorchVision cu134 index](https://download.pytorch.org/whl/cu134/torchvision/). Audio/vision wheels use generic Python 3 tags; the absence of a filename containing `cp312` is not evidence they are unavailable.

### Immutable base image: resolved; full inference image: unresolved

NVIDIA's public Docker Hub metadata identifies:

- Human-readable tag: `nvidia/cuda:13.4.1-cudnn-devel-ubuntu24.04`.
- Multi-architecture index digest: `sha256:4862208a2c62238d7b8dd26e525293d5fce4b35c4b3ae90407e75057d669346c`.
- **Linux amd64 image digest:** `sha256:5d37b5d88cacb6b3f8946d73fa2d69f0cb1746de947de0e221f0a12d9b1fe622`.
- Advertised amd64 compressed size: **5,056,440,306 bytes**.

The immutable base candidate is therefore:

`nvidia/cuda@sha256:5d37b5d88cacb6b3f8946d73fa2d69f0cb1746de947de0e221f0a12d9b1fe622`

[Official NVIDIA tag metadata](https://hub.docker.com/v2/repositories/nvidia/cuda/tags/13.4.1-cudnn-devel-ubuntu24.04). This metadata lookup did not pull container layers.

**That is a CUDA base, not a complete H3 runtime.** It does not fix a Python patch version, installed SGLang dependency closure, media tools or compiled kernels. Upstream's Dockerfile still contains mutable installation/build inputs. A public tag-name search for the exact selected SGLang commit returned no matching tag; this is not proof that no compatible prebuilt image exists. Current public nightly tags point to different source commits and were not silently substituted.

Full-runtime image digest remains **UNVERIFIED / null**. No build or image execution occurred. To close the runtime gate requires either an existing immutable image with verifiable source/dependency provenance matching the selected implementation, or a separately authorized environment build with a full dependency manifest and validation. A base digest plus a Git commit must not be called a complete reproducible container.

### Other exact source pins

Retained SGLang commit: **`37b34bee50ed714fae7cd419b68051ba65c4c335`**.

| Component | Exact declaration retained | Verification limit |
| --- | --- | --- |
| Python / OS / CUDA | Linux amd64; Python **3.12**; Ubuntu **24.04**; CUDA **13.4.1** | Python patch and full image contents unresolved; actual Modal host driver not inspected |
| Model libraries | Transformers **5.19.0**, Diffusers **0.37.0**, Tokenizers **0.23.2**, SentencePiece **0.2.1** | Source pins, not installed/tested together |
| Kernels | FlashInfer Python **0.7.7** cu13 extra; sglang-kernel **0.4.12**; sgl-fa3 **0.1.0.post1** | Full wheel/build/driver compatibility unverified |
| Media | av **16.1.0**, soundfile **0.13.1**, imageio **2.36.0**, imageio-ffmpeg **0.5.1** | Actual codec binary and output muxing unverified |
| Diffusion support | addict **2.4.0**, cache-dit **1.5.1**, cloudpickle **3.1.2**, OpenCV headless **4.10.0.84**, PyYAML **6.0.1**, scikit-image **0.25.2** | Presence of an optional accelerator dependency does not enable it |

[Source project metadata](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/pyproject.toml), [upstream Dockerfile](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/docker/Dockerfile). Unpinned transitive packages, system libraries, exact Python build and a complete resolved package manifest remain **UNVERIFIED**. No fabricated version list is supplied for them.

## 3. Checkpoint, loader, memory and offload

### Unchanged original checkpoint

- Repository: **MiniMaxAI/MiniMax-H3**.
- Revision: **`12253298adb81e36757eabebb81d2ba1c0cc70cc`**.
- Selection: root `LICENSE`, root `model_index.json` and `Ref2VA/**`.
- **83 files / 144,051,203,153 bytes / 134.158 GiB**. The complete immutable file manifest and LFS hashes remain in [Step 3C.1 Appendix A](step3c1-modal-minimax-readiness.md#appendix-a--original-selected-file-manifest).
- Original DiT and original BF16 text encoder; original video/audio VAEs. No INT8/FP8, pruning, replacement encoder, decoder substitution or acceleration adapter.

The loader expects the model **root**, then `--model-variant ref2va`; do not point it directly to `Ref2VA/` or select both partitions. Source supports the original component layout, including the video VAE at `Ref2VA/video_vae/source/model.safetensors`. End-to-end loading is still **UNVERIFIED** because downloading/loading weights is outside this step. [Pinned pipeline/weight selector](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/configs/pipeline_configs/minimax_h3.py).

### Resource assessment

| Resource | Retained request / estimate | What can be established without allocation |
| --- | --- | --- |
| GPU | **One H200**, nominal ~141 GB VRAM | BF16 CUDA execution is supported in principle; target-workload peak VRAM and India stock remain unverified |
| CPU | **8 physical cores**, 16 vCPU equivalent | Proposed request/limit, not a measured bottleneck |
| Host RAM | **256 GiB**, 262,144 MiB | Planning allocation; minimum and peak unverified |
| Managed model/staging allowance | **384 GiB** | Selected files alone occupy 134.158 GiB; loader/cache duplication can add materially |
| Scratch allowance | **256 GiB** | Proposed capacity requirement, not a verified available Sandbox disk |
| Persistent location | **UNRESOLVED** | US-resident Modal Volumes are not license-cleared for this flow |
| Full container footprint | **UNVERIFIED** | CUDA base compressed size is known; total installed image and extraction footprint are not |

The source describes approximately **61.73 GiB of DiT weights**. The original video VAE directory adds ~9.70 GiB and audio VAE ~0.56 GiB; text-encoder files add ~62.14 GiB on disk. File sizes are not peak allocations. Activations, attention workspace, reference preprocessing, stage overlap, caches and load-time copies require additional memory. A resident DiT with a layerwise-offloaded encoder is **plausible on H200**, but no matching peak-memory measurement certifies it.

A 256 GiB host can hold the nominal selected file payload once; this does not prove peak RAM fit when framework/loading copies are present. Do not rely on swap as a hidden fit mechanism. Sandbox's public create signature does not offer a verified scratch-capacity reservation matching the requested 256 GiB; capacity needs a future preflight check. These are unresolved runtime requirements, not reasons to lower precision/resolution/steps.

### Encoder offload: explicit source semantics verified

Keep `--layerwise-offload-components text_encoder` **explicitly set**, with `--performance-mode speed`. The pinned server arguments resolve an explicitly selected layerwise component as an explicit residency mode. Its high-memory placement policy respects that explicit mode; do not replace it with a non-explicit default or assume a generic `text_encoder_cpu_offload` toggle is equivalent.

Sources: [explicit residency resolution](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/runtime/server_args/server_args.py), [high-memory/offload policy](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/runtime/server_args/auto_tune.py).

This verifies the intended policy, not its actual GPU peak or timing. The DiT remains resident in this proposal. If it fails, stop and report; do not automatically stream the DiT or select a compressed checkpoint. Native VAE policy remains FP32 residency with FP16 video-decode autocast, as in Step 3C.1.

## 4. Exact first-test specification and missing operator inputs

| Parameter | Preserved value |
| --- | --- |
| Task / model | Original BF16 **Ref2VA**, pinned above |
| Target canvas | **768×1344** native, ~1 MP; output aspect **4:7** |
| Requested portrait target | `short_edge=768, aspect_ratio="9:16", duration_seconds=5`; source grid resolves the canvas above |
| Frames / fps / effective duration | **124 / 24 / 5.166667 seconds** |
| Schedule | **50 inference steps**, 51 sigma grid points |
| Seed / output count | **0 / 1** |
| Video/audio flow shift | **12.0 / 3.0** |
| Reference resize | **max**; only downsize references whose short edge exceeds 2048, then apply the native grid policy |
| Image/video reference noise timestep | **0.999**, native default |
| Audio reference noise timestep | **1.0**, native default |
| Guidance | Native single positive branch; no additional invented audio CFG setting |
| Precision / attention | Original BF16 transformer and encoder; native VAEs; **fa** |
| Topology / placement | 1 GPU, TP=1, Ulysses=1, Ring=1; explicit encoder layerwise offload |
| Disabled | Cache-DiT, Spectrum, Turbo/LoRA, approximate attention, torch compilation, CUDA graphs, synthetic warmups, automatic retries |

The noise defaults and resize behavior are now resolved from [native denoise constants](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/runtime/pipelines_core/stages/model_specific_stages/minimax_h3/denoise_loop.py), [default application](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/runtime/pipelines_core/stages/model_specific_stages/minimax_h3/stages/denoising.py), and [reference resize constants](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/runtime/pipelines_core/stages/model_specific_stages/minimax_h3/constants.py). A timestep of 1.0 keeps clean reference rows in this implementation; do not infer behavior from a generic “noise strength” label.

Still required from the operator:

1. **Character ID and immutable identity revision**, plus explicit approval evidence for the adult female character.
2. **Approved character/scene image**, preferably the agreed portrait composition, with managed asset ID, SHA-256, approval record and original file. If full-body consistency is to be evaluated, an explicitly approved full-body reference must also be selected.
3. **Approved voice reference**, 2–15 seconds, with asset ID, SHA-256, speaker/usage permission and approval evidence. Voice is **required for this requested test**, not silently optional.
4. **Exact dialogue**, language and intended delivery, sized for roughly five seconds; no text has been invented.
5. **Exact final prompt** including the agreed scene, outfit, composition, natural expressions and restrained movement, and ordered labels such as `<Picture 1>` / `<Audio 1>`. No automatic prompt rewrite.
6. After technical/license closure: a **one-attempt authorization bound to the exact plan fingerprint and gross ceiling**, plus applicable license evidence and storage path.

No image/audio generation or automatic approval was performed. The current production library remains empty. Speaker consistency, correct words, lip synchronization, natural expressions and identity preservation require explicit human review after an actual authorized output exists.

### Future command, retained as a non-running template

This Linux command is **not run-tested**. It assumes an already verified offline model subset and completed runtime. The unresolved placeholders must fail rather than trigger substitutions or downloads.

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
timeout --signal=TERM --kill-after=5s 270s \
sglang generate \
  --model-path /models/minimax-h3/12253298adb81e36757eabebb81d2ba1c0cc70cc \
  --revision 12253298adb81e36757eabebb81d2ba1c0cc70cc \
  --model-variant ref2va \
  --num-gpus 1 --tp-size 1 --ulysses-degree 1 --ring-degree 1 \
  --performance-mode speed --attention-backend fa \
  --layerwise-offload-components text_encoder \
  --enable-torch-compile false --enable-breakable-cuda-graph false \
  --warmup-mode off \
  --task ref2va \
  --prompt 'UNRESOLVED_EXACT_APPROVED_PROMPT_AND_DIALOGUE' \
  --conditions '[{"type":"image","uri":"file:///inputs/UNRESOLVED/character.png","role":"reference"},{"type":"audio","uri":"file:///inputs/UNRESOLVED/voice.wav","role":"reference"}]' \
  --target '{"short_edge":768,"aspect_ratio":"9:16","duration_seconds":5}' \
  --reference-resize-mode max \
  --imgvid-cond-noise-aug-for-inference 0.999 \
  --audio-cond-noise-aug-for-inference 1.0 \
  --seed 0 --num-inference-steps 50 \
  --flow-shift 12.0 --audio-flow-shift 3.0 --quality exact \
  --save-output --output-file-path /work/output/test.mp4
```

Source-level CLI references: [generate entry point](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/runtime/entrypoints/cli/generate.py), [sampling fields](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/configs/sample/minimax_h3.py). Parsing and the complete command still require validation in the resolved environment. No crop, upscale, frame interpolation, trimming or external lip-sync pass is included.

## 5. Non-executing controller and its guarantees

### Implemented local behavior

The controller validates explicit authorization, one allowed attempt, plan fingerprint, cost arithmetic, unchanged baseline, license/storage/runtime gates and approved image/voice hashes **before** any backend call.

A plan fingerprint includes semantic configuration, prompt/dialogue, selected asset IDs/hashes/approval evidence, runtime digest, budget and timeouts. Absolute asset source paths are excluded. An authorization is bound to that fingerprint; changing inputs invalidates it.

An exclusive `O_CREAT|O_EXCL` marker consumes each authorization before resource creation. It is flushed and fsynced, and never deleted for retry. A partial/interrupted marker also blocks reuse. The key is a hash of the authorization ID; the marker holds only a plan hash and consumed state. Duplicate rejection is tested across controller instances, concurrent threads and separate Python executions.

For a valid **synthetic** attempt:

1. Start an independent `threading.Timer` deadline **before create**; it cancels the active async workflow even if backend execution never finishes.
2. Pass the server-side **360-second** lifetime request, one H200, India region, fixed CPU/RAM request/limits to the backend.
3. Pass a **270-second command timeout**; run exactly once. Export successful output within the controller's **330-second** working deadline.
4. In `finally`, immediately request termination after success, failure, cancellation, timeout or export failure.
5. Query scoped resource status and scoped settled billing after the termination request. Each cleanup/status/billing call has its own **five-second** bound. No generation or allocation retry occurs.
6. Report termination as confirmed only after observing `TERMINATED`. Preserve `UNCONFIRMED`, `RUNNING`, `UNKNOWN`, `PENDING` or `OVER_BUDGET` accurately; do not equate missing billing with zero cost.

Backend creation is keyed before allocation so that cleanup can target the attempt when a creation response is lost. This behavior is exercised by mocks, not established for a real Modal adapter.

### Limits that remain explicit

- **Try/finally guarantees a cleanup path is attempted in normal Python control flow. It cannot guarantee successful remote termination.** Process death, host/network failure, blocked native calls and provider behavior can defeat timely confirmation.
- The independent timer can request async cancellation; backends must remain cancellation-cooperative and bound their RPCs. It cannot forcibly recover a blocked OS process.
- There is **no live adapter**. Resource association after ambiguous creation, SDK RPC timeouts, preemption/crash behavior, cancellation, file export and billing settlement have not been live-tested.
- A real adapter would need `Sandbox.create(timeout=360,...)`, scoped attempt identifiers, `terminate()`, a terminal-status observation and settled attempt-level billing evidence. Do not use aggregate workspace billing as a verified per-attempt cost.
- Modal Function crash rescheduling is distinct from ordinary input retries. The proposed resource remains a nonpersistent Sandbox, with no controller recreation, deployment, schedule or snapshot; platform-internal behavior is not certified. [Modal retries](https://modal.com/docs/guide/retries), [Sandbox API](https://modal.com/docs/sdk/py/latest/Sandbox).
- Local exclusive-file duplicate protection applies to one local filesystem. It is not a distributed lock across separate OneDrive replicas. Future execution should use a single local ledger outside synced replicas; nothing in OneDrive was changed.
- Approval evidence supplied to this offline contract is not cryptographically verified human identity. The operator must establish genuine evidence; synthetic test approvals cannot authorize live activity.
- The controller uses fixed error codes, never remote exception text, prompt logs or environment values. This reduces credential exposure but does not certify a future SDK, subprocess or remote service.
- CPU-only preparation is costed below but has no cloud preparation adapter here. Its separate timeout/cost accounting must also be established before any authorization.

## 6. Budget assessment

### Current account assumptions

Operator-supplied available credits: **$30**. Paid spend limit: **$0**, unchanged. Proposed first-test authorization: **$3 gross**, **not granted**. Prior Step 3C.1 read-only account evidence reported $0 billed/metered cost; no authenticated account call or compute allocation was needed in this step.

Rates use the account-specific values verified in Step 3C.1. Current public pricing and resource/budget semantics were checked. Do not confuse Function and Sandbox rates:

| Resource | Base rate used |
| --- | ---: |
| H200 GPU | $4.99 / hour |
| Sandbox physical CPU | $0.1419 / core-hour |
| Sandbox RAM | $0.024 / GiB-hour |
| Function CPU, for CPU-only preparation scenario | $0.0473 / core-hour |
| Function RAM, for CPU-only preparation scenario | $0.008 / GiB-hour |
| India narrow-region multiplier | **1.75×** on compute |
| Modal Volume storage, price illustration only | $0.09 / GiB-month |
| Egress, before included allowances | $0.04 / GiB |

Sources: [Modal public pricing](https://modal.com/pricing), [Sandbox charging/resource limits](https://modal.com/docs/guide/sandbox-resources), [region multiplier](https://modal.com/docs/guide/region-selection). Credit and allowance availability are not execution authorization.

For 1×H200, 8 physical CPU, 256 GiB RAM:

`(4.99 + 8 × 0.1419 + 256 × 0.024) × 1.75 = $21.4711/hour`.

The proposed fixed request/limit tuples prevent intentional CPU/RAM bursting in the cost model. The $3 plan is rejected by the mock controller if the server lifetime is increased to ten minutes or its quoted rate is artificially lowered.

### $3: feasible bounded attempt, unsupported completed-output claim

| Item | Assumption | Gross USD |
| --- | --- | ---: |
| CPU preparation | 4 Function CPU, 32 GiB, India, 20 minutes | 0.25970 |
| All GPU-container stages | H200 Sandbox profile, **360 s total** | 2.14711 |
| Storage/transfer allowance | Assumed small, short-lived, no verified compliant provider quote | 0.10000 |
| Remaining reserve | Unmeasured build/startup/termination/fees | 0.49319 |
| **Total** | **One attempt** | **3.00000** |

The GPU lifetime must cover initialization, weight loading, reference encoding, 50-step inference, decode, output export and termination. The command limit includes loading; it is not 270 seconds of denoising after an unlimited load.

Even spending the entire reserve, $3 minus the preparation/storage allowances buys only **442.69 seconds** of this GPU profile. No exact one-H200 original-BF16 Ref2VA benchmark demonstrates the complete cold path inside either limit. Therefore **FAIL for confidently preparing a completed first test under $3**. This does not prove every run would exceed $3; it means the evidence cannot support that promise.

The 20-minute CPU preparation allowance is also unverified. Moving 144.051 GB in 1,200 seconds requires ~120 MB/s sustained transfer before hashing/build work. At 100 MB/s transfer alone is ~24 minutes; at 50 MB/s ~48 minutes. These are arithmetic scenarios, not measured download rates. A complete environment build has no measured duration or billable quote.

### Conditional alternative: $10 gross diagnostic authorization

If licensing, environment and assets are first cleared, **$10 gross for one bounded diagnostic attempt** is a more defensible envelope to propose. It preserves model quality and increases time, not retries:

| Item | Explicit alternative scenario | Gross USD |
| --- | --- | ---: |
| CPU preparation/environment allowance | Same 4 CPU/32 GiB Function profile, **80 minutes** | 1.03880 |
| H200 Sandbox | Same GPU/CPU/RAM/region, **20 minutes total** | 7.15704 (rounded upward) |
| Storage and transfer | Conditional allowance requiring compliant-provider validation | 0.25000 |
| Reserve | Remaining allowance | 1.55416 |
| **Total proposed alternative** | **One attempt, no retries** | **10.00000** |

Suggested alternative time limits, **not enabled**: server lifetime **1,200 s**, independent controller working deadline **1,170 s**, command limit **1,080 s**, TERM/KILL grace five seconds; output export and cleanup must fit the remaining time. No model or sampling change.

Evidence for choosing a longer envelope is limited: Step 3C.1 cites a publisher's original-BF16 50-step consumer-GPU T2VA example taking about **1,008.6 seconds**, with offload and a different shape/task. That is **not a prediction for H200 Ref2VA**. It shows why a sub-five-minute compute window is not a justified baseline assumption. Twenty minutes is a deliberate diagnostic cap with loading/export allowance, not a published H200 benchmark. [Publisher benchmark context](https://docs.sglang.io/cookbook/diffusion/MiniMax/MiniMax-H3).

$10 consumes up to one third of the reported $30 credit pool if covered by applicable credits. Neither $3 nor $10 is authorized. Actual build, storage, transfer, overhead, tax/fee applicability and runtime remain unknown, so the complete alternative budget is **conditional, not PASS**.

### Storage, failure and billing protection

134.158 GiB of selected files is about **$12.0742 per month** at $0.09/GiB-month before included storage allowances. The 384 GiB staging allowance would be $34.56/month at that rate; a short test does not justify retaining it indefinitely. These Modal Volume figures are **price illustrations only**: the proposed H3 storage path is not license-cleared. No compliant external storage quote or egress path has been verified.

A failed load, OOM, timeout or unusable video still consumes preparation, storage and allocated resource time. The $3 failure scenario can consume the same $2.14711 compute allocation as a successful six-minute run. A second attempt is not included. No retry, format fallback, region fallback or changed sampler is permitted automatically.

A paid spend limit concerns net charges after credits; a gross workspace usage budget is a different control. Work covered by credits can still run with a $0 paid limit. Neither delayed usage accounting nor all possible charges are bounded by this Python logic. **No absolute zero-billing guarantee is made.** [Modal budget semantics](https://modal.com/docs/guide/budgets).

## 7. License eligibility — authoritative recheck, unresolved

The exact selected LICENSE was fetched as text and rehashed without fetching weights:

**SHA-256 `59b99642b95ea21630e311198ddbfffbfe05aadba0c2f5d884cbdf4efcc90f44`**, unchanged from Step 3C.1. [Pinned original license](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/12253298adb81e36757eabebb81d2ba1c0cc70cc/LICENSE).

Its excluded territories remain the **EU, UK, Republic of Korea and US**. India is outside that excluded list; the license grant remains territorial, and the Works/Outputs restrictions affect international use and distribution. No project-specific written permission removing these restrictions was supplied or found among the available project evidence.

Modal's authoritative residency documentation offers region pinning and bring-your-own-storage controls. It also states that durable Modal storage/images and application logs use US paths; Sandbox lifecycle control uses the US even when its data plane is regional. Those controls describe platform behavior, not MiniMax's interpretation or permission for this complete flow. [Modal residency documentation](https://modal.com/docs/guide/data-residency).

A fully reviewed regional-storage/log/output plan and any necessary applicable written permission are still missing. No claim is made that every possible Modal arrangement is prohibited; **this project's proposed complete path is not established as eligible**. A base-image digest, an authenticated account or a future successful inference would not resolve that.

**License gate remains FAIL / NO-GO.** MiniMax execution stays blocked. **LongCat Avatar 1.6 remains the independent alternative** already documented in [Step 3B.2](../step3b2-model-validation-preparation.md), not an automatically selected replacement or an authorization to generate.

## 8. Actual CPU-only verification

From the verified project root, the exact test command was:

```powershell
& 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe' -B -m unittest discover -s preflight/step3c2 -p test_controller.py -v
```

**Actual final result: `Ran 41 tests in 2.490s — OK`, exit code 0.** All fixtures and claim files were in isolated temporary directories. No GPU, network backend, model component or production import was involved.

| Required verification | Actual coverage/result |
| --- | --- |
| Timeout handling | Hung run, hung creation, hung export; independent timer cancels workflow; cleanup observed — PASS |
| Failure cleanup | Exception, nonzero result, creation-response failure, export failure — PASS |
| Successful cleanup | Export then immediate termination, then status/billing; server timeout and exact resources asserted — PASS |
| Duplicate prevention | Separate controller instances, concurrent exclusive claims, partial claim and separate Python execution — PASS |
| Missing asset rejection | Missing image, missing voice, modified hash, missing approvals/dialogue — PASS |
| Budget authorization rejection | Unapproved/insufficient authorization, plan mismatch, multiple attempts, NaN budget, insufficient duration budget, underquoted rate — PASS |
| Unresolved license rejection | License false and storage-compliance false — PASS |
| Credential protection | Controller environment access poisoned during lifecycle; backend exception sentinel absent from persisted journal/result — PASS |
| Additional controls | Runtime/digest rejection, baseline change rejection, live backend disabled, pending/failed/over-budget billing, hung/failed cleanup — PASS |

The initial 38-test run exposed a **test-harness** failure: its environment-access guard also blocked the standard library reading `PYTHONASYNCIODEBUG` while constructing the event loop. The guard was moved inside the already-created loop so it still rejects controller environment reads. After that correction and additional specification tests, all 41 passed. No locked production code was changed to fix a test.

Inspection-only command:

```powershell
& 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe' -B preflight/step3c2/controller.py
```

Actual inspection result: **NON_EXECUTING**, **live_adapter=false**, **NO-GO**, every readiness gate false, **resources_created=0**; exit code 0 means the inspection ran, not that execution is approved. `--execute` is rejected with exit code 2 in a synthetic test.

These checks validate local control flow and rejection behavior. They do not validate Modal remote shutdown, settled live billing, actual inference compatibility, facial consistency, voice fidelity, lip synchronization, natural movement or finished-video quality.

### Preservation and artifact checks

Actual before/after verification matched **SHA-256, byte size and modification time for all 49 pre-existing non-Git files**. No existing file was removed. Exactly the four files listed in Section 1 were added; no runtime cache or test output was added to the project.

SQLite was opened with `mode=ro&immutable=1`: **0 production records and 0 managed media files**. The unchanged database SHA-256 is `d02af1c627d20961d0453940aaac722a8b31c4c977215e088e4864daaedd1e1f`. No locked implementation module or production initializer was imported. Python syntax checks, JSON parsing, local document links, Markdown fence balance and exact Decimal budget sums passed.

## 9. Remaining blockers and stopping point

| Blocker | Required next evidence |
| --- | --- |
| Full immutable runtime | Complete resolved dependency/system manifest and matching final image digest; exact Python patch and driver compatibility |
| Hardware fit | Matching original-BF16 Ref2VA measurement or a separately authorized diagnostic once other gates pass; disk capacity and peak RAM/VRAM confirmed |
| License/storage | Applicable permission where required and an eligible end-to-end storage/log/data/output path |
| Creative assets | Approved image, mandatory voice, character/revision, exact dialogue/prompt and checksums |
| Budget | One explicit authorization after the full plan is reviewable; $3 lacks completed-output evidence; $10 is only a conditional alternative |
| Live controller integration | Separate future implementation/validation of bounded SDK calls, ambiguous creation reconciliation, export, terminal resource status and scoped settled billing |

**Recommended next action:** settle H3 eligibility and the complete runtime artifact before requesting any execution authorization. Supply the missing approved character/voice assets and exact instructions. If those gates can be closed, review the $10 diagnostic envelope as an alternative to the unsupported $3 completed-video expectation. If H3 licensing remains unresolved, retain NO-GO and evaluate the already identified independent LongCat alternative in a separate authorized step.

No model precision, output resolution or sampling quality was reduced. No weights, wheels or container layers were downloaded; no container was built; no Modal compute was allocated; no deployment, paid API call, generation or expenditure occurred. No credentials or production records were read into the controller or modified. This step stops at offline preparation and synthetic verification.

