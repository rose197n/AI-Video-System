# Step 3B.1 — MiniMax H3 Ref2VA self-hosting configuration

Assessment: **13 December 2026, Asia/Calcutta**. Sole generation candidate: **MiniMax H3 Base Ref2VA**.

**Configuration-lock decision: NO-GO. Execution-readiness decision: NO-GO.** A specific original checkpoint and inference source are identified below, but a compliant Modal deployment and a fully resolved runtime cannot be established. The technical selections are a **provisional evaluation specification**, not a verified, deployable configuration.

The decisive conflict is between the checkpoint's territorial restrictions and Modal's US-based durable storage. India compute placement alone does not resolve it. Account/payment access, India GPU capacity, the exact dependency closure, actual resource peaks and project-specific creative quality are also **UNVERIFIED**.

## 1. Scope and evidence

Working directory and Git root were verified as `C:\Users\ctrld\OneDrive\Documents\AI-Video-System` before changes. This document is the only added file. Step 2/2.1 code, tests, records, README and earlier reports remain unchanged. No previous LTX/ComfyUI experiment was read or reused; current official H3 integration documentation was researched independently.

Only public documentation, source text and repository metadata/JSON indexes were retrieved. No model weights or reference media were downloaded; no packages were installed; no GPU was requested; no service was deployed; no generation, paid API call or spending occurred. No production assets were uploaded or registered. OneDrive settings were untouched.

Evidence labels:

- **Verified publication:** an official source or pinned source file explicitly supplies the fact. This does not mean it was executed here.
- **Calculated:** arithmetic using published bytes, rates or inspected shape rules.
- **Proposed:** a selected evaluation value, not a documented minimum or measured result.
- **UNVERIFIED:** evidence is unavailable, inconsistent or not tested for this exact combination.

Source revisions pin repository contents. They do not pin a resolved container image, prove visual quality, or guarantee bitwise repeatability.

## 2. Selected checkpoint and complete download inventory

| Item | Selection / evidence |
| --- | --- |
| Publisher / repository | `MiniMaxAI/MiniMax-H3`, official Hugging Face repository |
| Exact revision | `12253298adb81e36757eabebb81d2ba1c0cc70cc` |
| Partition | Original-format `Ref2VA/`; no FL2VA transformer |
| Initial weights | Full, unpruned, unquantized official weights; native mixed BF16/FP32 execution |
| Local model root | Proposed `/models/MiniMax-H3/12253298adb81e36757eabebb81d2ba1c0cc70cc/` |
| Selected paths | Every `Ref2VA/**` file, root `model_index.json`, root `LICENSE` |
| Complete selected bundle | **83 files; 144,051,203,153 bytes = 144.051 GB = 134.1581 GiB** |
| Weight files | **29**: 14 text-encoder shards, 13 Ref2VA transformer shards, one video VAE and one audio VAE |
| Access metadata | Public repository; `gated: false` at inspection. Future access changes remain possible. |

The [pinned repository metadata](https://huggingface.co/api/models/MiniMaxAI/MiniMax-H3/revision/12253298adb81e36757eabebb81d2ba1c0cc70cc?blobs=true) supplies file sizes and LFS SHA-256 values. Appendix A contains **every selected file**, not just the DiT. Both [text-encoder shard index](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/12253298adb81e36757eabebb81d2ba1c0cc70cc/Ref2VA/text_encoder/model.safetensors.index.json) and [transformer shard index](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/12253298adb81e36757eabebb81d2ba1c0cc70cc/Ref2VA/transformer/model.safetensors.index.json) were read: every referenced shard is present in the manifest.

| Component / selected path group | Bytes | GiB |
| --- | ---: | ---: |
| `LICENSE` | 17,604 | 0.0000 |
| `Ref2VA/audio_vae` | 605,461,455 | 0.5639 |
| `Ref2VA/model_index.json` | 707 | 0.0000 |
| `Ref2VA/processor` | 11,498,352 | 0.0107 |
| `Ref2VA/text_encoder` | 66,726,510,529 | 62.1439 |
| `Ref2VA/tokenizer` | 11,492,078 | 0.0107 |
| `Ref2VA/transformer` | 66,280,524,863 | 61.7285 |
| `Ref2VA/video_vae` | 10,415,694,629 | 9.7004 |
| `model_index.json` | 2,936 | 0.0000 |
| **Total** | **144,051,203,153** | **134.1581** |

These are materialized file bytes, not a measured network transfer. Xet/LFS transfer overhead, cache deduplication, retries and actual wire bytes are **UNVERIFIED**. The conservative bundle includes configs, tokenizer/processor data and released support source as well as weights. A native loader may not execute every support file; none was executed here.

Do not confuse `Ref2VA/video_vae/source/model.safetensors` with the schematic name “visual_vae” used in some prose. Preserve the actual paths above. Do not download the whole repository, the sibling FL2VA partition or duplicate root Diffusers components for this selection. The [official SGLang H3 guide](https://docs.sglang.io/cookbook/diffusion/MiniMax/MiniMax-H3) requires the **root directory plus an explicit Ref2VA variant**, rather than a model-path pointing directly at `Ref2VA/`. This is a native implementation contract, not a generic Diffusers pipeline assumption; end-to-end loading of the selected local subset remains **UNVERIFIED**.

### Original and compressed options

The official MiniMax repository supplies the selected original sharded release. The separately maintained, officially linked [Comfy-Org H3 inventory](https://huggingface.co/Comfy-Org/MiniMax-H3/tree/4b53a35191437de05370da548e59aeabe2a5a09a/diffusion_models) offers the following Ref2VA **transformer-only** exports at revision `4b53a35191437de05370da548e59aeabe2a5a09a`:

| Ref2VA export filename | Bytes | GiB |
| --- | ---: | ---: |
| `minimax_h3_ref2va_bf16.safetensors` | 66,280,487,368 | 61.73 |
| `minimax_h3_ref2va_int8_convrot.safetensors` | 34,038,894,550 | 31.70 |
| `minimax_h3_ref2va_pruned_bf16.safetensors` | 40,225,724,176 | 37.46 |
| `minimax_h3_ref2va_pruned_fp8_scaled.safetensors` | 20,958,205,608 | 19.52 |
| `minimax_h3_ref2va_pruned_int8_convrot.safetensors` | 20,970,379,616 | 19.53 |
| `minimax_h3_ref2va_pruned_w6a8.safetensors` | 15,983,746,636 | 14.89 |

These are not complete runtime bundle sizes; encoders, tokenizer/processor and VAEs remain necessary. “Pruned BF16” changes the architecture despite being unquantized. Compression, pruning and converted layouts must not be treated as proven equivalent to the original release. No compressed option is selected and no quality parity is claimed.

The current [official Comfy H3 guide](https://docs.comfy.org/tutorials/video/minimax/minimax-h3) documents these formats and licensing offers. It also says commercial local output requires a commercial license through Comfy. That statement is not a grant to this project and does not resolve the checkpoint's geographic restrictions. Separate commercial permission for those exports is **UNVERIFIED**. Quantized/pruned derivatives do not become Apache/MIT-licensed merely because an inference engine is permissively licensed.

## 3. Self-hosted capability boundary

The [official model card at the selected revision](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/12253298adb81e36757eabebb81d2ba1c0cc70cc/README.md) describes:

| Capability | Published boundary / assessment |
| --- | --- |
| Image references | Up to 9 images |
| Video references | Up to 3 clips; 2–15 seconds each; combined video duration at most 15 seconds |
| Audio references | Up to 3 clips; 2–15 seconds each; combined audio duration at most 15 seconds |
| Mixed references | At most 12 files total; modality limits also apply |
| Output target | 4–15 seconds, nominal 768-pixel short edge, 24 fps, 32 kHz stereo |
| Aspect requests | 21:9, 16:9, 4:3, 1:1, 3:4 and 9:16; actual aligned dimensions depend on implementation |
| Hosted-only elements | H3-ContextIR is not released; H3-Regenerate-2K is a separate hosted stage |

This is a **reference-to-video-and-audio** selection. It is not a separately selected still-image generator, persistent voice service or audio-driven lip-sync repair tool. Reference images may guide character appearance, video may guide motion and audio may guide voice/sound; exact facial/body preservation, motion transfer, voice matching and word-accurate lip synchronization remain **UNVERIFIED** on this project's inputs. A published conditioning input is not a hard identity constraint.

Starting/ending images require particular care: the original release separates Ref2VA from FL2VA. The inspected SGLang implementation admits Ref2VA keyframes for hybrid checkpoints, but parser admission does not establish the original selected Ref2VA weights' fidelity to those controls. **No FL2VA/hybrid weights are selected. First/last-frame control is not a verified capability of this configuration and is excluded from the initial test.** Do not silently turn a starting-frame requirement into an ordinary appearance reference. [Pinned task profiles](https://github.com/sgl-project/sglang/blob/15d2cbcc90fc66b4d08745994cc707a45b067ffc/python/sglang/multimodal_gen/runtime/pipelines_core/stages/model_specific_stages/minimax_h3/task_profiles.py).

Local Base output must not be represented as the complete hosted H3 pipeline, native 2K service output, or a guarantee of hosted-service visual quality.

## 4. Inference implementation selection

### Implementations inspected — H3 only

| Implementation | Evidence / selection |
| --- | --- |
| **Official MiniMax inference bundle + Diffusers** | [Official repository](https://github.com/MiniMax-AI/MiniMax-H3/tree/199b7d0e1fd95e7b3eafa8c15eca692534142427), commit `199b7d0e1fd95e7b3eafa8c15eca692534142427`. Its [requirements](https://github.com/MiniMax-AI/MiniMax-H3/blob/199b7d0e1fd95e7b3eafa8c15eca692534142427/requirements.txt) pin Diffusers source `f53d552036a0d1bd5570782a39cd40cfabf112bc`, but otherwise use broad lower bounds, including Torch ≥2.4 and Transformers ≥4.57. This is not a complete runtime lock. |
| **SGLang Diffusion — selected primary** | `https://github.com/sgl-project/sglang`, commit **`15d2cbcc90fc66b4d08745994cc707a45b067ffc`**. This resolves the short commit named in the official cookbook's tested GB300 environment. Its source contains native Ref2VA routing, reference processing and output validation. That benchmark environment is not proof of this H200 portrait workload. |
| **vLLM-Omni** | [Official H3 recipe](https://recipes.vllm.ai/MiniMaxAI/MiniMax-H3) exposes Ref2VA modes but calls for current vLLM-Omni main alongside a vLLM pin. Its default is a different task/topology and some resolution/gating prose differs from the pinned MiniMax release. Not selected; it is not a substitute environment lock. |
| **Current Comfy native H3 integration** | Documents original/compressed exports, but requires current native nodes/workflows and introduces separate licensing questions. Not selected. No old Comfy workflows, sampler settings or assets were reused. |

**Why SGLang:** the inspected source provides an explicit partition selector, multi-GPU controls, canonical request validation and a checkable audiovisual output contract. This is an integration-evidence choice, not a creative-quality ranking. Current cookbook examples evolve; **the pinned source wins where it differs from current documentation**.

### Runtime specification and unresolved pins

| Layer | Selected source value / unresolved item |
| --- | --- |
| OS / architecture | Proposed Linux x86-64, Ubuntu 24.04; exact base-image digest **UNVERIFIED** |
| Python | Dockerfile uses distro Python **3.12**; exact patch/build **UNVERIFIED**. Project metadata permits ≥3.10. |
| CUDA userspace | Dockerfile default **13.0.3**, base tag `nvidia/cuda:13.0.3-cudnn-devel-ubuntu24.04`; immutable digest, cuDNN build and host-driver compatibility **UNVERIFIED** |
| PyTorch | `torch==2.13.0`; cookbook tested wheel reported `2.13.0+cu130`. Exact x86-64 wheel hash **UNVERIFIED**. |
| Transformers / Diffusers | `transformers==5.12.1`; `diffusers==0.37.0` in selected SGLang metadata |
| Audio / vision | `torchaudio==2.11.0`; `torchvision` unpinned. Compatibility with Torch 2.13.0 is **UNVERIFIED**; do not silently replace versions or install with dependency checking disabled. |
| Kernels | `flashinfer_python[cu13]==0.6.18`, `sglang-kernel==0.4.6.post1`; other exact pins/constraints in Appendix B |
| NCCL | Selected Dockerfile default `SGL_NCCL_VERSION=2.30.7`; cookbook's tested GB300 environment reports 2.29.7. These are different environments, not one verified lock. |
| Media tools | `ffmpeg` and `ffprobe` required for media processing/MP4 validation; exact binaries/build options **UNVERIFIED** |
| Complete environment | Transitive dependency versions/hashes, apt package versions, final image digest and Modal SDK version **UNVERIFIED** |

Sources: pinned [pyproject.toml](https://github.com/sgl-project/sglang/blob/15d2cbcc90fc66b4d08745994cc707a45b067ffc/python/pyproject.toml), [Dockerfile](https://github.com/sgl-project/sglang/blob/15d2cbcc90fc66b4d08745994cc707a45b067ffc/docker/Dockerfile), and the current [official cookbook](https://docs.sglang.io/cookbook/diffusion/MiniMax/MiniMax-H3).

The SGLang Diffusers requirement is for its native graph; it must not be combined blindly with the different Diffusers source pin in MiniMax's standalone bundle. The `_diffusers_version` strings embedded in model indexes are serialization metadata, not instructions to install that version. No dependency solver, container build, import test or compatibility check was executed. Appendix B records declared direct dependencies, **not** a solved installable environment.

### Precision and generation controls

The selected [pipeline configuration](https://github.com/sgl-project/sglang/blob/15d2cbcc90fc66b4d08745994cc707a45b067ffc/python/sglang/multimodal_gen/configs/pipeline_configs/minimax_h3.py) declares DiT/text encoder BF16, video/audio VAE FP32 residency and video decode FP16 autocast. No quantization, pruning, LoRA, replacement encoder, timestep distillation or approximate attention is selected.

The [pinned sampling schema](https://github.com/sgl-project/sglang/blob/15d2cbcc90fc66b4d08745994cc707a45b067ffc/python/sglang/multimodal_gen/configs/sample/minimax_h3.py) and [request validator](https://github.com/sgl-project/sglang/blob/15d2cbcc90fc66b4d08745994cc707a45b067ffc/python/sglang/multimodal_gen/runtime/pipelines_core/stages/model_specific_stages/minimax_h3/request_validation.py) expose task, prompt, ordered conditions, target, seed, inference steps, video/audio flow shifts and optional conditioning-noise controls. For the baseline:

| Control | Selection |
| --- | --- |
| Variant / task | `ref2va` / `ref2va` |
| GPUs / parallelism | 4 GPUs; Ulysses 4; tensor parallel 1; ring 1; encoder parallel auto |
| Precision / attention | Native mixed BF16/FP32; `fa` exact attention |
| Performance policy | `speed`, eager execution; Torch compile disabled |
| Sampling | 50 schedule points under the implementation's `num_inference_steps` semantics |
| Flow shifts | Video 12.0; audio 3.0, matching the selected [Ref2VA release metadata](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/12253298adb81e36757eabebb81d2ba1c0cc70cc/Ref2VA/model_index.json) |
| Quality selector | **`lossless` at this commit**; no Cache-DiT/Spectrum/TeaCache or other step skipping |
| CFG | Released positive branch only; no negative prompt or fabricated classifier-free guidance controls |
| Additional augmentation | No explicit noise override; source defaults retained and must be captured if eventually resolved |

“Lossless” is an engine execution label relative to its baseline, **not** a claim of lossless media encoding or artifact-free creative output. Do not copy current-main `quality="exact"` terminology into this older pinned source. Its `quality="high"` is restricted to a strict FL2VA/T2VA 4×H200 workload and is **not valid as an audited Ref2VA quality mode**. [Pinned release/quality checks](https://github.com/sgl-project/sglang/blob/15d2cbcc90fc66b4d08745994cc707a45b067ffc/python/sglang/multimodal_gen/runtime/pipelines_core/stages/model_specific_stages/minimax_h3/release_metadata.py).

## 5. Reference mapping and output contract

Condition order is semantic: preserve the exact ordered array and prompt's corresponding reference labels. File URIs must identify files inside the eventual container; a Windows source path is not a remotely accessible URI. [Pinned video adapter](https://github.com/sgl-project/sglang/blob/15d2cbcc90fc66b4d08745994cc707a45b067ffc/python/sglang/multimodal_gen/runtime/pipelines_core/stages/model_specific_stages/minimax_h3/video_adapter.py).

| Approved production-memory input | Proposed explicit Ref2VA mapping | Limitation |
| --- | --- | --- |
| Face / full-body / skin / hair identity references | Separate `type: image`, `role: reference` conditions; exact immutable character/revision IDs retained externally | Model does not consume registry IDs or enforce anatomical invariants |
| Scene / outfit / environment / composition still | Explicitly selected image reference | No undocumented role-specific tensor strength or automatic selection |
| Motion segment | Operator-selected segment supplied as a `type: video`, `role: reference` file; preserve source ID and segment boundaries | Engine processes the supplied media, not a library segment ID; no guaranteed exact motion transfer |
| Voice/audio | `type: audio`, `role: reference`; record selected asset ID/checksum | Voice matching and exact spoken words require later human inspection |
| Video with soundtrack | Pinned task profile routes video into both visual and audio reference encoding | Motion-only intention does not automatically exclude driver audio; any future muting/extraction must be explicit and separately recorded |
| Starting / ending frame | Unresolved for the selected original Ref2VA checkpoint | Never silently relabel as ordinary identity/scene conditioning |
| Prepared shot instructions | Operator's exact submitted prompt + explicit target and selected conditions | No automatic rewriting, recipe optimization or inferred identity traits |
| Approved recipe | Historical starting point only; supported fields explicitly selected, actual run recorded separately | A prepared package remains PREPARED; this document grants no verified compatibility |

The selected implementation validates an MP4-family container with exactly one H.264/yuv420p video stream and one AAC audio stream, 24 fps, 32,000 Hz stereo. It checks resolved size/frame count and allows audiovisual duration drift up to 0.25 seconds. These are file/transport checks, not a lip-sync quality score. Actual output codec bitrate, encoder build and successful muxing are **UNVERIFIED** because no output exists. [Pinned output validator](https://github.com/sgl-project/sglang/blob/15d2cbcc90fc66b4d08745994cc707a45b067ffc/python/sglang/multimodal_gen/runtime/pipelines_core/stages/model_specific_stages/minimax_h3/video_adapter.py).

## 6. Modal resource selection — conditional planning values only

| Resource | Provisional initial allocation | Evidence status |
| --- | --- | --- |
| GPU | **4× H200 SXM**, one machine; Modal selector `H200:4` | Published SKU/count syntax. Four-card original-precision H200 recipes exist; exact Ref2VA portrait/reference fit **UNVERIFIED**. |
| VRAM | Nominal 141 GB per H200, 564 GB aggregate | Not one unified 564 GB allocation; replicas, activations, attention buffers and VAE peaks still matter. Minimum VRAM for this request **UNVERIFIED**. |
| System RAM | **512 GiB**, request/limit 524,288 MiB | Proposed allowance for loading, CPU staging, references and worker processes; not a published H3 minimum |
| CPU | **16 physical cores** (32 vCPU equivalent), equal request/limit | Proposed; decoding and model-load CPU demand **UNVERIFIED** |
| Persistent capacity budget | **384 GiB** for the revision-pinned model bundle/cache and overhead | Proposed; not provisioned. A Modal Volume is **not approved** because its durable backing is in the US. Compliant storage endpoint **UNVERIFIED**. |
| Temporary disk | **256 GiB** / 262,144 MiB requested scratch | Proposed; decoded media, codec output and kernel caches. Peak scratch usage **UNVERIFIED**. |
| Container region | **`in`**, India only | Published placement option; H200:4 stock/entitlement in India **UNVERIFIED** |
| Function routing | **`ap-south`**, Mumbai | Published routing option; does not fix durable storage or large/asynchronous payload routing |
| Concurrency | One request in one container; no automatic retries or alternate-region fallback | Proposed evaluation boundary, not a deployment |

[Modal GPU documentation](https://modal.com/docs/guide/gpu) permits multiple same-host H200s. The H200 choice avoids assuming an 80 GB card can hold the full pipeline merely because the transformer file is about 66 GB. The native pipeline's residency policy and large text encoder/VAEs also matter. Published FL2VA topology evidence is not a measured Ref2VA memory minimum.

[Modal resource documentation](https://modal.com/docs/guide/resources) uses physical cores and MiB memory/disk arguments. CPU and RAM billing use the greater of requested and actual usage. Equal proposed request/limits make the cost scenario explicit; whether this exact resource request is schedulable remains **UNVERIFIED**. Disk requests raise the RAM request if disk/20 is larger; 256 GiB/20 = 12.8 GiB is below the 512 GiB RAM selection, so it adds no separate RAM uplift here.

### Persistent layout specification, not created

```text
/models/MiniMax-H3/12253298adb81e36757eabebb81d2ba1c0cc70cc/
  LICENSE
  model_index.json
  Ref2VA/                         # exact Appendix A relative paths

/work/h3/<execution-id>/
  inputs/                         # explicit approved input copies, if later authorized
  request.json                    # exact submitted request
  resolved-parameters.json        # actual shape/parameters, not planned values
  output.mp4
  execution-metadata.json         # timings, resources, billing evidence; no secrets

/cache/h3/<inference-commit>/       # scratch kernel/compiler cache
```

This specifies paths and separation only. It creates no runtime files, wrapper or new production-memory schema. The persistent **physical location/provider is UNVERIFIED** and is a lock blocker. Embedding weights in a Modal Image, using a standard Modal Volume, or assuming a mount inherits the container's India location is not cleared. No snapshot/cache should be treated as licensed merely because its path says `/models`.

### Cold start and expected usage

The first lawful materialization would need about 144.051 GB of selected files, plus the OS/runtime and any build artifacts. Even with warm persistent weights, a fresh GPU container must read and place the model, start workers, prepare encoders and process references. Kernel compilation, library initialization, decoding and muxing can add time. Eager mode avoids making compilation an implicit quality trade.

Actual download throughput, GPU startup time, peak host/VRAM allocation, utilization, seconds per clip and warm/cold speedup are all **UNVERIFIED**. The relevant source contains topology benchmarks, but none establishes this project's pinned 5-second portrait Ref2VA workload on Modal India. No generation benchmark or real-time factor is invented.

## 7. Current cost calculation

These are **hypothetical Modal Function** costs in USD, not a deployment quote or an approved/compliant route. Official [base pricing](https://modal.com/pricing) gives H200 $0.001386/GPU-second, CPU $0.0000131/physical-core-second and RAM $0.00000222/GiB-second. India is a narrow container region: [region-selection pricing](https://modal.com/docs/guide/region-selection) applies **1.75× to GPU + CPU + RAM**.

| Allocation | Base USD / second |
| --- | ---: |
| 4 H200 | 0.00554400 |
| 16 physical CPU cores | 0.00020960 |
| 512 GiB RAM | 0.00113664 |
| Base subtotal | 0.00689024 |
| **India-adjusted compute** | **0.01205792** |

Calculated: **$0.7234752/minute; $43.408512/hour** at the specified allocation. This includes CPU/RAM and the geographic multiplier, rather than GPU alone. It assumes one fully allocated container and the fixed requests/limits above; billing granularity, startup phases and actual invoice treatment still need account evidence.

```text
Compute(T) = 1.75 × T ×
             (4 × 0.001386 + 16 × 0.0000131 + 512 × 0.00000222)
           = 0.01205792 × T USD

Total = sum(all billed compute phases)
      + billed persistent storage + egress + any separate build/CPU jobs
      + applicable taxes/fees
```

| Illustrative fully allocated wall time | Compute cost |
| --- | ---: |
| 30 seconds | $0.361738 |
| 1 minute | $0.723475 |
| 5 minutes | $3.617376 |
| 10 minutes | $7.234752 |
| 30 minutes | $21.704256 |

These rows are budgeting examples, **not predicted generation times**. A five-second video is not five seconds of GPU billing.

| Requested video length | Evidence-based cost statement |
| --- | --- |
| 5 seconds | `0.01205792 × T5 + other charges`; `T5` and actual per-video cost **UNVERIFIED** |
| 10 seconds | `0.01205792 × T10 + other charges`; `T10` and actual per-video cost **UNVERIFIED** |

Model download/load, warmup, reference processing, inference, muxing and retained warm-container time must all be included when billed. Failed attempts also consume resources; there is no authorized automatic retry budget.

Volume list pricing is $0.09/GiB-month beyond included allowance: 134.1581 GiB would be about **$12.07/month**, or a fully occupied 384 GiB budget **$34.56/month**, before allowances. Volumes bill stored usage, not the proposed budget; **these figures do not make a US-backed Volume licensable**. A compliant external store has **UNVERIFIED** pricing. Egress is listed at $0.04/GiB beyond plan allowance; artifact sizes and available allowance are **UNVERIFIED**. Advertised Starter credits are not proof of this account's balance. Sandbox CPU/RAM rates differ and are not used in this Function calculation.

## 8. Exact license and region assessment

License artifact: [MiniMax H3 Community License, pinned revision](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/12253298adb81e36757eabebb81d2ba1c0cc70cc/LICENSE), release/license date 2 August 2026; **17,604 bytes**, SHA-256 **`59b99642b95ea21630e311198ddbfffbfe05aadba0c2f5d884cbdf4efcc90f44`**. This hash was calculated from the license text bytes, not from downloaded weights.

The controlling clauses establish:

- I.3/I.5 and II: territory is worldwide **except EU, UK, Republic of Korea and USA**. India is not excluded; Indian operation is conditional on all terms.
- V.4: restrictions cover **Works and Outputs/results**, including use, reproduction, modification, distribution and display outside the permitted territory. Indian generation does not establish permission for US/EU/UK/Korean customers.
- IV: commercial products/services exceeding US$20 million yearly revenue require prior written authorization; commercial interfaces must prominently display MiniMax H3.
- III/V/Exhibit A: redistribution notices, downstream terms, acceptable-use compliance and service safeguards apply. III's additional publicity suggestions are encouragement, not blanket mandatory publicity.
- V.3: using Works/Outputs to improve unrelated AI models is restricted. VI.4's disclaimer of output ownership does not cancel territorial conditions.
- Quantization/pruning are derivatives, not a way around restrictions. The encoder's Apache-2.0 note does not relicense the complete checkpoint.

These are a technical deployment reading of the exact agreement, not a separate permission grant. No special license or project-specific commercial authorization has been supplied. The publisher's [license FAQ](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/12253298adb81e36757eabebb81d2ba1c0cc70cc/docs/QA-about-License.md) distinguishes worldwide hosted API access from restricted open-weight use and allows formal license applications. No application was made and no API route is substituted.

### Modal territorial checks

| Question | Evidence / outcome |
| --- | --- |
| Can compute be placed in India? | Published `region="in"`; actual H200:4 scheduling **UNVERIFIED**. |
| Can routing enter in India? | Published `routing_region="ap-south"`; default is US Virginia. |
| Does broad Asia-Pacific suffice? | No: it includes South Korea. Only the specific India option is proposed. |
| Are normal persistent products India-resident? | **No.** Modal documents US durable backing for Volumes, Images, Dicts, Queues and Secrets. |
| Are all Function payloads India-resident with Mumbai routing? | **No.** Payloads over 2 MiB and asynchronous payloads of any size are stored in the US. Application logs are also US-stored. |
| Does switching to Sandbox prove compliance? | No. Direct Sandbox data-plane routing does not clear US durable products, explicit snapshots or lifecycle control plane. |
| Is international distribution cleared? | **UNVERIFIED**; no permission for excluded-territory recipients established. |
| Compliant complete deployment established? | **No — NO-GO.** |

Sources: [Modal data-residency specification](https://modal.com/docs/guide/data-residency), [regional selection/routing](https://modal.com/docs/guide/region-selection). Region pinning is strict, but compute pinning is not a storage-location guarantee.

**Deployment conclusion:** the ordinary “India H200 + Modal Volume model cache” arrangement conflicts with the inspected territorial terms. Modal documents customer-managed regional storage as an option, but no complete, checkpoint-compliant data path or project-specific permission has been established. Do not upload weights/outputs to US-backed storage, enable an excluded-region fallback, or treat regional routing as permission to do so. A different full data flow or special license would require evidence and a new assessment; none is designed, purchased or deployed here.

## 9. Initial nominal five-second portrait evaluation specification

This is a **blocked test specification**, not an executable deployment instruction. No approved production character, reference files or exact operator prompt are currently supplied.

| Setting | Proposed value / status |
| --- | --- |
| Character | Explicit approved character ID + immutable identity revision; values **UNVERIFIED / absent** |
| Inputs | Two approved images (face and full body), one approved 2–15-second voice/audio reference; specific IDs, bytes, consent and checksums **UNVERIFIED / absent** |
| Motion input | Not selected for this first minimal test; documented video mapping above remains separately untested |
| Prompt / dialogue | Operator's exact submitted wording; **UNVERIFIED / absent**. No invented identity or automatic prompt rewrite. |
| Canonical target | `short_edge: 768`, `aspect_ratio: "9:16"`, `duration_seconds: 5` |
| Seed / steps / shifts | 0 / 50 / video 12.0, audio 3.0 |
| Runtime / precision | Pinned SGLang source and original checkpoint above; native precision; `quality: "lossless"`; no acceleration approximations |
| Hardware / placement | Conditional H200:4, 16 physical cores, 512 GiB RAM, 256 GiB scratch; India compute and Mumbai routing |
| Output | Native MP4 audiovisual contract; actual artifact and human quality decision **UNVERIFIED** |

Canonical request **template only**; the three file paths and prompt are unresolved placeholders, not supplied assets:

```json
{
  "task": "ref2va",
  "prompt": "UNVERIFIED_OPERATOR_SUPPLIED_EXACT_PROMPT_AND_DIALOGUE",
  "conditions": [
    {"type": "image", "uri": "file:///work/h3/UNVERIFIED/inputs/face.png", "role": "reference"},
    {"type": "image", "uri": "file:///work/h3/UNVERIFIED/inputs/body.png", "role": "reference"},
    {"type": "audio", "uri": "file:///work/h3/UNVERIFIED/inputs/voice.wav", "role": "reference"}
  ],
  "target": {"short_edge": 768, "aspect_ratio": "9:16", "duration_seconds": 5},
  "seed": 0,
  "num_inference_steps": 50,
  "flow_shift": 12.0,
  "audio_flow_shift": 3.0,
  "quality": "lossless"
}
```

### Important portrait and duration alignment

The pinned [spatial resolver](https://github.com/sgl-project/sglang/blob/15d2cbcc90fc66b4d08745994cc707a45b067ffc/python/sglang/multimodal_gen/runtime/pipelines_core/stages/model_specific_stages/minimax_h3/resolved_plan.py) applies a 768×1344 soft area cap, then rounds each axis to a 32-pixel grid. Calculation for the target above resolves to **768×1344**, which is portrait **4:7**, not mathematically exact 9:16.

The pinned [temporal rule](https://github.com/sgl-project/sglang/blob/15d2cbcc90fc66b4d08745994cc707a45b067ffc/python/sglang/multimodal_gen/runtime/pipelines_core/stages/model_specific_stages/minimax_h3/time_request.py) rounds frames upward to `17n + 5`: 5×24 = 120 requested frames becomes **124 frames**, nominal video duration **5.166667 seconds**. The output validator expects the aligned frame count. These are source-derived calculations, **not measured outputs**.

Therefore this configuration cannot promise a native, exactly 5.000-second, exact-9:16 artifact. An exact delivery requirement would remain unresolved pending an explicitly approved export operation and preservation of its original output/recipe. No cropping, padding, retiming, trimming or re-encoding is performed or silently added here. The operator must later inspect actual dimensions, frame count, audiovisual timing and creative quality independently.

A fixed seed is traceable, but cross-GPU/kernel/software numerical repeatability is **UNVERIFIED**.

## 10. Existing production-memory boundary

No adapter or record is created. The locked CLI already supports `import-generation` with `prepared_shot_id`, exact `recipe`, typed `references_used`, `declared_differences` and `operational_metadata`; see [operator instructions](../README.md) and [locked implementation](../production_memory/store.py).

If a later step is separately authorized, the actual checkpoint/revision, inference commit, resolved environment, exact ordered condition mappings, effective shapes, seed/schedule/shifts and every output-affecting transformation belong in the new generation's recipe/settings/workflow data. Keep selected asset IDs/checksums and actual reference use distinct from planned inputs. Store actual charged cost when known, otherwise `UNKNOWN`; never record this estimate as an invoice.

Preserve original submitted prompt and recipe unchanged. Import the actual output as a new unreviewed generation linked to the prepared shot. Human review alone chooses APPROVED_RECIPE, REPAIR_CANDIDATE or REJECTED_RECIPE. Successful inference, transport validation, byte integrity and this research report cannot approve identity, motion, voice or final video quality. Motion approval remains independent.

## 11. Decision gates and remaining blockers

| Gate | Current result | Evidence needed before a configuration can be locked |
| --- | --- | --- |
| Exact original checkpoint inventory | **Verified publication / calculated** | Later lawful byte-level validation; no weights fetched here |
| Exact native inference source | **Pinned** | Keep full commit, not floating main or latest image |
| Installable reproducible environment | **UNVERIFIED** | Compatible Python patch, wheel/dependency closure, hashes, media tools, driver and immutable container digest |
| Original-precision H200 Ref2VA fit | **UNVERIFIED** | Exact-workload evidence; published FL2VA figures cannot be transferred |
| Allowed-territory full data path | **Blocked** | Evidence covering weights, input/output storage, routing, logs/caches and recipients, or explicit applicable license permission |
| Commercial/international use | **UNVERIFIED / restricted** | Applicable rights and intended customer territories, not a generic open-weight label |
| Modal account/payment | **UNVERIFIED / unresolved** | Authenticated entitlement and valid payment status; prior failed payment is not assumed resolved |
| Available credits and H200:4 India capacity | **UNVERIFIED** | Account-specific balance/quota/capacity; no allocation requested |
| Approved character/assets and prompt | **Absent** | Explicit operator-approved inputs; production library remains empty |
| Exact five-second 9:16 native delivery | **Not established** | Alignment mismatch resolved explicitly without rewriting history |
| Project creative quality / cost per clip | **UNVERIFIED** | Later authorized generation, measured billing/runtime and explicit human review |

The [Modal GPU guide](https://modal.com/docs/guide/gpu) requires a valid payment method. Step 3A's unresolved account/payment findings are carried forward; no authenticated balance or payment check was newly established in Step 3B.1. No credentials were read or printed. Public SKUs/prices and advertised credits do not prove usable account access.

**Configuration lock: NO-GO.** A checkpoint/source choice is possible, but the requested compliant, reproducible Modal configuration is not verified. The known US-backed durable-storage conflict is independently sufficient to block lock; the unresolved dependency environment is an additional blocker.

**Execution readiness: NO-GO.** No lawful complete deployment, verified runtime, usable account/payment evidence, India capacity or approved test inputs are established. This report authorizes no download, allocation, deployment or generation.

**Production readiness: UNVERIFIED.** Neither source inspection nor CPU arithmetic validates facial consistency, body proportions, natural motion, voice consistency, lip synchronization or acceptable AI artifacts. No production quality PASS is claimed.

**Stop point: Step 3B.1 complete as a research assessment. Step 3B.2 has not begun.**

## Appendix A. Complete selected file manifest

All paths are relative to the pinned local model root. The “digest” column is **LFS SHA-256** for the 29 weight files, and **Git blob SHA-1** for other files, explicitly labeled. Metadata digests are publisher-provided expectations, not proof of downloaded weights. The license text additionally has the locally calculated SHA-256 in section 8.

Source: [exact revision metadata with blob sizes/hashes](https://huggingface.co/api/models/MiniMaxAI/MiniMax-H3/revision/12253298adb81e36757eabebb81d2ba1c0cc70cc?blobs=true).

| Relative path | Bytes | Digest type | Expected digest |
| --- | ---: | --- | --- |
| `LICENSE` | 17,604 | Git blob SHA-1 | `c389b45855337ccec8ddeb389f4fe902abcd0b19` |
| `Ref2VA/audio_vae/config.json` | 1,973 | Git blob SHA-1 | `bc2a8dc3bfe9037e1f0e82e97f309019b6a398e6` |
| `Ref2VA/audio_vae/config.yaml` | 91 | Git blob SHA-1 | `4ad8704ca5bf410fb2f471978fe9537c98ca4aa0` |
| `Ref2VA/audio_vae/dac_activations.py` | 2,189 | Git blob SHA-1 | `234a4223d1fc7340f0dc450b7c7e286555c5065d` |
| `Ref2VA/audio_vae/dac_alias_free_act.py` | 835 | Git blob SHA-1 | `d39ca2802eec1bd98e31cb2065c088ac6b57c2b0` |
| `Ref2VA/audio_vae/dac_alias_free_filter.py` | 3,300 | Git blob SHA-1 | `ad025952f5ada1c57be051f8e6dc999267b58d36` |
| `Ref2VA/audio_vae/dac_alias_free_resample.py` | 1,740 | Git blob SHA-1 | `af4b2b44891ac10d5f4a544a73a0d1a5d3342637` |
| `Ref2VA/audio_vae/dac_attn_proj.py` | 3,317 | Git blob SHA-1 | `d3b9b1fcba4e8e2ab4ce323577a1f7321a9f7ab1` |
| `Ref2VA/audio_vae/dac_audio_vae.py` | 7,266 | Git blob SHA-1 | `b8b8c8b3ce0f2144b46663ea560bd1904b654925` |
| `Ref2VA/audio_vae/dac_bigvgan.py` | 7,102 | Git blob SHA-1 | `00d639800dbe91e91f1cef39f2642848622e47ff` |
| `Ref2VA/audio_vae/dac_utils.py` | 362 | Git blob SHA-1 | `b1d30c34fa506c62c338a9bb7e10816e3bbc32cb` |
| `Ref2VA/audio_vae/metadata.json` | 440 | Git blob SHA-1 | `db6aa0b9d2022da4b04f1f80fa2a5260231c5c83` |
| `Ref2VA/audio_vae/minimax_h3_audio_vae.py` | 3,532 | Git blob SHA-1 | `b03f1e5027888da226701e20c097053068e3e310` |
| `Ref2VA/audio_vae/model.safetensors` | 605,429,308 | LFS SHA-256 | `37dddc2f3e6d5d5139d823d5ea283bbf304dadcb885b1ccda818aa13dade5ea2` |
| `Ref2VA/model_index.json` | 707 | Git blob SHA-1 | `b6dd080b974d63e301a049cd09ffe45cbec5b58e` |
| `Ref2VA/processor/chat_template.json` | 5,499 | Git blob SHA-1 | `1081bacf1af7c7c6de4a585ce02cd0fd34e382da` |
| `Ref2VA/processor/merges.txt` | 1,671,839 | Git blob SHA-1 | `20024bfe7c83998e9aeaf98a0cd6a2ce6306c2f0` |
| `Ref2VA/processor/preprocessor_config.json` | 390 | Git blob SHA-1 | `2ea84a437d448ff71b08df68fdd949d5cc4ebb64` |
| `Ref2VA/processor/tokenizer.json` | 7,032,403 | Git blob SHA-1 | `c6cc1014128b19d1fc46b1d30a23e3b1d35db421` |
| `Ref2VA/processor/tokenizer_config.json` | 11,003 | Git blob SHA-1 | `204d76f78dac6dedc820418c30bf01145de78a21` |
| `Ref2VA/processor/video_preprocessor_config.json` | 385 | Git blob SHA-1 | `3ba673a5ad7d4d13f54155ecd38b2a94a6dac8fe` |
| `Ref2VA/processor/vocab.json` | 2,776,833 | Git blob SHA-1 | `4783fe10ac3adce15ac8f358ef5462739852c569` |
| `Ref2VA/text_encoder/chat_template.json` | 5,499 | Git blob SHA-1 | `1081bacf1af7c7c6de4a585ce02cd0fd34e382da` |
| `Ref2VA/text_encoder/config.json` | 1,474 | Git blob SHA-1 | `29e925092dee9f14278c53e7e7d876cea8a997bc` |
| `Ref2VA/text_encoder/merges.txt` | 1,671,839 | Git blob SHA-1 | `20024bfe7c83998e9aeaf98a0cd6a2ce6306c2f0` |
| `Ref2VA/text_encoder/model-00001-of-00014.safetensors` | 4,932,328,944 | LFS SHA-256 | `6b9dfbc930e505402ae9d7e5091a9d7d656cda5f34614f01cfe70bfb0cca27cb` |
| `Ref2VA/text_encoder/model-00002-of-00014.safetensors` | 4,875,990,528 | LFS SHA-256 | `d8bb44b4ff303fe76fe9e894022fb3dc71b15a2e716592790fe0e3c3e60478fa` |
| `Ref2VA/text_encoder/model-00003-of-00014.safetensors` | 4,875,990,552 | LFS SHA-256 | `54f22e8b3168f8dc962fac0d313607ebf52a12b433d4cf3098a0d82d9f042940` |
| `Ref2VA/text_encoder/model-00004-of-00014.safetensors` | 4,875,990,584 | LFS SHA-256 | `ad09c74d3c13ee29b5d0d84548fd8a3424a651564eaccd519946c296e59c557f` |
| `Ref2VA/text_encoder/model-00005-of-00014.safetensors` | 4,875,990,584 | LFS SHA-256 | `fc993c8a0e2a5b0570f383e1a95dc3a1281d1b224b6f3ee908f4827941e1dfc2` |
| `Ref2VA/text_encoder/model-00006-of-00014.safetensors` | 4,875,990,584 | LFS SHA-256 | `82f05620d1f718a90c362b221d6a184ff1a0f53301d706882d3df49695fa1974` |
| `Ref2VA/text_encoder/model-00007-of-00014.safetensors` | 4,875,990,584 | LFS SHA-256 | `fb91da8cb01ff4de3eef0eab1c3e769a734b3a1aafc61734068638a0d6c86934` |
| `Ref2VA/text_encoder/model-00008-of-00014.safetensors` | 4,875,990,584 | LFS SHA-256 | `431ca56535c8781944ce3801f5eb61c45531e853ecc5846d936ebaf4761b764f` |
| `Ref2VA/text_encoder/model-00009-of-00014.safetensors` | 4,875,990,584 | LFS SHA-256 | `3825e3f4302f4d2f7d76aa7430d2ce0864fde6b9e540a5806bf0d8e38e4d9f47` |
| `Ref2VA/text_encoder/model-00010-of-00014.safetensors` | 4,875,990,584 | LFS SHA-256 | `aded5a4d1d5e22dbd8b6f79266b6eb88c840411b09527c53917a1419ace22e2f` |
| `Ref2VA/text_encoder/model-00011-of-00014.safetensors` | 4,875,990,584 | LFS SHA-256 | `3820ffe8d8d6477f6fe8d614ef3c87abb264ee39accebf43a1507b970d80946f` |
| `Ref2VA/text_encoder/model-00012-of-00014.safetensors` | 4,875,990,584 | LFS SHA-256 | `05ad2d08ce71963121c9b03f1d9ec5d7641052f4b23c6c12b80d71065eb8e98e` |
| `Ref2VA/text_encoder/model-00013-of-00014.safetensors` | 4,875,990,584 | LFS SHA-256 | `b64f2289871261fdd1abbd3b78bcd66011b341de3dc8eeb2ed1a473ee7c8d95c` |
| `Ref2VA/text_encoder/model-00014-of-00014.safetensors` | 3,270,697,008 | LFS SHA-256 | `e45b6c9998c77ee5a6577f9f47bc76416c1d4d387169e50c4c9d3134ea51b13b` |
| `Ref2VA/text_encoder/model.safetensors.index.json` | 97,831 | Git blob SHA-1 | `b7f68f12031a25c81d72d46a284fe9e1daa448b8` |
| `Ref2VA/text_encoder/preprocessor_config.json` | 390 | Git blob SHA-1 | `2ea84a437d448ff71b08df68fdd949d5cc4ebb64` |
| `Ref2VA/text_encoder/tokenizer.json` | 7,032,403 | Git blob SHA-1 | `c6cc1014128b19d1fc46b1d30a23e3b1d35db421` |
| `Ref2VA/text_encoder/tokenizer_config.json` | 11,003 | Git blob SHA-1 | `204d76f78dac6dedc820418c30bf01145de78a21` |
| `Ref2VA/text_encoder/video_preprocessor_config.json` | 385 | Git blob SHA-1 | `3ba673a5ad7d4d13f54155ecd38b2a94a6dac8fe` |
| `Ref2VA/text_encoder/vocab.json` | 2,776,833 | Git blob SHA-1 | `4783fe10ac3adce15ac8f358ef5462739852c569` |
| `Ref2VA/tokenizer/merges.txt` | 1,671,839 | Git blob SHA-1 | `20024bfe7c83998e9aeaf98a0cd6a2ce6306c2f0` |
| `Ref2VA/tokenizer/tokenizer.json` | 7,032,403 | Git blob SHA-1 | `c6cc1014128b19d1fc46b1d30a23e3b1d35db421` |
| `Ref2VA/tokenizer/tokenizer_config.json` | 11,003 | Git blob SHA-1 | `204d76f78dac6dedc820418c30bf01145de78a21` |
| `Ref2VA/tokenizer/vocab.json` | 2,776,833 | Git blob SHA-1 | `4783fe10ac3adce15ac8f358ef5462739852c569` |
| `Ref2VA/transformer/config.json` | 604 | Git blob SHA-1 | `94cc6ca1254d9d04b3f7cc06a8c9fc05d0ded065` |
| `Ref2VA/transformer/model-00001-of-00013.safetensors` | 5,227,812,968 | LFS SHA-256 | `902d6ae787f6d394d0104c1ef3ce19528209715fd5b0292f09d4ef7ca19c8504` |
| `Ref2VA/transformer/model-00002-of-00013.safetensors` | 5,164,578,856 | LFS SHA-256 | `97b907e4d9b3ba533c820827ab4a03ec0d6be2a5cb8925a7e570de849ea8b183` |
| `Ref2VA/transformer/model-00003-of-00013.safetensors` | 5,164,578,872 | LFS SHA-256 | `fbdf425e351622103419d8f1ddf50f2515917235588849afb365967615141f55` |
| `Ref2VA/transformer/model-00004-of-00013.safetensors` | 5,164,578,896 | LFS SHA-256 | `3831e9ff2640a93e3601d957c81640cc6ba7aa317dc7eae1d6ac3e2428767db3` |
| `Ref2VA/transformer/model-00005-of-00013.safetensors` | 5,164,578,896 | LFS SHA-256 | `ec7c6bdd26985a7ac6c83a563d5d4ad6fd961c51a2e5eeabeaaa3b45b6053e1a` |
| `Ref2VA/transformer/model-00006-of-00013.safetensors` | 5,164,578,896 | LFS SHA-256 | `536c4fe01ffdeaca8f28d8df8c53cd7deb62942ec630aa1f058d0423db4438a7` |
| `Ref2VA/transformer/model-00007-of-00013.safetensors` | 5,164,578,896 | LFS SHA-256 | `c7b80189722b211af43bf04066ea98ef5ca5bc4f1f13d3b06444d4c30aafead7` |
| `Ref2VA/transformer/model-00008-of-00013.safetensors` | 5,164,578,896 | LFS SHA-256 | `1a7da8bb7477d27cfcc03bd7ff81b3be015411e74006da6e542ce4ce32f7ecb4` |
| `Ref2VA/transformer/model-00009-of-00013.safetensors` | 5,164,578,896 | LFS SHA-256 | `33f44f03128b6d47e3c17a12d3d6f9c67a06b2facdb18a7f2b2121312ba43909` |
| `Ref2VA/transformer/model-00010-of-00013.safetensors` | 5,164,578,896 | LFS SHA-256 | `adb8df74dcffebed919e15ca1e99f6a21f738ac3dbcb111f27168d9b1f03a304` |
| `Ref2VA/transformer/model-00011-of-00013.safetensors` | 5,164,578,896 | LFS SHA-256 | `7175cdde6953c234ba0f518e81628ae4ed97790e1eaadabaf1783bddba030c90` |
| `Ref2VA/transformer/model-00012-of-00013.safetensors` | 5,164,578,896 | LFS SHA-256 | `1c5c0bf33ab63e018e5923afaa8ce0dbb0feb07dbda1671605b11b99192450b6` |
| `Ref2VA/transformer/model-00013-of-00013.safetensors` | 4,242,305,176 | LFS SHA-256 | `572e060b9b727bba6ee6c639e988d74978adfbf94f8bac9aa8e7f5bde88c1ec7` |
| `Ref2VA/transformer/model.safetensors.index.json` | 38,323 | Git blob SHA-1 | `89d6b0862f66080854b239ad7a0b50c31a6de986` |
| `Ref2VA/video_vae/attention.py` | 5,785 | Git blob SHA-1 | `0443bd31cefe7bd5022aa7f36fbc6aced9fdd84f` |
| `Ref2VA/video_vae/base_module.py` | 9,520 | Git blob SHA-1 | `b13137b8d163afea25c235beef1476039d7f6c0e` |
| `Ref2VA/video_vae/config.json` | 1,807 | Git blob SHA-1 | `20f91e40ea9bc24c21a0e757715f93acf49eb841` |
| `Ref2VA/video_vae/conv.py` | 4,487 | Git blob SHA-1 | `f10f5002b13bfa46c8eb9a9b4ba8d88bc891a517` |
| `Ref2VA/video_vae/flash.py` | 5,763 | Git blob SHA-1 | `40b7cac47cabc3755c8c06dc620c689418cb769d` |
| `Ref2VA/video_vae/func.py` | 5,840 | Git blob SHA-1 | `f142c48a932430b67d77164a6bfba3f61102ac3d` |
| `Ref2VA/video_vae/klvae.py` | 48,594 | Git blob SHA-1 | `3e66f174c2c82600b6bc924ede9fb3fb068d1f3e` |
| `Ref2VA/video_vae/minimax_h3_video_vae.py` | 5,123 | Git blob SHA-1 | `231d9c77a7a3dc74de007c29332cfe92e3782f7d` |
| `Ref2VA/video_vae/norm.py` | 10,686 | Git blob SHA-1 | `00a96b83c6ee3f78cf75873e46d96be5d50879a6` |
| `Ref2VA/video_vae/normalize.py` | 1,200 | Git blob SHA-1 | `fd4038037c22d9c7b2e375e455e975ef4c56db7b` |
| `Ref2VA/video_vae/parallel.py` | 12,997 | Git blob SHA-1 | `e63b13c9b20738d4a2835e8fde4504a8145e121f` |
| `Ref2VA/video_vae/source/config.json` | 1,164 | Git blob SHA-1 | `fb5105116e094aface836f5182b126bb4fbdc699` |
| `Ref2VA/video_vae/source/model.safetensors` | 10,415,548,320 | LFS SHA-256 | `5f0c2e161d895a9fee7645ca32d4a7e3a22b90cacfcbeba62ec999cdbbefe0d3` |
| `Ref2VA/video_vae/utils.py` | 764 | Git blob SHA-1 | `89c13d28758834b1fa8a1cd69018ec00807402f6` |
| `Ref2VA/video_vae/vae_cnn.py` | 8,836 | Git blob SHA-1 | `40a7917a1144162372f53328753f00e2f4c40a20` |
| `Ref2VA/video_vae/vae_module.py` | 1,884 | Git blob SHA-1 | `6f2bf8d091c35eba2c4b6e92ee0038c0bfc9f137` |
| `Ref2VA/video_vae/vae_processor.py` | 8,369 | Git blob SHA-1 | `0f2611987b6b0a0bfde2a3192121eede32dc9d8d` |
| `Ref2VA/video_vae/vae_vit.py` | 13,490 | Git blob SHA-1 | `9021bcdd1dd2120ef5d0f7e0d0521199dbc1d3f9` |
| `model_index.json` | 2,936 | Git blob SHA-1 | `454be19164878173a962c39c81633e4377880fca` |

Manifest verification: **83 unique paths**, **29 LFS weight files**, **144,051,203,153 bytes**. All 14 text-encoder and 13 transformer index shard names match this inventory.

## Appendix B. Declared dependency constraints at the selected SGLang commit

The lists below preserve the selected source's project dependencies and diffusion extra. They are source declarations, **not a resolved lock file**. Unpinned packages, ranges and transitive dependencies remain **UNVERIFIED**. Platform markers are significant; do not combine alternatives from different CPU architectures.

Source: [pinned Python project metadata](https://raw.githubusercontent.com/sgl-project/sglang/15d2cbcc90fc66b4d08745994cc707a45b067ffc/python/pyproject.toml). Its default package index is PyPI. The Dockerfile separately selects the CUDA wheel index; that is another reason source declarations alone are insufficient for a complete environment.

### Core direct dependencies

```text
aiohttp
anthropic>=0.20.0
apache-tvm-ffi==0.1.11
av==16.1.0 ; sys_platform == 'linux' and (platform_machine == 'aarch64' or platform_machine == 'arm64' or platform_machine == 'armv7l')
blobfile==3.0.0
build
compressed-tensors==0.18.0
cuda-python>=13.0
cuda-tile==1.6.0rc5
datasets
decord2 ; sys_platform == 'linux' and (platform_machine == 'aarch64' or platform_machine == 'arm64' or platform_machine == 'armv7l')
distro
easydict
einops
fastapi
flash-attn-4>=4.0.0b18
flashinfer_python[cu13]==0.6.18
gguf
humming-kernels[cu13]==0.1.12
interegular
IPython
kernels>=0.14.1,<0.15
llguidance>=1.7.6,<2.0.0
mistral_common>=1.11.5
modelscope
msgspec
ninja
numba==0.65.1
numpy
nvidia-cutlass-dsl[cu13]==4.6.2
nvidia-mathdx==25.6.0
nvidia-ml-py
openai==2.6.1
openai-harmony==0.0.4
orjson
outlines==0.1.11
packaging
partial_json_parser
pillow
prometheus-client>=0.20.0
psutil
py-spy
pybase64
pydantic
python-multipart
pyzmq>=25.1.2
quack-kernels==0.6.4
requests
scipy
sentencepiece
setproctitle
sgl-deep-ep==0.1.2
sgl-deep-gemm==0.1.7
sglang-kernel==0.4.6.post1
smg-grpc-servicer>=0.5.0
soundfile==0.13.1
tiktoken
tilelang==0.1.12
timm==1.0.16
tokenizers==0.22.2
tokenspeed_mla==0.1.8
tomli ; python_version < '3.11'
torch==2.13.0
torch_memory_saver>=0.0.9.post1
torchaudio==2.11.0
torchcodec==0.15.0 ; sys_platform != 'linux' or (sys_platform == 'linux' and platform_machine != 'aarch64' and platform_machine != 'arm64' and platform_machine != 'armv7l')
torchvision
tqdm
transformers==5.12.1
uvicorn
uvloop
watchfiles
xgrammar==0.2.1
xxhash
zstandard
```

### Diffusion extra

```text
addict==2.4.0
av==16.1.0
cache-dit==1.3.0
cloudpickle==3.1.2
diffusers==0.37.0
imageio==2.36.0
imageio-ffmpeg==0.5.1
moviepy>=2.0.0
msgpack
nvidia-modelopt
opencv-python-headless==4.10.0.84
PyYAML==6.0.1
remote-pdb==2.1.0
runai_model_streamer>=0.15.7
scikit-image==0.25.2
st_attn==0.0.7 ; platform_machine != 'aarch64' and platform_machine != 'arm64'
trimesh>=4.0.0
vsa==0.0.4 ; platform_machine != 'aarch64' and platform_machine != 'arm64'
websockets
xatlas
```

Torch/torchaudio/torchvision resolution, binary ABI compatibility and availability on the proposed x86-64 H200 container must be established without silently changing this record. No install command is presented as verified.

## Appendix C. Research-only integrity verification

The repository root was checked before editing. A pre-change SHA-256/size/modification-time inventory covered all **46 existing non-Git files**, including ignored local storage/caches. Post-write comparison found **all 46 unchanged**, **no removed files**, and **only this report added**. The production database was inspected read-only with SQLite immutable mode, without initializing the application or writing journal files.

Production baseline: `library/memory.sqlite3`, **16,384 bytes**, SHA-256 `d02af1c627d20961d0453940aaac722a8b31c4c977215e088e4864daaedd1e1f`; **0 production records and 0 stored media files**.

Actual verification results:

- Manifest: **83 unique paths**, **29 weight files**, **144,051,203,153 bytes**; digest lengths valid; all 27 indexed text-encoder/transformer shards present.
- Request template: **1 JSON block parsed successfully**, task `ref2va`.
- Independent decimal cost arithmetic: **$0.0120579200/second**, **$43.408512/hour**, matching section 7.
- Independent source-rule arithmetic: **768×1344**, **124 frames**, **5.166667 seconds**, matching section 9.
- Workspace preservation: **46/46 existing files unchanged** by SHA-256, size and modification time; only `docs/step3b1-minimax-configuration.md` added.
- Production: **0 records**, **0 media files**; database SHA-256 matches the baseline above.

These are documentation/integrity checks only. No application tests, package installation, model loading or GPU inference were performed for this document-only change.


