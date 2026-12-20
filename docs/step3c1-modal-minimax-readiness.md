# Step 3C.1 — Modal & MiniMax H3 technical readiness

Evidence checked: **14 December 2026 (Asia/Calcutta)**. Project and Git root verified as `C:\Users\ctrld\OneDrive\Documents\AI-Video-System` before changes. This report is the only authorized new project file. It does not authorize execution.

## Decisions

| Gate | Decision | Basis |
| --- | --- | --- |
| Modal authentication | **PASS** | Installed SDK 1.7.0 successfully read the authenticated workspace, billing rates/summary, applications and environment list without allocating compute. |
| Single-GPU feasibility | **CONDITIONAL — exact baseline UNVERIFIED** | Framework evidence demonstrates single-GPU H3 execution with offload; independent Ref2VA evidence identifies pruned INT8 on individual GPUs. Original BF16 Ref2VA at the proposed shape on one H200 has not been demonstrated here. |
| Configuration readiness | **NO-GO for lock** | Exact candidate source/checkpoint pins are identified, but dependency resolution, container digest, single-GPU memory fit and shutdown behavior remain unverified. Required creative assets are missing. |
| License eligibility | **NO-GO for the proposed Modal workflow** | India is not an excluded territory, but the pinned license restricts Works and Outputs territorially. Modal's documented US storage/logging paths remain unresolved; international distribution also has restrictions. |
| Execution readiness | **NO-GO** | License, environment, assets and budget controls are unresolved. No authorization for the proposed $3 attempt has been supplied. |

MiniMax H3 remains a technical evaluation candidate. LongCat Avatar 1.6 remains the independent alternative identified in the [existing Step 3B.2 report](../step3b2-model-validation-preparation.md); neither is locked for production. Successful authentication is not model-license permission.

## 1. What was actually verified

### Local and account evidence

| Check | Actual result | Evidence level / limit |
| --- | --- | --- |
| Local Python | 3.14.7, `C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe` | Local inspection |
| Modal installation | SDK **1.7.0** in that interpreter's site-packages | Package metadata and import |
| Authenticated workspace | Workspace hydration succeeded; name existence checked without publishing its value | Read-only authenticated API |
| December 2026 billing summary | Metered cost **$0.00000000**; billed cost **$0.00000000** | Read-only account API at inspection time; not a future billing guarantee |
| Applications | **0** returned; **0** running tasks in application listing | Snapshot, not proof of every possible resource type |
| Environments | CLI returned **1** environment | Read-only authenticated CLI; no environment names reproduced |
| Current rates | GPU, Function CPU/RAM, Sandbox CPU/RAM, storage and egress rates retrieved | Account API; exact values used below |
| Starter activation; $30 monthly credits; paid spend limit $0 | Accepted as the operator's current verified state | Credit balance and spend-limit setting were **not independently retrieved** by these SDK calls |
| GPU inventory, per-region availability, account-specific GPU quota | **UNVERIFIED** | Pricing catalogue is not a live capacity reservation or permission test |

The current account activation supersedes the historical payment-access blocker in [Step 3B.1](step3b1-minimax-configuration.md). The licensing findings in that report remain applicable.

Read-only operations used were `Workspace.from_context().hydrate()`, `workspace.billing.rates()`, `workspace.billing.summary(cycle="2026-12")`, `python -B -m modal app list --json`, and `python -B -m modal environment list --json`. Only sanitized summaries and rate numbers were retained in research output. No credential file, token value or authentication environment value was printed, copied or modified. No token-reset/authentication command was run. `modal` was not on this shell's PATH; the installed interpreter's `-m modal` entry point worked.

A Python 3.14 annotation-introspection attempt on `Sandbox.create` failed with `TypeError: 'staticmethod' object is not subscriptable`; reading the installed SDK source supplied its signature instead. Workspace/CLI reads succeeded. This is an additional local compatibility observation, not evidence that Sandbox creation works or fails. Linux Python 3.12 is the provisional inference environment; it has not been built.

### Account capabilities without compute

Modal publicly lists H200, H100, RTX PRO 6000, A100 80 GB, L40S and other GPUs. Starter advertises 250 containers, 10-GPU concurrency, region selection and $30/month credits. These are plan/catalogue statements, not measured limits for this workspace. No allocation was attempted to establish capacity. [Modal pricing and Starter plan](https://modal.com/pricing).

Relevant physical VRAM classes are H200 ~141 GB, H100 80 GB, RTX PRO 6000 96 GB, A100 80 GB and L40S 48 GB. Region-specific stock and the combination of GPU, 8 physical CPU cores and 256 GiB RAM remain **UNVERIFIED**. Resource requests are not a guarantee of scheduling. [GPU guide](https://modal.com/docs/guide/gpu), [CPU/RAM configuration](https://modal.com/docs/guide/resources).

## 2. Checkpoint comparison and complete model footprint

### Immutable identifiers

**Original baseline:** [MiniMaxAI/MiniMax-H3](https://huggingface.co/MiniMaxAI/MiniMax-H3/tree/12253298adb81e36757eabebb81d2ba1c0cc70cc), revision **`12253298adb81e36757eabebb81d2ba1c0cc70cc`**. Select `Ref2VA/**`, root `LICENSE` and root `model_index.json`: **83 files, 144,051,203,153 bytes (134.158 GiB)**. Exclude FL2VA and duplicate unrelated root components. Public repository metadata, sizes and LFS SHA-256 identifiers were read; **no weight bytes were downloaded**.

**Converted alternatives:** [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3/tree/4b53a35191437de05370da548e59aeabe2a5a09a), revision **`4b53a35191437de05370da548e59aeabe2a5a09a`**. All four alternatives below use `diffusion_models/` paths in that revision. The W6A8 option published there is explicitly **pruned W6A8**, not an unpruned original.

| Configuration | Exact DiT file / source | DiT binary bytes | Complete comparison payload* | What is changed |
| --- | --- | ---: | ---: | --- |
| **Original BF16 — provisional baseline** | Original `Ref2VA/transformer/`, 13 BF16 shards and index | ~66.280 GB | **144,051,203,153 B / 134.158 GiB; 83 files** | Original architecture/weights; no DiT compression |
| INT8 ConvRot, full | `minimax_h3_ref2va_int8_convrot.safetensors` | 34,038,894,550 | **111,809,573,444 B / 104.131 GiB; 70 files** | Quantized full build |
| Pruned BF16 | `minimax_h3_ref2va_pruned_bf16.safetensors` | 40,225,724,176 | **117,996,403,070 B / 109.893 GiB; 70 files** | Pruned/rewritten representation; BF16 does not mean original architecture |
| Pruned FP8 scaled | `minimax_h3_ref2va_pruned_fp8_scaled.safetensors` | 20,958,205,608 | **98,728,884,502 B / 91.948 GiB; 70 files** | Pruning plus FP8 scaling/quantization |
| Pruned W6A8 | `minimax_h3_ref2va_pruned_w6a8.safetensors` | 15,983,746,636 | **93,754,425,530 B / 87.316 GiB; 70 files** | Pruning plus lower-bit weights/activation path |

*For an honest DiT comparison, the alternative totals retain exactly **69 original auxiliary/configuration files totaling 77,770,678,894 bytes**: original selection minus all 13 original DiT shards and their index, retaining `Ref2VA/transformer/config.json`. Add one converted DiT. This is a complete **planned model-file payload**, not a verified cross-format loadable installation. In particular, W6A8 use through a native SGLang weight override is **UNVERIFIED**. Framework, tokenizer package caches, container layers and scratch space are additional. These totals do not establish VRAM or minimum host RAM.

Original components include the ~66.727 GB text-encoder directory, ~10.416 GB video-VAE directory and ~0.605 GB audio-VAE directory. Comparing only the DiT's advertised “16/21/34/40 GB” with a GPU's VRAM hides significant auxiliary weights, load-time copies and activations.

### Converted DiT checksums

These are repository LFS SHA-256 metadata, not locally verified downloaded files.

| File under `diffusion_models/` | SHA-256 |
| --- | --- |
| `minimax_h3_ref2va_int8_convrot.safetensors` | `9eef934046a0671bc8a5daf87100705e1478419c574cfde70c50fbe6885f76a9` |
| `minimax_h3_ref2va_pruned_bf16.safetensors` | `37c0da793e20ca735272ec2be655f08a2e10f97a3ec8fdfb40f5b39a736ed6fe` |
| `minimax_h3_ref2va_pruned_fp8_scaled.safetensors` | `f86f2f79ebd2d76eb8eeb46091e83982e6ff51d255747e7b16e92834b392b8e9` |
| `minimax_h3_ref2va_pruned_w6a8.safetensors` | `ece96bbbce76670ec782de84acc888fd9d9b210bd2ab97c1957b39896734f9f1` |

### A distinct, smaller ComfyUI component bundle

A compatible ComfyUI investigation would use the converted DiT with the following three binaries from the **same converted revision**, plus the pinned runtime's required metadata/tokenizer resources:

| Auxiliary binary | Bytes | SHA-256 |
| --- | ---: | --- |
| `text_encoders/qwen3vl_32b_minimax_h3_bf16.safetensors` | 51,506,295,256 | `600d567f6a9629c8574e8e7041b199bdd9c59a986afa7906910a81919610607d` |
| `vae/minimax_h3_video_vae_fp16.safetensors` | 5,207,808,496 | `7c1f131492e7eddacaac9069a61b81bdd39de5cc96561e677c5eab1cdce5e522` |
| `vae/minimax_h3_audio_vae_fp32.safetensors` | 605,254,808 | `8e505d95dd1561d47abd43d4238fd40d9bb1ae9e147ed0a4cba778d76ae4db48` |

Auxiliary binary subtotal **57,319,358,560 B**; add the selected DiT to obtain its four-binary subtotal. This is **not the original auxiliary bundle**: the encoder representation and video-VAE precision differ. The complete runtime cache footprint is **UNVERIFIED**, so this subtotal must not be presented as a complete installed environment. Community NVFP4/INT8 text encoders or INT8 VAEs reduce it further but introduce additional changes. None is silently selected for the original-quality baseline. [Pinned converted model card](https://huggingface.co/Comfy-Org/MiniMax-H3/blob/4b53a35191437de05370da548e59aeabe2a5a09a/README.md).

## 3. Single-GPU execution evidence and quality limits

| Configuration | Compatible implementation evidence | Single-GPU evidence and memory limit | Provisional Modal hardware / host RAM |
| --- | --- | --- | --- |
| Original BF16 | Native SGLang H3 loader and explicit Ref2VA variant | Framework publishes BF16+offload single-GPU H3 results, but the cited consumer runs use FL2VA/T2VA. Exact 768×1344 Ref2VA peak memory/time on one H200: **UNVERIFIED** | **1×H200**, 8 physical CPU, **256 GiB RAM planning allocation**. Minimum VRAM/RAM **UNVERIFIED** |
| Full INT8 ConvRot | SGLang ConvRot weight override and ComfyUI native loading | INT8 framework benchmarks exist; strongest independently identified Ref2VA benchmark uses **pruned** INT8, not this full build. Exact full-INT8 Ref2VA minimum/runtime **UNVERIFIED** | 1×RTX PRO 6000 96 GB or H100 80 GB; 256 GiB RAM estimate, fit unverified |
| Pruned BF16 | SGLang/ComfyUI pruned-format support | File existence/loader support verified; matching independent single-GPU baseline with complete settings **not established** | 1×RTX PRO 6000 or H100; 256 GiB RAM estimate |
| Pruned FP8 | SGLang self-describing FP8 override / ComfyUI | Independent 3090 run names this file but uses approximate accelerators and tiny output; not target-quality validation | 1×RTX PRO 6000 or H100; 256 GiB RAM estimate |
| Pruned W6A8 | ComfyUI documents W6A8, version 0.38.0+; exact pinned runtime environment untested | Matching independent original-Ref2VA, ~1 MP, 50-step single-GPU execution/quality evidence **UNVERIFIED** | 1×RTX PRO 6000 initially; 256 GiB RAM estimate. Smaller GPU not ruled out, not certified |

RAM allocations above intentionally leave loading/offload headroom. They are **estimates, not documented minimums**. A ~24 GB consumer demonstration does not establish that unchanged original auxiliaries, resident DiT, reference encoding and decoding all fit 24 GB. H200's additional VRAM reduces pressure; it does not prove the proposed workload fits.

**Framework measurements, not independent creator results:** SGLang reports one RTX 4090D 24 GB with BF16 and layerwise offload at 1344×768, 107 frames: 20-step T2VA ~405.6 seconds and 50-step ~1008.6 seconds, ~18 GB GPU peak. Its single RTX 5090 physical-desktop FL2VA run is 480p, 124 frames, 20 steps, ~112.1 seconds with a host-memory cap near 60 GB and swap pressure. These are different tasks/shapes; do not use them as Ref2VA H200 timings. [SGLang benchmark cookbook](https://docs.sglang.io/cookbook/diffusion/MiniMax/MiniMax-H3).

**Independent, self-reported Ref2VA evidence:** a creator explicitly identifies `minimax_h3_ref2va_pruned_int8_convrot.safetensors`, five seconds, ~1 MP: local 3090 14m36s; RunPod 3090 16m05s; 4090 6m47s; 5090 4m59s; RTX PRO 6000 96 GB **3m36s**. Exact revision, all auxiliary precisions, sampler/steps, host RAM and a fully reproducible environment are absent. This supports feasibility of that **additional pruned INT8 option**, not parity with full BF16 or any of the other formats. [Independent RunPod benchmark](https://www.reddit.com/r/comfyui/comments/1vlgh88/minimax_h3_runpod_gpu_benchmark/).

Another creator names pruned FP8 and pruned INT8 on RTX 3090/32 GB RAM, but uses a two-second ~0.3 MP run, 17 steps, Sage/Spectrum and custom-node differences; no usable output comparison is supplied. Their timings cannot establish the requested quality baseline. [Independent FP8/INT8 post](https://www.reddit.com/r/StableDiffusion/comments/1vgfnvo/rtx_3090_minimax_h3_speed_comparison_fp8_scaled/). The [torenyx execution lab](https://github.com/torenyx/minimax-h3-inference-lab/blob/main/benchmarks/README.md) includes changed schedules/multi-GPU work; it is not a measurement of this original, single-GPU, 50-step test.

**Quality trade-offs:** quantization changes numerical computation; pruning changes the stored/executed representation. FP8/W6A8 and ConvRot may affect detail, reference fidelity or stability, but the size or direction of any creative loss here is **UNVERIFIED**. BF16 pruned is not automatically equivalent to unpruned BF16. Different attention kernels, encoders, VAEs, LoRAs and sampling schedules confound comparisons. No controlled independent evidence found establishes creative equivalence among all five. ComfyUI documents pruned formats, ConvRot/backend limitations and decoder alternatives; its defaults/recommendations are implementation guidance, not our human approval. [ComfyUI H3 guide](https://docs.comfy.org/tutorials/video/minimax/minimax-h3).

**Provisional selection:** original BF16 first, with original encoder and VAEs, one H200 and encoder offload. Do not lower precision, prune, add Turbo/distillation, substitute a decoder or lower resolution automatically when memory or time runs out. A compressed candidate needs its own separately approved comparison.

## 4. Pinned inference implementation and environment gaps

Primary source candidate: **SGLang Diffusion**, [repository at commit `37b34bee50ed714fae7cd419b68051ba65c4c335`](https://github.com/sgl-project/sglang/tree/37b34bee50ed714fae7cd419b68051ba65c4c335). This is a fresh source inspection, not the older benchmark-associated commit selected in Step 3B.1. Old benchmark timings and old dependency pins must not be attributed to this new commit.

Compatible converted-format alternative: [ComfyUI commit `893424f101fb7ad328aa286b6ac5a57630a5fd5b`](https://github.com/Comfy-Org/ComfyUI/tree/893424f101fb7ad328aa286b6ac5a57630a5fd5b), **not selected as the first execution path**. No earlier LTX/ComfyUI workflows were imported or reused.

### Exact declared dependencies versus a resolved environment

| Layer | Inspected declaration / provisional choice | Status |
| --- | --- | --- |
| OS / Python | Ubuntu 24.04; Linux x86_64 Python **3.12** | Upstream Docker defaults; no local/container install |
| CUDA | Docker default **13.4.1**, cuDNN-devel base; CUDA 13.0.3 also has explicit build branches | Host driver, exact cuDNN and immutable base digest **UNVERIFIED** |
| Torch family | `torch==2.15.0`, `torchaudio==2.11.1`, `torchvision==0.29.2` | Exact upstream declarations; compatibility of this combination **UNVERIFIED** |
| Model stack | `transformers==5.19.0`, `diffusers==0.37.0`, `tokenizers==0.23.2`, `sentencepiece==0.2.1` | Declared, not installed |
| Kernels | `flashinfer_python[cu13]==0.7.7`, `sglang-kernel==0.4.12`, `sgl-fa3==0.1.0.post1` on Linux x86_64 | Architecture/wheel availability and driver compatibility **UNVERIFIED** |
| Media | `av==16.1.0`, `soundfile==0.13.1`, `imageio==2.36.0`, `imageio-ffmpeg==0.5.1` | Encoder binary/build **UNVERIFIED** |
| Additional diffusion pins | `addict==2.4.0`, `cache-dit==1.5.1`, `cloudpickle==3.1.2`, `opencv-python-headless==4.10.0.84`, `PyYAML==6.0.1`, `scikit-image==0.25.2` | Cache-DiT installed by extra does not mean enabled |
| Full closure | Includes unpinned/ranged requirements and mutable Docker UV default | **UNVERIFIED**; no lockfile/image digest produced |

Sources: pinned [Python project metadata](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/pyproject.toml), [Dockerfile](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/docker/Dockerfile). These are source facts, not an instruction to force-install an incompatible wheel set. Resolve and validate the complete environment before any execution approval. No dependency installation/build occurred.

Native loader configuration: use the model **root** plus `--model-variant ref2va`, not the `Ref2VA/` subdirectory as an assumed generic Diffusers root. Pin the downloaded subset to the revision; verify every weight SHA-256 before use. Do not select `fl2va+ref2va`, which would add another large transformer.

The pinned [pipeline configuration](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/configs/pipeline_configs/minimax_h3.py) uses BF16 DiT/text encoder and FP32 VAE residency, with FP16 video-decoding autocast. “Original BF16” describes the transformer baseline, not a demand to cast every component to BF16. Encoder layerwise offload is proposed; successful placement with this exact Ref2VA request remains **UNVERIFIED**.

## 5. Provisional first portrait test — not executable approval

### Required assets and instructions

| Requirement | Intended mapping | Current state |
| --- | --- | --- |
| Approved photorealistic adult female identity/scene image | Ordered `type=image, role=reference` input, immutable character/revision ID and checksum retained | **UNRESOLVED — not supplied** |
| Approved full-body reference, if body consistency is to be evaluated | Additional explicit image reference | **UNRESOLVED — not supplied**; do not invent body characteristics |
| Voice identity and usage rights | Approved audio reference, 2–15 seconds, explicit reference role | **UNRESOLVED — not supplied** |
| Exact scene, expression/movement instruction and spoken dialogue | Operator's exact prompt describing natural expression and restrained body movement; ordered reference labels | **UNRESOLVED — no final prompt/dialogue approved** |
| Human review decision | Local review after compute terminates; existing three-decision process | No generated output exists |
| Rights, technical format and hashes | Operator approval evidence plus preflight validation | **UNRESOLVED** |

Native reference support includes image/video/audio conditioning. Initial scope uses image plus optional approved voice reference only; no motion video, first/last-frame control, external lip-sync stage or generated asset substitution is selected. Joint generated speech does not guarantee verbatim dialogue, matching voice or exact phoneme synchronization. Ordinary appearance references must not be mislabeled as starting-frame guarantees.

### Exact provisional sampling choices

| Parameter | Choice / limitation |
| --- | --- |
| Task / checkpoint | Original `ref2va`, pinned revision above |
| Target | `{"short_edge":768,"aspect_ratio":"9:16","duration_seconds":5}` |
| Actual resolved geometry | **768×1344** (4:7), source-derived, not exact 9:16 |
| Temporal alignment | **124 frames at 24 fps = 5.166667 s**; five seconds requests 120 frames, rounded upward to `17n+5` |
| Seed / outputs | **0**, one output, one input request |
| Inference schedule | **50 DiT forwards / 51 sigma grid points**; base schedule, no distillation |
| Video / audio flow shift | **12.0 / 3.0** |
| Guidance | Video 1.0/fixed schema; retain source's audio guidance default and record its resolved value before execution |
| Engine quality | **`exact`** at the new pinned commit; not a media-quality guarantee |
| Attention / precision | `fa` backend; original BF16 transformer/encoder; native VAE precision policy above |
| Conditioning augmentation / resize | Retain native pinned defaults, record resolved values; exact effective values **UNVERIFIED** until request/environment preflight |
| Acceleration | No Spectrum, Cache-DiT, Turbo/LoRA, approximate attention, torch compile or CUDA-graph warmup |
| Offload / topology | Text encoder layerwise offload; one GPU, TP=1, Ulysses=1, Ring=1; exact fit **UNVERIFIED** |

The [spatial resolver](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/runtime/pipelines_core/stages/model_specific_stages/minimax_h3/resolved_plan.py) and [time alignment source](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/runtime/pipelines_core/stages/model_specific_stages/minimax_h3/time_request.py) establish these calculations. Do not silently crop, stretch, interpolate or trim to force 9:16/five seconds; any delivery transformation needs explicit recording and approval.

This is the highest documented suitable **native ~1 MP baseline**, not a claim that the model's maximum possible output dimension is 768. Hosted 2K output/upscaling is not part of this open-weight baseline.

The [sampling schema](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/configs/sample/minimax_h3.py) and [release checks](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/runtime/pipelines_core/stages/model_specific_stages/minimax_h3/release_metadata.py) distinguish `exact` from the audited `high` mode. Do not use `high` as an assumed quality boost on an unvalidated single-GPU Ref2VA configuration.

Expected file contract is MP4 with one H.264/yuv420p video stream, one AAC stereo audio stream and 24 fps; source validates 32 kHz stereo audio and bounded AV duration drift. Actual codec build, output, speech accuracy and lip synchronization are **UNVERIFIED**. [Pinned video adapter/output validator](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/runtime/pipelines_core/stages/model_specific_stages/minimax_h3/video_adapter.py).

### Future Linux command template — NOT RUN

This is source-based preparation, not a run-tested command or a newly created script. `UNRESOLVED` paths/prompt deliberately prevent a valid production request. A separately authorized, license-cleared environment must already contain all pinned files; offline mode must fail on missing files. Do not authorize execution merely by replacing placeholders.

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
timeout --signal=TERM --kill-after=5s 270s \
sglang generate \
  --model-path /models/minimax-h3/12253298adb81e36757eabebb81d2ba1c0cc70cc \
  --model-variant ref2va \
  --revision 12253298adb81e36757eabebb81d2ba1c0cc70cc \
  --num-gpus 1 --tp-size 1 --ulysses-degree 1 --ring-degree 1 \
  --performance-mode speed --attention-backend fa \
  --layerwise-offload-components text_encoder \
  --enable-torch-compile false --enable-breakable-cuda-graph false \
  --warmup-mode off \
  --task ref2va \
  --prompt 'UNRESOLVED_EXACT_OPERATOR_PROMPT_WITH_DIALOGUE_AND_REFERENCE_LABELS' \
  --conditions '[{"type":"image","uri":"file:///inputs/UNRESOLVED/approved-character.png","role":"reference"},{"type":"audio","uri":"file:///inputs/UNRESOLVED/approved-voice.wav","role":"reference"}]' \
  --target '{"short_edge":768,"aspect_ratio":"9:16","duration_seconds":5}' \
  --seed 0 --num-inference-steps 50 \
  --flow-shift 12.0 --audio-flow-shift 3.0 --quality exact \
  --save-output --output-file-path /work/output/test.mp4
```

CLI source: [generate entry point](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/runtime/entrypoints/cli/generate.py), [server arguments](https://github.com/sgl-project/sglang/blob/37b34bee50ed714fae7cd419b68051ba65c4c335/python/sglang/multimodal_gen/runtime/server_args/server_args.py). Confirm full parser behavior in the resolved environment before launch. Default serving warmups can create additional synthetic work; this proposed offline run disables them and does not start an HTTP server.

## 6. Modal resource and storage proposal

**Planning only; no resources created:**

- One **H200**, 8 physical CPU cores (16 vCPU equivalent), 256 GiB system RAM. These are allocations to investigate, not documented minimum requirements.
- License-conditional container region **`in`**, a narrow region; its pricing multiplier is 1.75. Mumbai/AWS `ap-south-1` is an underlying cloud location, not interchangeable with Modal's region string. No cross-region fallback.
- Model storage allowance **384 GiB** for the 134.158 GiB payload, metadata, transfer/cache staging and temporary duplication. Scratch allowance **256 GiB** for caches, references, decoded intermediates and output. Runtime image size additional; all peak usage **UNVERIFIED**.
- Hypothetical layout: `/models/minimax-h3/<revision>/` read-only, `/inputs/<approved-asset-id>/` read-only, `/work/tmp/` and `/work/output/` per-attempt temporary directories. No changes to local production library or OneDrive settings.
- A persistent Modal Volume is **not license-cleared** because of US residency. No compliant external model-storage/mount and its cost have been established. No weights may be placed into image layers, Volume, snapshot or cache as a workaround.
- The installed Sandbox SDK has CPU/memory/GPU/region/timeout parameters, but no public `ephemeral_disk` size parameter in `Sandbox.create`. The 256 GiB scratch figure is an estimate requiring preflight disk-capacity confirmation, not a validated allocation argument.
- Download/preparation must be CPU-only and completed before any GPU startup if later authorized and legally cleared. No weights or dependencies should download on GPU time. Cold image pull, framework initialization, weight transfer/loading, reference encoding, decode/export and termination all need measured timestamps. No generation benchmark currently measures this cold-start path.

[Modal region semantics/pricing](https://modal.com/docs/guide/region-selection), [Sandbox resource controls](https://modal.com/docs/guide/sandbox-resources), [Sandbox API](https://modal.com/docs/sdk/py/latest/Sandbox).

## 7. Cost scenarios and a proposed $3 gross ceiling

### Rates actually returned for this workspace

USD, before credits, taxes/fees if any, and region multipliers. Account API hourly rates avoid rounding the website's per-second display.

| Resource | Account rate |
| --- | ---: |
| H200 | $4.99000 / GPU-hour |
| H100 | $4.29000 / GPU-hour |
| RTX PRO 6000 | $3.39000 / GPU-hour |
| A100 80 GB | $2.69000 / GPU-hour |
| L40S | $1.99000 / GPU-hour |
| **Function** CPU | $0.04730 / physical-core-hour |
| **Function** RAM | $0.00800 / GiB-hour |
| **Linux Sandbox** CPU | $0.141900 / physical-core-hour |
| **Linux Sandbox** RAM | $0.024000 / GiB-hour |
| Volume storage | $0.09000 / GiB-month |
| Network egress | $0.04000 / GiB |

Do not price a Sandbox with Function CPU/RAM rates. Sandbox charging uses the greater of requested and actual CPU/RAM; fixed request/limit tuples are proposed below to prevent unbudgeted bursting. [Sandbox pricing semantics](https://modal.com/docs/guide/sandbox-resources).

### Function product comparison — calculated scenarios, not measured times

All rows assume 8 physical CPU, 256 GiB RAM and narrow India pinning, charged throughout the stated interval. Formula:

`hourly = (GPU + 8 × 0.04730 + 256 × 0.00800) × 1.75`

| GPU | India all-resource $/h | 6 minutes | 10 minutes | 15 minutes |
| --- | ---: | ---: | ---: | ---: |
| H200 | 12.9787 | 1.2979 | 2.1631 | 3.2447 |
| H100 | 11.7537 | 1.1754 | 1.9590 | 2.9384 |
| RTX PRO 6000 | 10.1787 | 1.0179 | 1.6965 | 2.5447 |
| A100 80 GB | 8.9537 | 0.8954 | 1.4923 | 2.2384 |
| L40S | 7.7287 | 0.7729 | 1.2881 | 1.9322 |

Original BF16 uses the H200 planning row; other formats' provisional RTX PRO 6000/H100 rows apply only if they fit and the loader is validated. Hardware rates do not establish per-configuration throughput or quality. Runtime and minimum viable GPU for each remain **UNVERIFIED**.

For perspective only, repricing the creator's **216-second pruned INT8** run at the hypothetical RTX PRO 6000 Function profile yields **$0.6107** compute. This is a calculation from a third-party runtime with assumed CPU/RAM and region, excluding startup/preparation. It is **not** a Modal measurement or an original BF16 estimate. No measured dollar-per-output result exists.

### Why `retries=0` is insufficient

Modal documents that Function container crashes can cause work to be rescheduled even without ordinary input retries; deployed applications can crash-loop indefinitely. Therefore a Function timeout plus `retries=0` alone does not satisfy a strict one-attempt rule. [Failures and retries](https://modal.com/docs/guide/retries).

For a first test, investigate **one explicitly created nonpersistent Sandbox**, one command, no client recreation loop, no deployment and no snapshots. Its exact failure/preemption behavior must be confirmed before approval; this report does **not** certify that platform-internal recovery can never occur. The controller is not implemented and no recovery mechanism was exercised.

### Proposed first-attempt budget, subject to separate approval

For that more controlled Sandbox proposal use the correct higher CPU/RAM rates:

`H200 hourly = (4.99 + 8 × 0.1419 + 256 × 0.024) × 1.75 = $21.4711/h`

| Stage | Explicit hypothetical bound | Gross allowance |
| --- | --- | ---: |
| CPU-only model preparation | Function-priced 4 CPU, 32 GiB, India, up to 20 minutes; no GPU | **$0.25970** |
| GPU startup, loading, inference, export, shutdown | One H200 Sandbox, CPU=8, RAM=256 GiB, **360 seconds total** | **$2.14711** |
| Storage / transfer | Limited illustrative allowance, prerequisites below | **$0.10000** |
| Remaining uncertainty reserve | Unmeasured image build, latency, fees and other variance | **$0.49319** |
| **Proposed maximum authorization** | One attempt, including failure; no automatic retries | **$3.00000** |

This is **a planning envelope, not a guaranteed invoice cap**. $3 is 10% of the operator-reported $30 credits. It is not approved merely because credits exist. CPU-only preparation is specifically Function-priced here; performing it in a Sandbox would cost more. Image build/cache billing, download throughput, compliant storage costs and dependencies are unresolved. Abort rather than proceed if a bound cannot be established. For example, 144.051 GB in 20 minutes would require ~120 MB/s sustained model transfer alone, before validation/build overhead; no such throughput has been measured.

At the H200 Sandbox rate, 10 minutes would be **$3.5785 compute alone** and 15 minutes **$5.3678**, exceeding the proposed total. A full 50-step original Ref2VA generation may not finish within the six-minute lifetime. This budget can buy a bounded failed/aborted attempt; it does not promise a completed video.

Illustrative storage maths before free allowances: 134.158 GiB × $0.09 = **$12.0742/month**; 384 GiB would be **$34.56/month**, or ~$0.0473 for one hour using 730 h/month. One GiB egress is $0.04 before allowances. Modal advertises free Volume/egress allowances, but their remaining availability and applicability are not verified. **These are price illustrations, not permission to store H3 on US-resident Modal Volumes.** Compliant replacement storage pricing is unresolved.

A failed execution still pays for resource time, loading and storage. At the six-minute bound its compute cost is the same $2.14711 whether it produces a usable output, fails to load, OOMs or times out. Repeating a full attempt is outside this envelope.

### Required timeout and immediate shutdown procedure

This is a proposed procedure only; no control code or compute was created.

1. Before any launch, resolve license/storage, immutable image/environment, asset hashes, account credit/spend controls and written approval for **at most $3 gross total**. Reconcile actual CPU-preparation cost before calculating the remaining GPU lifetime. Do not raise the operator's $0 paid spend limit.
2. Use exactly one resource: proposed `gpu="H200"`, `region="in"`, `cpu=(8,8)`, `memory=(262144,262144)` MiB, `timeout=360` seconds, no persistent lifecycle, snapshots, schedules, worker pool or retries. CPU/RAM hard limits can cause failure; do not silently expand them.
3. Start an independent controller deadline before creation. Do not recreate the Sandbox after failed creation, preemption or termination. The server-side Sandbox lifetime timeout is a second bound if the controller disconnects. Queueing and actual billing boundaries remain unmeasured.
4. Execute the single offline command with GNU `timeout` **270 seconds**, TERM followed by KILL after five seconds. This includes model loading and generation, leaving roughly 85 seconds of the 360-second envelope for container initialization/export/termination. Any error, OOM, timeout, missing file or failed preflight stops the attempt. No alternate model, precision, settings or retry.
5. In a controller `finally` path, immediately call **`sandbox.terminate()`** and wait for completion/termination. Success also terminates immediately; do not hold the GPU for human review. Check the dedicated resource status and read billing after settlement. List relevant Sandboxes as well as Apps; an empty App task count alone is insufficient.
6. If the controller loses its handle, recovery is `modal.Sandbox.from_id("DEDICATED_SANDBOX_ID").terminate()` using only that attempt's saved ID. A dedicated App, if any, must be stopped as a secondary cleanup measure. Never stop unrelated applications. No real resource ID exists for this report.
7. Keep local execution metadata and the output, if any, for later explicit import/review. No automatic approval. A timeout without a complete output is a failed technical attempt, not a creative rejection.

Sandbox `timeout` is documented as maximum lifetime. Function execution timeouts do not include every startup phase; do not substitute them for lifetime control. Termination/network/accounting latency and backend failure behavior remain unresolved, so no procedure here is an absolute zero-billing guarantee. [Sandbox API lifetime/termination](https://modal.com/docs/sdk/py/latest/Sandbox), [Function timeouts](https://modal.com/docs/guide/timeouts).

Modal distinguishes gross workspace usage budgets from net paid spend limits after credits; a $0 paid limit can still allow credit-funded usage. Starter environment-budget access and a precise $3 enforced gross cap are not established. The existing $0 setting was not changed or treated as an absolute protection against delayed accounting, fees or overruns. [Modal budget semantics](https://modal.com/docs/guide/budgets).

## 8. License and territory assessment — unchanged blocker

Exact original license: [LICENSE at the selected revision](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/12253298adb81e36757eabebb81d2ba1c0cc70cc/LICENSE), **17,604 bytes**, SHA-256 **`59b99642b95ea21630e311198ddbfffbfe05aadba0c2f5d884cbdf4efcc90f44`**. Its freshly retrieved text matches the earlier report's license hash.

The Applicable Territory excludes **the European Union, United Kingdom, Republic of Korea and United States**. India is not excluded, but location alone is insufficient. Section II's grant and Section V.4 restrict territorial use; the restriction includes Works and Outputs/results. Distribution to customers or display/use in excluded territories cannot be treated as unrestricted international commercial use. The agreement also has an annual-revenue threshold above $20 million requiring prior written permission, attribution/distribution obligations, and an Acceptable Use Policy. Quantized/pruned derivatives do not remove those conditions.

The converted model card explicitly points to the H3 community agreement, rather than supplying a geographic exception. Comfy's current commercial-license offering does not mean this project possesses such a license; its exact scope and applicability would need separate verification. No agreement or written exception was supplied.

Modal separates **where a container runs** from **where data is stored**. Its documentation states that durable Volumes, images and other storage, application logs, and certain Function payloads use US paths. Sandbox data-plane traffic can go directly to the selected region, but lifecycle control goes through the US; this does not establish a fully compliant storage/execution/output route. [Modal data residency](https://modal.com/docs/guide/data-residency).

Consequently:

- An India execution pin is a technical setting, **not a compliance finding**.
- Original, full INT8, pruned BF16, FP8 and W6A8 have the same unresolved territorial gate.
- A successful token check, a successful future GPU run or a “commercial” model label would not clear the gate.
- **NO-GO** remains appropriate for the proposed complete Modal flow and unrestricted international production. Obtain an applicable written license/clarification and a demonstrably compliant data path before any H3 weight storage or execution. Do not route around the restrictions.

This is a deployment eligibility finding from the exact license and platform documentation, not a claim that every conceivable Modal arrangement is legally impossible.

## 9. Remaining blockers and next action

| Blocker | Required evidence before execution |
| --- | --- |
| H3 territorial eligibility | Written applicable permission/clarification plus compliant model, asset, log, payload and output handling; commercial customer territories covered |
| Complete runnable environment | Resolved compatible dependency versions and immutable image digest; validate the Torch-family declarations rather than assuming compatibility |
| One-GPU original Ref2VA fit | No direct measured H200 result; future authorized bounded attempt or matching reproducible external evidence |
| Approved creative inputs | Character/revision, image and optional full-body/voice asset approvals/checksums, exact scene/dialogue/prompt |
| Exact effective reference preprocessing | Resolved native resize/noise defaults and traceable transformations |
| Model persistence | Compliant persistent storage and verified size/cost; Modal Volume not cleared |
| Capacity and resources | Actual H200 availability in India with specified host RAM/disk remains unverified without allocation |
| Budget / failure controls | One-attempt Sandbox crash behavior, controller shutdown and complete gross-cost envelope verified; explicit separate $3 authorization |
| Creative quality | Explicit human review of actual output; no CPU/source/account check validates it |

**Recommended next action:** resolve the licensing/data-path and source-environment blockers through documentation first, obtain the missing approved assets/instructions, then present one concrete bounded test for separate authorization. Keep LongCat Avatar 1.6 as the independent alternative for a separately scoped evaluation if H3 eligibility cannot be established. Do not spend credits to resolve a question that legal or platform documentation must answer.

No model weights, container image, dependency installation, GPU resource, deployment or output was created. No generation or quality claim is made. This completes Step 3C.1 only.

## 10. Report and preservation verification

Actual local verification completed with the installed Python interpreter and `-B` (no bytecode writes). SHA-256 and byte-size comparisons matched **all 48 pre-existing non-Git files** against the pre-work inventory. No existing file was removed; the only added file was this report. Existing untracked Git content was left untouched.

The production database was inspected through SQLite `mode=ro&immutable=1`: **0 records**, **0 managed media files**, unchanged SHA-256 `d02af1c627d20961d0453940aaac722a8b31c4c977215e088e4864daaedd1e1f`. No application initialization or production import was run. Manifest verification confirmed **83 files / 144,051,203,153 bytes**. Local document links, Markdown fence balance and the $3 Decimal cost arithmetic passed.

These are report/storage-preservation checks, not GPU, inference, license-eligibility or creative-quality tests. The locked implementation test suite was not rerun for this documentation-only task. No execution-readiness PASS is inferred from these checks.

## Appendix A — Original selected file manifest

Pinned original revision above; paths and byte counts from repository metadata. Root LICENSE SHA-256 is given in Section 8. For LFS objects the final column is the repository's SHA-256; “metadata-only” denotes a small non-LFS file whose local download integrity was not checked. The existing [Step 3B.1 report](step3b1-minimax-configuration.md) remains unchanged.

| Path | Bytes | Repository SHA-256 |
| --- | ---: | --- |
| `LICENSE` | 17,604 | metadata-only |
| `Ref2VA/audio_vae/config.json` | 1,973 | metadata-only |
| `Ref2VA/audio_vae/config.yaml` | 91 | metadata-only |
| `Ref2VA/audio_vae/dac_activations.py` | 2,189 | metadata-only |
| `Ref2VA/audio_vae/dac_alias_free_act.py` | 835 | metadata-only |
| `Ref2VA/audio_vae/dac_alias_free_filter.py` | 3,300 | metadata-only |
| `Ref2VA/audio_vae/dac_alias_free_resample.py` | 1,740 | metadata-only |
| `Ref2VA/audio_vae/dac_attn_proj.py` | 3,317 | metadata-only |
| `Ref2VA/audio_vae/dac_audio_vae.py` | 7,266 | metadata-only |
| `Ref2VA/audio_vae/dac_bigvgan.py` | 7,102 | metadata-only |
| `Ref2VA/audio_vae/dac_utils.py` | 362 | metadata-only |
| `Ref2VA/audio_vae/metadata.json` | 440 | metadata-only |
| `Ref2VA/audio_vae/minimax_h3_audio_vae.py` | 3,532 | metadata-only |
| `Ref2VA/audio_vae/model.safetensors` | 605,429,308 | `37dddc2f3e6d5d5139d823d5ea283bbf304dadcb885b1ccda818aa13dade5ea2` |
| `Ref2VA/model_index.json` | 707 | metadata-only |
| `Ref2VA/processor/chat_template.json` | 5,499 | metadata-only |
| `Ref2VA/processor/merges.txt` | 1,671,839 | metadata-only |
| `Ref2VA/processor/preprocessor_config.json` | 390 | metadata-only |
| `Ref2VA/processor/tokenizer.json` | 7,032,403 | metadata-only |
| `Ref2VA/processor/tokenizer_config.json` | 11,003 | metadata-only |
| `Ref2VA/processor/video_preprocessor_config.json` | 385 | metadata-only |
| `Ref2VA/processor/vocab.json` | 2,776,833 | metadata-only |
| `Ref2VA/text_encoder/chat_template.json` | 5,499 | metadata-only |
| `Ref2VA/text_encoder/config.json` | 1,474 | metadata-only |
| `Ref2VA/text_encoder/merges.txt` | 1,671,839 | metadata-only |
| `Ref2VA/text_encoder/model-00001-of-00014.safetensors` | 4,932,328,944 | `6b9dfbc930e505402ae9d7e5091a9d7d656cda5f34614f01cfe70bfb0cca27cb` |
| `Ref2VA/text_encoder/model-00002-of-00014.safetensors` | 4,875,990,528 | `d8bb44b4ff303fe76fe9e894022fb3dc71b15a2e716592790fe0e3c3e60478fa` |
| `Ref2VA/text_encoder/model-00003-of-00014.safetensors` | 4,875,990,552 | `54f22e8b3168f8dc962fac0d313607ebf52a12b433d4cf3098a0d82d9f042940` |
| `Ref2VA/text_encoder/model-00004-of-00014.safetensors` | 4,875,990,584 | `ad09c74d3c13ee29b5d0d84548fd8a3424a651564eaccd519946c296e59c557f` |
| `Ref2VA/text_encoder/model-00005-of-00014.safetensors` | 4,875,990,584 | `fc993c8a0e2a5b0570f383e1a95dc3a1281d1b224b6f3ee908f4827941e1dfc2` |
| `Ref2VA/text_encoder/model-00006-of-00014.safetensors` | 4,875,990,584 | `82f05620d1f718a90c362b221d6a184ff1a0f53301d706882d3df49695fa1974` |
| `Ref2VA/text_encoder/model-00007-of-00014.safetensors` | 4,875,990,584 | `fb91da8cb01ff4de3eef0eab1c3e769a734b3a1aafc61734068638a0d6c86934` |
| `Ref2VA/text_encoder/model-00008-of-00014.safetensors` | 4,875,990,584 | `431ca56535c8781944ce3801f5eb61c45531e853ecc5846d936ebaf4761b764f` |
| `Ref2VA/text_encoder/model-00009-of-00014.safetensors` | 4,875,990,584 | `3825e3f4302f4d2f7d76aa7430d2ce0864fde6b9e540a5806bf0d8e38e4d9f47` |
| `Ref2VA/text_encoder/model-00010-of-00014.safetensors` | 4,875,990,584 | `aded5a4d1d5e22dbd8b6f79266b6eb88c840411b09527c53917a1419ace22e2f` |
| `Ref2VA/text_encoder/model-00011-of-00014.safetensors` | 4,875,990,584 | `3820ffe8d8d6477f6fe8d614ef3c87abb264ee39accebf43a1507b970d80946f` |
| `Ref2VA/text_encoder/model-00012-of-00014.safetensors` | 4,875,990,584 | `05ad2d08ce71963121c9b03f1d9ec5d7641052f4b23c6c12b80d71065eb8e98e` |
| `Ref2VA/text_encoder/model-00013-of-00014.safetensors` | 4,875,990,584 | `b64f2289871261fdd1abbd3b78bcd66011b341de3dc8eeb2ed1a473ee7c8d95c` |
| `Ref2VA/text_encoder/model-00014-of-00014.safetensors` | 3,270,697,008 | `e45b6c9998c77ee5a6577f9f47bc76416c1d4d387169e50c4c9d3134ea51b13b` |
| `Ref2VA/text_encoder/model.safetensors.index.json` | 97,831 | metadata-only |
| `Ref2VA/text_encoder/preprocessor_config.json` | 390 | metadata-only |
| `Ref2VA/text_encoder/tokenizer.json` | 7,032,403 | metadata-only |
| `Ref2VA/text_encoder/tokenizer_config.json` | 11,003 | metadata-only |
| `Ref2VA/text_encoder/video_preprocessor_config.json` | 385 | metadata-only |
| `Ref2VA/text_encoder/vocab.json` | 2,776,833 | metadata-only |
| `Ref2VA/tokenizer/merges.txt` | 1,671,839 | metadata-only |
| `Ref2VA/tokenizer/tokenizer.json` | 7,032,403 | metadata-only |
| `Ref2VA/tokenizer/tokenizer_config.json` | 11,003 | metadata-only |
| `Ref2VA/tokenizer/vocab.json` | 2,776,833 | metadata-only |
| `Ref2VA/transformer/config.json` | 604 | metadata-only |
| `Ref2VA/transformer/model-00001-of-00013.safetensors` | 5,227,812,968 | `902d6ae787f6d394d0104c1ef3ce19528209715fd5b0292f09d4ef7ca19c8504` |
| `Ref2VA/transformer/model-00002-of-00013.safetensors` | 5,164,578,856 | `97b907e4d9b3ba533c820827ab4a03ec0d6be2a5cb8925a7e570de849ea8b183` |
| `Ref2VA/transformer/model-00003-of-00013.safetensors` | 5,164,578,872 | `fbdf425e351622103419d8f1ddf50f2515917235588849afb365967615141f55` |
| `Ref2VA/transformer/model-00004-of-00013.safetensors` | 5,164,578,896 | `3831e9ff2640a93e3601d957c81640cc6ba7aa317dc7eae1d6ac3e2428767db3` |
| `Ref2VA/transformer/model-00005-of-00013.safetensors` | 5,164,578,896 | `ec7c6bdd26985a7ac6c83a563d5d4ad6fd961c51a2e5eeabeaaa3b45b6053e1a` |
| `Ref2VA/transformer/model-00006-of-00013.safetensors` | 5,164,578,896 | `536c4fe01ffdeaca8f28d8df8c53cd7deb62942ec630aa1f058d0423db4438a7` |
| `Ref2VA/transformer/model-00007-of-00013.safetensors` | 5,164,578,896 | `c7b80189722b211af43bf04066ea98ef5ca5bc4f1f13d3b06444d4c30aafead7` |
| `Ref2VA/transformer/model-00008-of-00013.safetensors` | 5,164,578,896 | `1a7da8bb7477d27cfcc03bd7ff81b3be015411e74006da6e542ce4ce32f7ecb4` |
| `Ref2VA/transformer/model-00009-of-00013.safetensors` | 5,164,578,896 | `33f44f03128b6d47e3c17a12d3d6f9c67a06b2facdb18a7f2b2121312ba43909` |
| `Ref2VA/transformer/model-00010-of-00013.safetensors` | 5,164,578,896 | `adb8df74dcffebed919e15ca1e99f6a21f738ac3dbcb111f27168d9b1f03a304` |
| `Ref2VA/transformer/model-00011-of-00013.safetensors` | 5,164,578,896 | `7175cdde6953c234ba0f518e81628ae4ed97790e1eaadabaf1783bddba030c90` |
| `Ref2VA/transformer/model-00012-of-00013.safetensors` | 5,164,578,896 | `1c5c0bf33ab63e018e5923afaa8ce0dbb0feb07dbda1671605b11b99192450b6` |
| `Ref2VA/transformer/model-00013-of-00013.safetensors` | 4,242,305,176 | `572e060b9b727bba6ee6c639e988d74978adfbf94f8bac9aa8e7f5bde88c1ec7` |
| `Ref2VA/transformer/model.safetensors.index.json` | 38,323 | metadata-only |
| `Ref2VA/video_vae/attention.py` | 5,785 | metadata-only |
| `Ref2VA/video_vae/base_module.py` | 9,520 | metadata-only |
| `Ref2VA/video_vae/config.json` | 1,807 | metadata-only |
| `Ref2VA/video_vae/conv.py` | 4,487 | metadata-only |
| `Ref2VA/video_vae/flash.py` | 5,763 | metadata-only |
| `Ref2VA/video_vae/func.py` | 5,840 | metadata-only |
| `Ref2VA/video_vae/klvae.py` | 48,594 | metadata-only |
| `Ref2VA/video_vae/minimax_h3_video_vae.py` | 5,123 | metadata-only |
| `Ref2VA/video_vae/norm.py` | 10,686 | metadata-only |
| `Ref2VA/video_vae/normalize.py` | 1,200 | metadata-only |
| `Ref2VA/video_vae/parallel.py` | 12,997 | metadata-only |
| `Ref2VA/video_vae/source/config.json` | 1,164 | metadata-only |
| `Ref2VA/video_vae/source/model.safetensors` | 10,415,548,320 | `5f0c2e161d895a9fee7645ca32d4a7e3a22b90cacfcbeba62ec999cdbbefe0d3` |
| `Ref2VA/video_vae/utils.py` | 764 | metadata-only |
| `Ref2VA/video_vae/vae_cnn.py` | 8,836 | metadata-only |
| `Ref2VA/video_vae/vae_module.py` | 1,884 | metadata-only |
| `Ref2VA/video_vae/vae_processor.py` | 8,369 | metadata-only |
| `Ref2VA/video_vae/vae_vit.py` | 13,490 | metadata-only |
| `model_index.json` | 2,936 | metadata-only |

