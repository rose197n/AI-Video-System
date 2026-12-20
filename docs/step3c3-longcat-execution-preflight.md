# Step 3C.3 — LongCat execution preflight

**Evidence checked: 14 December 2026, Asia/Calcutta.** Starting research: [Step 3B.2, LongCat section](../step3b2-model-validation-preparation.md#53-longcat-video-avatar-16). Working directory and Git root verified as `C:\Users\ctrld\OneDrive\Documents\AI-Video-System`.

**LongCat Video Avatar 1.6 is the locked primary testing candidate; Modal is the infrastructure. MiniMax H3 remains on hold.** This report does not approve a production model or authorize expenditure.

## 1. Execution decision

**NO-GO for execution now.** A source-pinned, unquantized test is specified below, but approved operator assets, a complete runnable commercial-compatible environment, a LongCat-specific live controller and explicit budget approval are missing.

| Area | Evidence-based decision |
| --- | --- |
| Checkpoint / inference source | **PASS for identification** — exact original files/revisions, official runner and released adapter recipe identified |
| Core runtime compatibility | **Documented candidate** — Python 3.10, Torch 2.6/cu124, FA2 and ONNX Runtime/cuDNN9 align; full dependency closure and executable image are **UNVERIFIED** |
| Single H200 | **Plausible, unverified** — one-process context parallelism is source-supported; exact native portrait peak VRAM/RAM/time has not been measured |
| Native 12 s / 9:16 | **Requires declared delivery handling** — four segments produce 333-frame work; a 9:16 input selects 736×1248 native output, not exact 9:16 |
| Main model commercial terms | **Permissive documented terms** — MIT release; separately identified Whisper and Kim terms |
| Complete runtime commercial clearance | **NOT CLEARED** — standard audio-separator dependency resolution includes noncommercial diffq; an MDX-only dependency closure is not yet verified |
| Budget | **Propose $12 gross maximum**, one attempt, not approved; no matching original-BF16 H200 runtime measurement |
| Controller | Existing safety concepts reusable; existing H3-specific controller is **not a LongCat adapter** |
| Actual execution / creative quality | **Not tested** — no GPU, weights, cloud build, generation or expenditure |

The new runtime/dependency findings below refine Step 3B.2 rather than reopening model selection.

## 2. Exact checkpoint and complete required model components

### Pinned repositories

| Component | Exact source / revision |
| --- | --- |
| Avatar original BF16 + both released LoRAs + scheduler + bundled audio components | [meituan-longcat/LongCat-Video-Avatar-1.6](https://huggingface.co/meituan-longcat/LongCat-Video-Avatar-1.6/tree/acfc628244201fc53fb6fe8a8903c5bac9bdf68f) at **`acfc628244201fc53fb6fe8a8903c5bac9bdf68f`** |
| Shared text encoder, tokenizer, VAE | [meituan-longcat/LongCat-Video](https://huggingface.co/meituan-longcat/LongCat-Video/tree/03b55529b1d1d4045f5fbe14d65c8c6e8116b278) at **`03b55529b1d1d4045f5fbe14d65c8c6e8116b278`** |
| Inference implementation | [Official LongCat-Video source](https://github.com/meituan-longcat/LongCat-Video/tree/58eb336edc5c8c63389838727e40b8c18434e54e) at **`58eb336edc5c8c63389838727e40b8c18434e54e`** |
| Whisper provenance cross-check | [openai/whisper-large-v3](https://huggingface.co/openai/whisper-large-v3/tree/06f233fe06e710322aca913c1bc4249a0d71fce1) at **`06f233fe06e710322aca913c1bc4249a0d71fce1`** |

Select only these model groups:

| Group | Selection | Files | Bytes |
| --- | --- | ---: | ---: |
| Avatar | `base_model/**`, `loraA/lora.safetensors`, `loraB/lora.safetensors`, `scheduler/scheduler_config.json` | 11 | 36,752,318,571 |
| Shared components | `text_encoder/**`, `tokenizer/**`, `vae/**` from the base repo | 13 | 23,252,742,299 |
| Whisper | One `model.safetensors`, configs, processor/tokenizer files and bundled README; exact list in Appendix A | 12 | 3,091,541,593 |
| Vocal separator | `Kim_Vocal_2.onnx` plus `download_checks.json`, `mdx_model_data.json`, `vr_model_data.json` | 4 | 66,792,763 |
| **Selected model subset** | **No redundant weight formats or unrelated DiT** | **40** | **63,163,395,226** |

This is **58.8255 GiB** of model/component files. Source code, license notices, container layers, package caches and scratch are additional. The more precise total replaces Step 3B.2's subtotal that excluded remaining Whisper metadata. Sizes and LFS SHA-256 identifiers were read from public repository metadata, **not downloaded weight bytes**.

Do not select `base_model_int8`, the foundational base repo's `dit/`, unrelated LoRAs, Flax/PyTorch duplicate Whisper formats, FP32 duplicate Whisper shards, publisher sample videos or community premerged/quantized checkpoints.

The 12 selected bundled Whisper files match the upstream pinned repository's **sizes and available LFS SHA metadata**. This establishes metadata provenance, not a local binary verification. Kim ONNX identity is **`ce74ef3b6a6024ce44211a07be9cf8bc6d87728cc852a68ab34eb8e58cde9c8b`**, 66,759,214 bytes. Whisper Safetensors identity is **`a8e94b85976e5864ba3e9525c7e6c83b2a1eca42d4b797a0c7c24d778e40fd95`**, 3,087,130,976 bytes.

### Required local layout for the official loader

Future paths, not directories created in this step:

```text
/models/
  LongCat-Video/
    text_encoder/
    tokenizer/
    vae/
  LongCat-Video-Avatar-1.6/
    base_model/
    scheduler/
    loraA/lora.safetensors
    loraB/lora.safetensors
    whisper-large-v3/
    vocal_separator/
```

The official runner locates shared components relative to `checkpoint_dir/../LongCat-Video`. Preserve that sibling layout; revision labels belong in a separate immutable manifest so a renamed folder does not break lookup. Include code/model cards and applicable notices alongside the manifest.

## 3. Quality-first inference configuration

Selected entry point: [run_demo_avatar_single_audio_to_video.py](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/run_demo_avatar_single_audio_to_video.py).

| Setting | Exact proposed value / source behavior |
| --- | --- |
| Task | **Speech-image-to-video**, `--stage_1 ai2v` |
| Release | `--model_type avatar-v1.6`; runner internally selects the compatible v1.5 architecture, not v1.5 release weights |
| Precision | Original **BF16 DiT**, BF16 text encoder and VAE as loaded by the runner; preserve native Whisper/separator loading behavior |
| Distillation | **Released eight-step DMD/OPSD mix**, `--use_distill --mix_steps 4 --mix_alpha 1.0` |
| LoRAs | Both original DMD `loraA` and OPSD `loraB`; first four steps DMD, remaining steps OPSD under the released mix |
| Effective inference steps | **8 per segment**; pass `--num_inference_steps 8`; source forces eight when this release/distillation path is selected |
| Effective text / audio guidance | **1.0 / 1.0**, source-enforced for this path; specify explicitly |
| Scheduler | Released `FlowMatchEulerDiscreteScheduler`, config shift **7**, native distilled sigma construction |
| Resolution | Highest published runner mode **720p**, image-selected native bucket; not a 1080p/2K claim |
| FPS / chunk frames / overlap | **25 / 93 / 13** |
| Segments | **4**, adding 80 new frames for each continuation |
| Reference anchor | `--ref_img_index 10 --mask_frame_range 0` |
| KV cache / HF enhancement | With `mix_steps=4`, runner passes continuation KV cache **off** and `enhance_hf=False`; no invented quality-enhancement pass |
| Seed | Stock runner hardcodes **42 + global rank**; single process uses **42**; no nonexistent `--seed` option |
| Topology | `--nproc_per_node=1 --context_parallel_size 1` |
| Attention | Original model config: **FA2 on**, FA3/xformers/BSA off |
| Quantization | No `--use_int8`, no `--use_fp8`; no quantized attention or premerged community weights |
| Compilation | Do not enable `--compile_dit` or `--compile_vae`; see helper caveat below |
| Output | Stock native H.264/yuv420p MP4, CRF **16**, preset **medium**, AAC soundtrack from the original supplied audio |

**Unquantized is not synonymous with non-distilled.** The intended 1.6 release includes the two trained adapters. Removing them, changing to arbitrary 50-step inference or choosing a creator's three-step preset would create a different baseline. The original model and full intended schedule are retained.

The source's default CLI mix is 3/0.5; those defaults are overridden explicitly. `--lora_path loraB/lora.safetensors` follows the published command, but the mixed path loads both fixed filenames and does not use that single-adapter merge setting. The model uses a native distilled schedule; no manually invented sigma sequence is supplied.

The stock runner also supplies a fixed negative prompt, performs pipeline prompt cleanup and uses its own conditioning preprocessing. Preserve the submitted prompt unchanged in the future recipe and record these source-defined effective transformations. They are not operator approvals or automatic prompt optimization.

Pinned [pipeline](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/longcat_video/pipeline_longcat_video_avatar.py) and [scheduler config](https://huggingface.co/meituan-longcat/LongCat-Video-Avatar-1.6/blob/acfc628244201fc53fb6fe8a8903c5bac9bdf68f/scheduler/scheduler_config.json) establish these behavior details.

### Exact portrait geometry — newly resolved

For a **9:16 reference**, the pipeline compares height/width **16/9** to its bucket keys. One GPU selects context split **1×1**, hence spatial factor **16**; `720p` selects `ASPECT_RATIO_960`. Its nearest key is **1.70**, yielding **height 1248, width 736**.

Thus native output is **736×1248**, aspect **23:39**, not exactly 9:16. The pipeline's default reference preprocessing uses a crop to that bucket, so the operator must inspect reference framing and leave safe space around the face/body/hands. The landscape constants in the runner's text-only branch do not prohibit portrait AI2V.

This was verified with a CPU-only extraction of literal bucket data and arithmetic, without importing Torch or executing inference. Sources: [bucket table](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/longcat_video/utils/bukcet_config.py), [pipeline geometry resolver](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/longcat_video/pipeline_longcat_video_avatar.py), [context split](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/longcat_video/context_parallel/context_parallel_util.py).

**Proposed exact 9:16 delivery:** retain full native height and display-crop to **702×1248**. Remove **16 pixels left / 18 right**, which fits even-pixel 4:2:0 crop units. No upscaling, frame interpolation or lower-resolution generation. This changes visible framing and requires explicit operator acceptance.

A possible delivery method is H.264 SPS cropping via FFmpeg `h264_metadata` with video stream copy, avoiding a second lossy video encode. It is documented as a bitstream metadata operation; **compatibility and actual decoded dimensions on the eventual file/target player remain UNVERIFIED**. Do not claim it is already a validated delivery workflow. [FFmpeg H.264 metadata cropping](https://ffmpeg.org/ffmpeg-bitstream-filters.html#h264_005fmetadata).

### Twelve seconds — workload and delivered duration are different

Four segments produce:

`93 + 3 × (93 − 13) = 333 frames = 13.32 seconds at 25 fps`.

The source processes/pads separated audio to **14.32 seconds** for conditioning context, while retaining the **original speech file** for final audio. Its FFmpeg export caps video at the generated duration and uses `-shortest`. With an exactly 12-second audio file, nominal output is therefore audio-limited to around 12 seconds.

AAC padding, packet/mux behavior and decoded frame count remain unverified. Final acceptance must check **300 displayed video frames at 25 fps**, a 12-second video timeline and soundtrack start/end alignment. Do not claim four segments means an already verified exact 12-second MP4. The official mux may omit surplus generated frames; preserve its returned native MP4 and record the 333-frame workload separately. [Pinned export helper](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/longcat_video/audio_process/torch_utils.py).

## 4. Runtime and hardware

### Proposed compatible runtime

Keep a separate LongCat environment; do not inherit H3's CUDA13/Torch2.15 runtime.

| Layer | Proposed exact/source value | Evidence / remaining limit |
| --- | --- | --- |
| Platform | Linux amd64, Ubuntu **22.04**, Python **3.10** | Official setup uses Python 3.10; exact Python patch/final image unresolved |
| CUDA / cuDNN | CUDA **12.4.1**, Torch cuDNN **9.1.0.70** | Torch wheel metadata declares CUDA runtime12.4.127 and cuDNN9; actual host driver unverified |
| Torch family | **torch 2.6.0+cu124**, **torchvision 0.21.0+cu124**, **torchaudio 2.6.0** from cu124 index | Vision/audio metadata require Torch2.6.0; compatible version family |
| Model stack | **Transformers4.41.0**, **Diffusers0.35.1**, **NumPy1.26.4** | Upstream direct pins |
| Attention | **flash-attn2.7.4.post1**, original config FA2 | Supports Hopper BF16; installed wheel/compiler compatibility untested |
| Audio | **audio-separator0.30.2**, **librosa0.11.0**, **onnxruntime-gpu1.20.2**, **onnx1.18.0**, **soundfile0.13.1** | Upstream direct pins; full dependency/licensing issues below |
| Media | **av12.0.0**, **imageio2.37.0**, **imageio-ffmpeg0.6.0**, system FFmpeg/ffprobe | Actual FFmpeg build, x264/filter availability and final version unverified |
| Auxiliary runtime | SciPy1.15.3, scikit-image0.25.2, scikit-learn1.6.1, soxr0.5.0.post1, sympy1.13.1 | Direct pins; complete closure not locked |

[Official setup](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/README.md), [base requirements](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/requirements.txt), [avatar requirements](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/requirements_avatar.txt).

ONNX Runtime's official compatibility table identifies **1.20.x with CUDA12.x / cuDNN9**, compatible with Torch >=2.4. The runner imports Torch before constructing the separator's ONNX session. Do not copy a newer ORT `preload_dlls` API into 1.20.2; that convenience API was added later. [ORT CUDA compatibility](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html).

CUDA12.4 Update1's native Linux driver baseline is **550.54.15**; CUDA minor-version compatibility has separate rules. Modal's actual assigned host driver is not known without allocation. [CUDA12.4.1 release notes](https://docs.nvidia.com/cuda/archive/12.4.1/cuda-toolkit-release-notes/index.html). FA2 is retained because it is the original pinned configuration; the publisher's optional FA3 performance advice is not silently applied. [FA2 release](https://github.com/Dao-AILab/flash-attention/tree/v2.7.4.post1).

The source includes an independently decorated `torch.compile` helper in the audio utilities. Omitting the DiT/VAE compile flags does not prove no helper can ever compile. Reachability/cold overhead for this single-person route must be checked in the resolved environment.

### Immutable base identified; executable runtime not yet locked

Public NVIDIA metadata identifies `12.4.1-cudnn-devel-ubuntu22.04`:

- Multi-architecture digest: **`sha256:622e78a1d02c0f90ed900e3985d6c975d8e2dc9ee5e61643aed587dcf9129f42`**.
- Linux amd64 digest: **`sha256:0a1cb6e7bd047a1067efe14efdf0276352d5ca643dfd77963dab1a4f05a003a4`**.
- Advertised amd64 compressed size: **4,782,558,336 bytes**.

Base candidate:

`nvidia/cuda@sha256:0a1cb6e7bd047a1067efe14efdf0276352d5ca643dfd77963dab1a4f05a003a4`

[Official NVIDIA image metadata](https://hub.docker.com/v2/repositories/nvidia/cuda/tags/12.4.1-cudnn-devel-ubuntu22.04). No layers were pulled.

This is **not a final inference image**. Python patch, complete transitive dependency lock, FFmpeg/system package builds and final executable image digest remain **UNVERIFIED**. No image was built.

### Concrete dependency blockers

1. The upstream avatar requirements contain **`libsndfile1==0.0.1`** and **`tritonserverclient==0.0.6`**. Exact public PyPI metadata endpoints returned **404**. No documented alternative index was selected. Consequently a standard installation of the file is not established as reproducible. `libsndfile1` also resembles a system-library name; do not silently treat it as an installed Python package or substitute an unrelated wheel.
2. `audio-separator0.30.2` declares **`diffq>=0.2`** for Linux. The available `diffq0.2.4` is **CC-BY-NC4.0**, an actual commercial-use concern, not a hypothetical one.
3. Many transitive versions are not pinned. Transformers requires `huggingface-hub<1.0,>=0.23.0`; Diffusers requires >=0.34.0, giving an overlapping range but not a lock. Tokenizers must remain in the Transformers-compatible range. Do not resolve current newest packages indiscriminately.
4. The official runner uses **Kim MDX**, while audio-separator supports several architectures. The inspected MDX module does not directly import diffq, so an inference-only MDX dependency closure **may** avoid it. A complete recursive import/runtime check has not established that closure. No dependency was removed or source patched in this step.
5. The separator can fetch model-list/configuration files if absent. All three supplied JSON files and local Kim weights must be present and verified. GPU execution should have network blocked; missing assets must fail, not download silently.

Before execution, produce a tested inference-only dependency manifest that resolves the unavailable declarations and excludes noncommercial unused components, or obtain applicable permission. This changes environment packaging, not model precision or sampling. Do not call the stock full requirements commercially cleared.

### Single-H200 feasibility and alternatives

**Initial proposal:** one H200 (~141 GB nominal VRAM), **8 physical CPU cores**, **256 GiB RAM**, **128 GiB model/cache storage**, **192 GiB scratch**. These are planning allocations, not measured minimums.

The 58.8255 GiB file subset is not a VRAM estimate. Models are cast/loaded differently; LoRAs, Whisper, ONNX arenas, references, attention activations and decode buffers add memory. Stock `pipe.to(device)` moves core components to the GPU. **No H3-style encoder offload option is assumed for this runner.** No undocumented CPU-offload flag is supplied.

Source supports world size/context size1 and a one-GPU VAE decode path. That establishes a code path, **not proof this 720p portrait workload fits H200**. Actual peak VRAM/RAM, available disk, model-load speed and H200 stock remain unverified.

The publisher's **two-process/context-size 2** examples are the documented alternative topology. Context parallelism divides work/activations; it does not imply DiT weights are sharded or that two 80 GB cards behave like one 160 GB card. A proposed two-H200 allocation would require its own capacity validation, controller and budget approval. Do not allocate a second GPU automatically.

Independent 1.6 execution evidence already recorded in Step 3B.2 uses a loaded RTX5090, modified/premerged/INT8-attention presets and upscaled presentation. It does not validate this original BF16 H200 command, fit, latency or native quality. No clean matching runtime benchmark was found in this targeted preflight. [Creator's exact test caveats](https://github.com/meituan-longcat/LongCat-Video/issues/163).

## 5. Commercial licensing and territory

| Required component | Evidence and conclusion |
| --- | --- |
| LongCat 1.6 weights and official code | Publisher releases main weights/code under **MIT**; commercial use allowed subject to notice preservation; no H3-style territory exclusion identified |
| Shared LongCat text/tokenizer/VAE package | Pinned base card/code identifies MIT; retain separately inherited component notices |
| UMT5 origin | **Apache2.0** upstream; retain its notices, not a blanket relabeling as MIT |
| Wan-derived VAE/code origin | **Apache2.0** upstream; preserve notices |
| Bundled Whisper large-v3 | Pinned upstream card specifies **Apache2.0** weights; selected bundled metadata matches upstream. Whisper code and weight-card terms must not be conflated |
| Kim_Vocal_2.onnx | Author's public reply explicitly permits commercial use. Preserve named model/hash and permission evidence; do not invent an MIT/SPDX grant |
| audio-separator0.30.2 | Package **MIT**, but its declared Linux diffq dependency is noncommercial; package headline alone does not clear the closure |
| diffq0.2.4 | **CC-BY-NC4.0**; do not include/use it as if commercially cleared |
| Torch/TorchVision/TorchAudio, FlashAttention | BSD-family licensing; retain exact artifact notices |
| Transformers, Diffusers, ONNX/ONNX Runtime | Apache2.0 or MIT component terms; retain notices and exact versions |
| FFmpeg/libx264 | Build-specific LGPL/GPL obligations; commercial execution is not automatically forbidden, but exact binary/distribution notices must be recorded |
| NVIDIA CUDA/cuDNN | Proprietary SDK/library terms apply; not covered by LongCat MIT. Preserve applicable notices/terms |

Sources: [pinned LongCat MIT license](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/LICENSE), [avatar weight card](https://huggingface.co/meituan-longcat/LongCat-Video-Avatar-1.6/blob/acfc628244201fc53fb6fe8a8903c5bac9bdf68f/README.md), [UMT5 card](https://huggingface.co/google/umt5-xxl), [Wan license](https://github.com/Wan-Video/Wan2.1/blob/main/LICENSE.txt), [Whisper pinned card](https://huggingface.co/openai/whisper-large-v3/blob/06f233fe06e710322aca913c1bc4249a0d71fce1/README.md), [Kim author's permission](https://github.com/KimberleyJensen/kmdx-net_music-source-separation/issues/3#issuecomment-5959739555), [audio-separator exact metadata](https://pypi.org/pypi/audio-separator/0.30.2/json), [diffq0.2.4 metadata](https://pypi.org/pypi/diffq/0.2.4/json), [diffq license](https://github.com/facebookresearch/diffq/blob/main/LICENSE), [FFmpeg legal terms](https://ffmpeg.org/legal.html), [CUDA terms](https://docs.nvidia.com/cuda/eula/index.html).

**Conclusion:** the selected main model has documented commercial-compatible terms and no identified geographic exclusion. **Complete runtime clearance remains unresolved because the default dependency closure is not cleared.** Do not transfer MiniMax's territorial restriction to LongCat, and do not mistake LongCat's MIT license for a blanket license over its dependencies or operator image/audio rights.

For this proposal use Modal's **global placement (`region=None`)**, with no paid region-pinning multiplier. This is a proposed placement choice for operator review, not a claim about where a future container will actually run. If the operator requires India-only processing, the cost and resource request must be revised explicitly.

## 6. Required operator inputs

All inputs below remain **UNRESOLVED**; nothing is fabricated or automatically approved.

| Input | Exact requirement |
| --- | --- |
| Character identity | Registered character ID, immutable identity revision, approval evidence and intended adult female fitness-influencer identity |
| Image | Approved high-quality photorealistic still, original file, stable asset ID and SHA-256; one clearly visible subject, clear face, intended physique, outfit, scene and camera framing |
| Composition | A 9:16 source with adequate crop safety for native 736×1248 and proposed 702×1248 delivery; higher-resolution original such as 1080×1920 preferred; approve visible face/body/hands after framing |
| Speech audio | Approved **exact12.000-second** clean single-speaker file, stable asset ID/hash and usage rights; recommended PCM WAV48kHz mono,16/24-bit,576,000 samples |
| Dialogue | Exact transcript, language, pronunciation and delivery, matching the actual approved waveform; no TTS or voice-cloning stage included |
| Instructions | Exact operator-written scene, expression, movement, camera and lighting directions; say whether torso/full-body and hands must remain visible |
| Delivery choice | Explicit acceptance of the native/delivery geometry distinction and crop; no silent upscale, stretch or portrait substitution |
| Budget | Explicit one-attempt approval of the final plan fingerprint and **proposed $12 gross ceiling**, after technical/license gates close |

The model uses supplied speech for timing and the final soundtrack. The stock pipeline separates/resamples speech to **16 kHz mono** for conditioning, disables its optional loudness normalization for1.6, and muxes the original audio file. These are source-defined transformations to record. A separate “voice reference” does not synthesize speech; the approved **spoken performance itself** is required.

The single-person runner consumes image, prompt and speech. No verified motion-reference input or independent face/body identity constraint is selected. Natural blinking, gestures, mouth shape and stable proportions are evaluation goals, not hard guarantees.

### Future input JSON — template only

```json
{
  "prompt": "UNRESOLVED_EXACT_OPERATOR_SCENE_EXPRESSION_MOVEMENT_CAMERA_INSTRUCTIONS",
  "cond_image": "/inputs/UNRESOLVED/approved-female-reference.png",
  "cond_audio": {
    "person1": "/inputs/UNRESOLVED/approved-speech-12s.wav"
  }
}
```

Keep the dialogue transcript, character/revision IDs, approvals and asset hashes in the future recipe/shot metadata. They are not invented extra conditioning fields.

## 7. Future generation and delivery commands — NOT RUN

These are source-based templates. The LongCat argument list passed the pinned parser extracted in isolation with standard-library tools; Torch and the generation function were not imported or invoked. The full commands still require validation in a completed offline runtime/model environment. They are not authorization. Paths containing `UNRESOLVED` must fail.

One GPU, one process, no Torch elastic restarts:

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
timeout --signal=TERM --kill-after=5s 2520s \
torchrun --standalone --nnodes=1 --nproc_per_node=1 --max_restarts=0 \
  /opt/LongCat-Video/run_demo_avatar_single_audio_to_video.py \
  --checkpoint_dir /models/LongCat-Video-Avatar-1.6 \
  --model_type avatar-v1.6 \
  --stage_1 ai2v \
  --input_json /inputs/UNRESOLVED/input.json \
  --output_dir /outputs/UNRESOLVED/native \
  --resolution 720p \
  --num_segments 4 \
  --num_inference_steps 8 \
  --text_guidance_scale 1.0 --audio_guidance_scale 1.0 \
  --context_parallel_size 1 \
  --use_distill --lora_path loraB/lora.safetensors \
  --mix_steps 4 --mix_alpha 1.0 \
  --ref_img_index 10 --mask_frame_range 0
```

Default final native filename for this four-segment path is **`video_continue_4.mp4`**. `--save_every_segment` is omitted so no additional cumulative exports are requested. No warmup generations are authorized.

Provisional exact-portrait delivery, **only after the native file is verified as736×1248 H.264/yuv420p, the crop is approved and filter support is confirmed**:

```bash
ffmpeg -nostdin -n \
  -i /outputs/UNRESOLVED/native/video_continue_4.mp4 \
  -i /inputs/UNRESOLVED/approved-speech-12s.wav \
  -map 0:v:0 -map 1:a:0 \
  -c:v copy \
  -bsf:v h264_metadata=crop_left=16:crop_right=18:crop_top=0:crop_bottom=0 \
  -frames:v 300 -t 12.000 \
  -c:a aac -movflags +faststart \
  /outputs/UNRESOLVED/delivery-12s-9x16.mp4
```

The copied video retains its native encode; the original approved speech is encoded once into this delivery file's AAC track. This command is not proof of exact frame count/duration or playback compatibility. Verify decoded display dimensions,300 frames,25 fps,12-second timeline and AV alignment with the actual pinned FFmpeg build and target player. If it fails, preserve the native output and stop; no automatic re-encode/fallback/retry.

Preserve both native and delivery MP4 hashes, the transformation command and source-audio identity. Human review must evaluate the delivered framing as well as the native result.

## 8. One-attempt control and reuse of Step3C.2 safeguards

The [locked controller](../preflight/step3c2/controller.py) was inspected. Applicable parts are canonical fingerprinting, fixed error codes, exclusive/fsynced authorization claims, timer cancellation, try/finally termination and explicit status/billing outcomes.

**Do not call its H3-specific `run_once` unchanged:** it validates H3's model/geometry/rate and creates an India-pinned resource. It should reject a LongCat/global-placement plan. No monkeypatching, editing or falsely marking its H3 gates approved is proposed.

This step supplies the **LongCat control contract in this report**, not a new runnable cloud adapter. A future isolated LongCat controller must reuse the applicable behavior with these separately verified settings:

| Control | Proposed LongCat value |
| --- | --- |
| Authorization | One unique explicit approval, one allowed attempt, fingerprint includes all model/component revisions/hashes, runtime image, inputs, prompt, transcript, native/delivery transforms, placement, resources and budget |
| Duplicate prevention | Exclusive local claim before any allocation; same authorization remains consumed after failure/interruption; no concurrent synced replicas |
| Resource | One nonpersistent Sandbox, **H200:1**, `cpu=(8,8)`, `memory=(262144,262144)` MiB, **region=None**, no schedule/deployment/snapshot |
| Server maximum lifetime | **2700 seconds /45 minutes** |
| Independent controller deadline | **2670 seconds**, started before create, includes initialization, loading, execution/export and response delays |
| Inference command limit | **2520 seconds /42 minutes**, GNU TERM then KILL after5s |
| Network | All model/config files staged before GPU; block runtime outbound network; no secrets injected or credential files mounted |
| Retries | No generation retry, no allocation recreation, no region/GPU/precision fallback; `torchrun --max_restarts=0` |
| Cleanup | Immediate `terminate()` from `finally` on every outcome; no GPU retained for human review; bounded status/billing checks |
| Export | Native MP4 written to owned output storage before termination; local retrieval/delivery verification after termination within the CPU/transfer allowance |
| Ambiguous creation | Recover by a unique scoped attempt identifier; never create a replacement because a response is missing |
| Verification | Observe dedicated resource terminal state and zero running tasks; reconcile settled attempt usage and total workspace delta; pending costs remain UNKNOWN |

The remaining~150 seconds between command limit and independent deadline cover non-command startup/export; they are not a measured guarantee. CPU preparation and postprocessing share their own bounded allowance below. Timeout must not be reset for each continuation segment; all four segments are one inference invocation.

If termination/status cannot be confirmed, report **UNCONFIRMED**, preserve the resource ID and use the scoped recovery path `modal.Sandbox.from_id(ATTEMPT_SANDBOX_ID).terminate()`. No broad account shutdown or unrelated resource deletion. Billing and status checks may be read-only; never print environment dumps, credentials or raw remote exception text.

The timer can request cancellation, and try/finally ensures a cleanup path is attempted in ordinary control flow. Process death, network failure, blocked calls and provider rescheduling remain limitations. Function input retry settings alone do not establish no crash rescheduling. **No absolute financial guarantee is made.** [Modal Sandbox lifecycle](https://modal.com/docs/guide/sandboxes), [failure/retry behavior](https://modal.com/docs/guide/retries).

The future live adapter still needs CPU-mock tests for **LongCat-specific** configuration, changed placement/rates/timeouts, export and scoped billing. Existing H3 tests do not certify those changes. No live adapter was implemented or exercised in this report-only step.

## 9. Complete cost scenario and proposed ceiling

### Rates and placement

Use the account-specific rates verified in [Step3C.1](step3c1-modal-minimax-readiness.md), consistent with current Modal pricing. No new authenticated account request was necessary. Credits **$30** and paid spend limit **$0** are the operator's current verified settings, not a new balance query.

| Resource | Rate |
| --- | ---: |
| H200 | $4.9900 /GPU-hour |
| Linux Sandbox CPU | $0.1419 /physical-core-hour |
| Linux Sandbox RAM | $0.0240 /GiB-hour |
| Volume storage, before free allowance | $0.0900 /GiB-month |
| Egress, before free allowance | $0.0400 /GiB |

GPU-stage all-resource rate:

`4.99 + 8×0.1419 + 256×0.024 = $12.2692/hour`.

CPU-only stage with4 cores/32GiB:

`4×0.1419 + 32×0.024 = $1.3356/hour`.

These are **Sandbox rates**, not the cheaper Function CPU/RAM rates. Fixed request/limits prevent intentional bursting in the scenario. With global placement there is **no region-pin multiplier**. [Modal pricing](https://modal.com/pricing), [Sandbox pricing semantics](https://modal.com/docs/guide/sandbox-resources), [region pricing](https://modal.com/docs/guide/region-selection).

### Calculated scenarios, not generation benchmarks

GPU time includes cold initialization, loading, separation/conditioning, all four segments, decode, mux and output persistence.

| Total GPU-stage time | GPU/CPU/RAM compute | Plus60min CPU allowance +$0.25 storage/transfer, before reserve |
| --- | ---: | ---: |
| 10 minutes | $2.0449 | $3.6305 |
| 15 minutes | $3.0673 | $4.6529 |
| 20 minutes | $4.0897 | $5.6753 |
| 30 minutes | $6.1346 | $7.7202 |
| 45 minutes | $9.2019 | $10.7875 |
| 60 minutes | $12.2692 | $13.8548 |

No row is a forecast for the exact proposed test. There is no measured cost per complete 12-second original BF16 video for this environment. Creator timings from modified RTX 5090 recipes are not substituted or linearly rescaled to H200.

The 45-minute limit is a diagnostic allocation choice: allow up to roughly 15 minutes for startup/loading/conditioning/decode/export and 30 minutes for the four-segment generation workload. Neither split is measured. This provides materially more room than a short smoke test while leaving part of the $30 credit pool unused; it is not evidence that completion will occur within that window.

### Proposed maximum: **$12 gross for one attempt — NOT AUTHORIZED**

| Stage | Bound/assumption | Gross USD |
| --- | --- | ---: |
| Environment/preparation + downloads/hash checks + CPU delivery/export checks | CPU-only4-core32GiB Sandbox-equivalent, **60min aggregate** | **1.3356** |
| GPU startup/loading/inference/native output/export/shutdown | H200+8CPU+256GiB, **45min total** | **9.2019** |
| Storage/transfer | Illustrative limits below | **0.2500** |
| Reserve | Unmeasured image preparation/billing differences/latency/fees | **1.2125** |
| **Gross ceiling proposed** | **One attempt; failure included** | **12.0000** |

The60-minute CPU allowance is an explicit resource-time scenario, **not a verified Modal image-build quote**. The required environment has not been built; a hosted image builder's actual billable profile, compile time and complete dependency-download size remain unknown. If the environment-preparation bound cannot be established, stop before GPU allocation and revise the proposal. No free build or zero startup cost is assumed.

Downloads include the **63.163GB selected model subset**, plus runtime packages/image layers. At25MB/s models alone take~42.1minutes; at100MB/s ~10.5minutes; at10MB/s ~105.3minutes and exceed the CPU allowance. These are decimal-rate scenarios, not measured throughput. No model/provider API fee has been identified for these public files; compute/network costs still apply. Do not download on GPU time.

The storage/transfer scenario assumes **128GiB of owned test model/cache storage for at most6hours**, plus at most**2GiB** charged egress:128×$0.09×6/730≈$0.0947, plus$0.08 egress, leaving~$0.0753 within that allowance. Free allowance availability/applicability is **UNVERIFIED**; prices are counted before it. Runtime image-storage charging and any source-provider charges remain to be checked. Do not silently leave a paid cache indefinitely; any retention/cleanup must be scoped to newly created test resources and included in authorization.

$12 is40% of the reported$30 credits. Credit applicability to every charge category must be checked; the paid spend limit is not changed. **$12 is a proposed authorization cap, not an already enforced invoice limit or a guaranteed finished video.** A failed load/OOM/time limit can consume the same allowed compute as a successful attempt.

If India-only pinning is later required, the narrow-region multiplier1.75 would make the45-minute GPU component **$16.1033** and the60-minute CPU component **$2.3373**, before storage/reserve. That does not fit this$12 proposal. Do not silently inherit H3's India pin or silently change placement after approval.

TwoH200s at the same shared CPU/RAM profile would cost **$17.2592/hour**, or **$12.9444 for45min compute alone**. That alternative is **not authorized** and cannot enter this one-H200$12 cap.

The gross workspace usage budget and the net paid spend limit after credits are different controls. A$0 paid limit can permit credit-funded workloads. Delayed accounting, unconfirmed shutdown or uncovered charges are not eliminated by timeouts. [Modal budgets/spend limits](https://modal.com/docs/guide/budgets).

## 10. Verification performed and remaining gates

### Actual CPU-only checks

- Re-ran the unchanged Step3C.2 synthetic controller suite: **41 tests,2.613seconds, OK, exit0**. This verifies the existing contract only.
- Source-only literal/arithmetic checks passed: **736×1248** native bucket, **333 frames /13.32s**, **702×1248 =9:16**,40selected files totaling63,163,395,226bytes,12Whisper metadata matches, and exactDecimal **$12** sum.
- The pinned LongCat `_parse_args` function accepted the exact proposed LongCat flags in an isolated CPU-only namespace: eight steps, four segments, context size one, mix4/1.0, all quantization and DiT/VAE compile flags false. **Torch imported: false; generation invoked: false.** This verifies parser admission, not inference.
- No Torch/ONNX/FlashAttention inference import, weight loading, image/audio generation, cloud build or GPU call was used for those checks.

Exact existing-suite command:

```powershell
& 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe' -B -m unittest discover -s preflight/step3c2 -p test_controller.py -v
```

### Gates before actual execution

Preservation checks passed: all **53 pre-existing non-Git files** retain their original SHA-256, byte size and modification time; none was removed. The **only new file** is this report. The production database was opened read-only with SQLite `mode=ro&immutable=1`: **0 records / 0 managed media files**, unchanged SHA-256 `d02af1c627d20961d0453940aaac722a8b31c4c977215e088e4864daaedd1e1f`. The 40-file manifest total, local links, Markdown fences and cost arithmetic also passed.

| Gate | Still required |
| --- | --- |
| Runtime | Resolve unavailable requirement declarations; verified MDX-only commercial-compatible closure; exact Python/system/FFmpeg/kernel versions and immutable executable image digest |
| Commercial dependency scope | Exclude unused noncommercial diffq through a verified compatible environment or obtain permission; retain all model/package notices |
| Assets | Approved female character image/revision, exact12s speech waveform/transcript, usage rights and hashes |
| Framing | Operator accepts native bucket preprocessing and explicit9:16 delivery crop; final delivered dimensions/playback verified when an output exists |
| Single GPU | No exact peak-memory/runtime measurement; test must stop rather than compromise quality or allocate another GPU |
| Controller | Implement/test isolated LongCat adapter using the contract above; real status/scoped settled billing mapping still unverified |
| Budget | Final cost/preparation/retention bounds reviewable, applicable credits/free allowances checked, explicit one-attempt **$12** approval |
| Human review | Actual output must be manually reviewed; no technical completion auto-approves any asset or recipe |

Future review should examine facial identity and body proportions, realistic skin/hair, natural eyes/blinking/mouth/hands, body motion, lip timing/word fidelity, unchanged supplied voice and temporal artifacts through all segment seams. Use the existing **APPROVED_RECIPE / REPAIR_CANDIDATE / REJECTED_RECIPE** decisions, preserve feedback and original recipes, and keep every imported output unreviewed until the operator decides.

**Recommended next action:** complete the isolated dependency/license/runtime and LongCat-controller work without model execution, then obtain the approved inputs and budget authorization. Do not spend credits to discover an installation problem already visible in metadata. This report is the preflight deliverable; it does not authorize builds/downloads/generation or alter the locked primary-testing choice.

## Appendix A — Selected model-file manifest

Repository prefixes: **AV**=`meituan-longcat/LongCat-Video-Avatar-1.6@acfc628244201fc53fb6fe8a8903c5bac9bdf68f`; **BASE**=`meituan-longcat/LongCat-Video@03b55529b1d1d4045f5fbe14d65c8c6e8116b278`. SHA values are repository LFS metadata. “Small metadata” files are pinned by repository revision; their bytes were not all independently hashed. Code/model license notices are additional to this model subset.

| Repo | Path | Bytes | LFS SHA-256 |
| --- | --- | ---: | --- |
| AV | `base_model/config.json` | 854 | Small metadata |
| AV | `base_model/diffusion_pytorch_model-00001-of-00006.safetensors` | 5,038,262,208 | `bdda91efcb20fbd04bb329b6f069f68ff97e86054ddc7034bc2d55a297abf88e` |
| AV | `base_model/diffusion_pytorch_model-00002-of-00006.safetensors` | 5,355,725,552 | `a94566ecbb61caa2909b5de78fc542513d9093f90b49b6805aa99f3a9539234c` |
| AV | `base_model/diffusion_pytorch_model-00003-of-00006.safetensors` | 5,458,518,600 | `4af3d66b9789caf0a11f4e5cb19e3298655ea4673c975cb288a34a0399c032c5` |
| AV | `base_model/diffusion_pytorch_model-00004-of-00006.safetensors` | 5,265,572,392 | `311e2db9d5b89beae43bb97bd91fc44ca328c8711211b84112cc52f16ca3f7ac` |
| AV | `base_model/diffusion_pytorch_model-00005-of-00006.safetensors` | 5,353,652,768 | `c63a0f4c31c5860325a72b50bb0c60b05666be8a7646c53096b1b9e85ec9735b` |
| AV | `base_model/diffusion_pytorch_model-00006-of-00006.safetensors` | 5,234,276,864 | `aa524b4d584f8de9596b8e1b9ec3f59aa4feba6b3c54bb80292692e2698cf32c` |
| AV | `base_model/diffusion_pytorch_model.safetensors.index.json` | 153,152 | Small metadata |
| AV | `loraA/lora.safetensors` | 2,523,077,984 | `6e0d1ce0d8b3fdfd63fbdae4c25e1bbbb286b1cb198a2ec07d4c945e883c188c` |
| AV | `loraB/lora.safetensors` | 2,523,077,984 | `5efc11d8eaa298cfa60fa20ce8f57e894df07deff61c922166aed8f4503e660b` |
| AV | `scheduler/scheduler_config.json` | 213 | Small metadata |
| BASE | `text_encoder/config.json` | 854 | Small metadata |
| BASE | `text_encoder/model-00001-of-00005.safetensors` | 4,972,389,712 | `c0ef3a140898e228a3520c9adec60743d2e8e5b3d229651bb37f1a3921919f99` |
| BASE | `text_encoder/model-00002-of-00005.safetensors` | 4,899,225,672 | `481c7b2b39771c44df6dd8d13ee12ed072d731b4a650bd092885d4d52db229ad` |
| BASE | `text_encoder/model-00003-of-00005.safetensors` | 4,966,309,504 | `f93148bcc04052a169e1e49bfcf6125df6cf9bf243cb9c627da75266cf8e35c3` |
| BASE | `text_encoder/model-00004-of-00005.safetensors` | 4,999,880,704 | `a451792c739c05bca4606190cc2dd16731411bac03b4cf6aacc5767321f857c9` |
| BASE | `text_encoder/model-00005-of-00005.safetensors` | 2,885,866,152 | `7e76e18d224531b8197a46231cb53daf7f2f6ca707130252becf933026ac4eea` |
| BASE | `text_encoder/model.safetensors.index.json` | 22,476 | Small metadata |
| BASE | `tokenizer/special_tokens_map.json` | 7,079 | Small metadata |
| BASE | `tokenizer/spiece.model` | 4,548,313 | `e3909a67b780650b35cf529ac782ad2b6b26e6d1f849d3fbb6a872905f452458` |
| BASE | `tokenizer/tokenizer.json` | 16,837,459 | `20a46ac256746594ed7e1e3ef733b83fbc5a6f0922aa7480eda961743de080ef` |
| BASE | `tokenizer/tokenizer_config.json` | 61,758 | Small metadata |
| BASE | `vae/config.json` | 724 | Small metadata |
| BASE | `vae/diffusion_pytorch_model.safetensors` | 507,591,892 | `d6e524b3fffede1787a74e81b30976dce5400c4439ba64222168e607ed19e793` |
| AV | `whisper-large-v3/README.md` | 21,829 | Small metadata |
| AV | `whisper-large-v3/added_tokens.json` | 34,648 | Small metadata |
| AV | `whisper-large-v3/config.json` | 1,272 | Small metadata |
| AV | `whisper-large-v3/generation_config.json` | 3,903 | Small metadata |
| AV | `whisper-large-v3/merges.txt` | 493,869 | Small metadata |
| AV | `whisper-large-v3/model.safetensors` | 3,087,130,976 | `a8e94b85976e5864ba3e9525c7e6c83b2a1eca42d4b797a0c7c24d778e40fd95` |
| AV | `whisper-large-v3/normalizer.json` | 52,666 | Small metadata |
| AV | `whisper-large-v3/preprocessor_config.json` | 340 | Small metadata |
| AV | `whisper-large-v3/special_tokens_map.json` | 2,072 | Small metadata |
| AV | `whisper-large-v3/tokenizer.json` | 2,480,617 | Small metadata |
| AV | `whisper-large-v3/tokenizer_config.json` | 282,843 | Small metadata |
| AV | `whisper-large-v3/vocab.json` | 1,036,558 | Small metadata |
| AV | `vocal_separator/Kim_Vocal_2.onnx` | 66,759,214 | `ce74ef3b6a6024ce44211a07be9cf8bc6d87728cc852a68ab34eb8e58cde9c8b` |
| AV | `vocal_separator/download_checks.json` | 17,194 | Small metadata |
| AV | `vocal_separator/mdx_model_data.json` | 11,975 | Small metadata |
| AV | `vocal_separator/vr_model_data.json` | 4,380 | Small metadata |

