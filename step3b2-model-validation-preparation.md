# Step 3B.2 — Independent model validation and benchmark preparation

**Assessment date:** 13 December 2026, Asia/Calcutta. **Status: research complete; generation NOT AUTHORIZED; no production model selected or locked.**

Recommended initial testing order, after the gates below are resolved: **LongCat Video Avatar 1.6 → Wan2.2 S2V 14B → LTX-2.5 22B → EchoMimic V3 Flash**. InfiniteTalk and SoulX-FlashTalk are additional comparison candidates; SoulX-FlashHead Pro is a cheaper, close-up-only control. Kandinsky S2V 1.0 Pro is included but **held behind a decoder-license gate for international commercial use**. LiveAvatar is screened separately because its dependency/license scope is not sufficiently clear.

This order weighs available examples, reproducibility, conditioning fit and legal feasibility. **It is not a quality ranking.** No inspected material establishes a winner for this project's approved female character, 12-second portrait dialogue or monthly rejection rate.

## 1. Scope, preservation and evidence labels

Project directory and Git root were verified as `C:\Users\ctrld\OneDrive\Documents\AI-Video-System`. Only this report is added, at the project root under the exact requested name. All existing project files, including Step 2/2.1 and earlier reports, remain locked.

The latest instruction explicitly authorizes read-only inspection of earlier LTX files. Those files were used solely for failure analysis, not imported into production or reused as benchmark assets/prompts. No model weights, sample media or packages were downloaded. No GPU allocation, deployment, generation, paid API call, spending, credential exposure, production registration or OneDrive setting change occurred.

**MiniMax H3 is excluded from every configuration and benchmark dependency.**

Evidence labels used throughout:

- **Publisher:** official code, model card, paper or demonstration. Published capabilities/measurements are not independent validation.
- **Independent report:** an unaffiliated creator supplies a result, settings or workflow. Commercial tutorials can still have incentives, missing details and post-processing.
- **Source inspection:** facts read from pinned configuration/code, without executing it.
- **Calculated scenario:** arithmetic using declared assumptions and official rates; not a benchmark.
- **Measured here:** none. No generated video was played, inspected frame by frame or evaluated here. Public artifact/workflow availability and textual reports were inspected; their visual-quality claims are not adopted as our own.
- **UNVERIFIED:** no adequate evidence, unresolved compatibility/license question, or no project-specific test.

“Quality-first” below means an unquantized, correctly conditioned baseline using the released model's intended recipe. It does **not** mean an untested setting is proven highest quality, or that more steps always improve a distilled model.

## 2. Side-by-side production fit

All identity/body claims remain conditioning goals, not hard invariants. A single portrait cannot prove body proportions that are outside its frame. All models require newly approved scene references for meaningful outfit/location changes.

| Candidate | Identity / speech / movement interface | Portrait and 12-second fit | Main limitation / commercial posture |
| --- | --- | --- | --- |
| **LTX-2.5 22B** | Image + supplied audio through upstream A2Vid; native AV generation is a separate mode | Grid-aligned portrait supported; frames satisfy 8k+1. Propose 289 frames at 24 fps, about 12.042 s | Full BF16 + DiffVAE baseline not represented by old INT8/Conv-VAE candidate. Gated weights; conditional LTX-2.x terms, including revenue and competing-service restrictions |
| **Wan2.2 S2V 14B** | Image + supplied speech + prompt; optional pose video | Image determines aspect, size argument is an area; default native **16 fps**, audio-driven multi-clip length | Published single-GPU route requires ≥80 GB. Stable voice comes from input audio, not a persistent voice-cloning service. Apache-2.0 main weights |
| **LongCat Video Avatar 1.6** | Image + supplied audio, text, anchored continuation; DMD/OPSD adapters | 25 fps; portrait demonstrated independently; area/alignment and segment count must be recorded | Official example uses two GPUs; proposed one-H200 fit remains UNVERIFIED. MIT main release, with separately checked audio/encoder dependencies |
| **Kandinsky S2V 1.0 Pro** | Image + speech + prompt; Qwen audio/text conditioning and visual memory | 25 fps; 125-frame / 5-second chunks, native resolution buckets; three chunks may be needed for 12 s | Pro weights/code MIT, **required HunyuanVideo VAE has territorial restrictions**. Very expensive published non-distilled HD path; independent matched Pro demonstration not established |
| **EchoMimic V3 Flash** | Image + supplied audio, text; no required face mask in Flash | 25 fps; area-preserving portrait sizing; 12 s exceeds the short demo window and needs validation | 8-step Flash is the intended release, not a reason to replace it with arbitrary extra steps. TeaCache CLI default cannot simply be disabled by omitting its flag. Apache-2.0 main release |
| **InfiniteTalk** | Image-to-video or video dubbing + speech; optional source motion | Published 480p/720p modes, 25 fps, continuation supports long audio | 40-step BF16 baseline proposed; community low-VRAM examples often quantized. Apache-2.0 main weights/code |
| **SoulX-FlashTalk 14B** | Image + audio, prompt; streaming body/face animation | 25 fps streaming; portrait/output-area contract needs checking for the exact runner | Published real-time claims use multiple GPUs; do not transfer them to one Modal GPU. Apache-2.0 main release |
| **SoulX-FlashHead Pro 1.3B** | Image + audio; head-focused animation | 512×512, 25 fps is the demonstrated scope; can cover audio length | **Not an equivalent full-body vertical candidate.** Pro uses Apache-2.0 Wan VAE; Lite's LTX VAE adds Open-RAIL-M terms |
| **LiveAvatar — screened reserve** | Wan S2V + streaming LoRA, image/audio | Independent short Modal result exists | Main Apache tags do not settle the repository's “majority” wording and third-party scope; open clarification issue. Not cleared or scheduled |

Official entry points: [LTX model card](https://huggingface.co/Lightricks/LTX-2.5), [Wan S2V card](https://huggingface.co/Wan-AI/Wan2.2-S2V-14B), [LongCat 1.6 card](https://huggingface.co/meituan-longcat/LongCat-Video-Avatar-1.6), [Kandinsky pipeline](https://github.com/kandinskylab/kandinsky-s2v), [EchoMimic source](https://github.com/antgroup/echomimic_v3), [InfiniteTalk](https://github.com/MeiGen-AI/InfiniteTalk), [FlashTalk](https://github.com/Soul-AILab/SoulX-FlashTalk), [FlashHead component terms](https://huggingface.co/Soul-AILab/SoulX-FlashHead-1_3B#component-licenses).

No candidate guarantees ultra-photorealism, natural blinking, realistic hands, exact body proportions, word-perfect lip sync or identity consistency across independently generated scenes. No automatic face analysis, creative scoring or numerical quality ratings are proposed.

## 3. Independent evidence register

These sources were checked for the named release and provenance. A paper's author-run benchmark, official gallery, repackaged press release or workflow listing alone is not an independent controlled test.

### I1 — LTX-2.5: public matched conditioning experiment

[QuokkaiLab LTX-2.5 lip-sync experiment](https://github.com/sducly/quokkai-lab-ltx25-lipsync-fix) supplies a before/after demo, baseline/fix JSONs and node source. It reports the same image, speech, prompt, seed and generation settings within each pair, changing an audio-conditioning treatment while preserving clean output speech. The creator explicitly says results vary and the cause is unknown. This is stronger reproducibility evidence than an isolated showcase, but it tests a modified workflow, not our full-BF16 dev/DiffVAE baseline.

An [independent RTX 3060 / Mac comparison](https://www.youtube.com/watch?v=HeHY6N5hH_M) reports 5 seconds at 1280×704 in 2:46 on a 12 GB RTX 3060. That hardware, duration and low-memory recipe are not a Modal H200 benchmark. Neither source establishes 12-second female-character identity/body stability. Do not adopt the tutorial's quality percentages as our quality ratings.

### I2 — Wan S2V: creator outputs with upstream commands

[Freonr2's early S2V tests](https://www.reddit.com/r/StableDiffusion/comments/1n0pwyg/wan_s2v_outputs_and_early_test_info_reference_code/) link multiple generated clips and publish commands using upstream `generate.py`, reference image, audio, seed-related controls, 20 sampling steps and clip/frame settings. The discussion also reports conservative motion and sensitivity to mixed/music audio. This demonstrates an independent reproducible route, not universal lip-sync success. Its assets are not approved for our use and are not copied.

### I3 — Independent Modal comparison, with important scope limits

[Tight Studio's August 2026 comparison](https://tight.studio/blog/open-source-talking-avatar-models/) reports the same public avatar and 3.63-second narration, with cached weights; timings include container-side loading through MP4 return, but exclude initial weight downloads.

| Exact tested release | GPU | Reported total seconds | Peak MiB |
| --- | --- | ---: | ---: |
| Wan2.2 S2V | H200 | 780.29 | 58,681 |
| EchoMimic V3 Flash | L40S | 251.94 | 33,726 |
| SoulX-FlashTalk | H200 | 331.93 | 57,805 |
| SoulX-FlashHead **Lite** | L40S | 235.31 | 5,763 |
| LiveAvatar | H200 | 181.44 | 61,401 |

These are third-party measurements, not ours. Resolutions, FPS and recipes differ; compilation affects cold runs. Seeds, complete executed manifests and all revision hashes are not supplied there. **Partial reproducibility only.** The article's LongCat result is **1.5**, and its LTX entry is **2.3 DubIt**: neither validates 1.6 or 2.5. Its short male sample does not establish our target quality or cost.

### I4 — LongCat **1.6** creator test

[SECourses' public technical post](https://github.com/meituan-longcat/LongCat-Video/issues/163) links a tutorial and reports an RTX 5090 32 GB test: same photo/audio/seed, 800×1152, 15.36-second audio; the eight-step path took **12:35** with weights loaded, versus 4:24 for the creator's three-step variant. The post describes quantized attention/premerged variants and **4× upscaled presentation**. Consequently neither the speed nor displayed detail proves original BF16 native output quality. Some presets are distributed through paid membership, so full free reproduction is incomplete.

[An independent Comfy node implementation](https://github.com/rookiestar28/ComfyUI-LongCat-Avatar) is publicly inspectable. Its existence shows an integration route, not equivalence to upstream or an already tested Modal environment. The creator's “nearly same picture” claim and SSIM are not human production approval.

### I5 — Kandinsky Pro: independent evidence gap

[RunComfy's node guide](https://www.runcomfy.com/comfyui-nodes/kandinsky-s2v) documents a workflow interface, but is a hosting vendor's catalogue, not a controlled independent Pro quality test. Release articles and the publisher's human-preference study repeat publisher evidence. **No independently checkable Pro result plus complete reproduction recipe for our target was established in this review.** This is an evidence gap, not proof of poor quality.

### I6 — InfiniteTalk and FlashHead Pro additions

[boat2moon’s InfiniteTalk workflow](https://github.com/boat2moon/infinitetalk-comfyui-workflow) publishes JSONs, settings and example MP4s using a dual-image/Chinese-speech route on a reported 32 GB card. It uses Q8 GGUF components, so it establishes an independent integration example rather than our unquantized baseline.

[Independent InfiniteTalk experiment with linked workflow](https://www.reddit.com/r/comfyui/comments/1o6i7ly/confyui_infinite_talk_all_for_free/) supplies a separate public creator example. Its V2V route has more motion information than the common still-image test; do not silently compare it as the same task.

[A FlashHead Pro creator demonstration](https://www.youtube.com/watch?v=N54UYyQr-8I) reports 512×512, 25 fps and roughly two seconds of RTX 5090 computation per video second. The warm/setup/precision boundary is incomplete; it is not a full-body portrait or Modal benchmark. I3's Lite timing cannot be reassigned to Pro.

### I7 — Other candidates screened

LiveAvatar deserves visibility because I3 reports a completed result. However, [commercial-scope issue #61](https://github.com/Alibaba-Quark/LiveAvatar/issues/61) remains unanswered in the inspected page, asking about LoRA rights, excluded code and commercial hosted inference. It is retained as a research reserve, not described as having fully clear commercial terms.

This is a bounded shortlist, not a claim that every current open-weight model was exhaustively tested. Closed services, non-commercial-only models, unavailable checkpoints and models lacking evidence of audio-driven humans do not enter the controlled benchmark merely because they have impressive promotional clips.

## 4. Earlier LTX failure analysis — read-only local evidence

Inspected locations:

- `C:\Users\ctrld\Downloads\LTX25_4090_candidate\`
- `C:\Users\ctrld\Downloads\LTX25_128_credit_candidate\`
- `C:\Users\ctrld\Downloads\LTX_5_video_execution_candidate\`
- `C:\Users\ctrld\Downloads\video_ltx2_5_i2v.json`
- `C:\Users\ctrld\OneDrive\Documents\setup_ltx25.sh`

The candidate folders' TEST_REPORT/README files explicitly describe **offline graph/synthetic checks, no real model loading or GPU-quality test**. No MP4/WebM, GPU log, executed Comfy history or billing CSV was found in those three folders. Read-only central-directory inspection of `LTX_5_video_execution_candidate.zip` (15 entries) and its `ready.zip` (16 entries) also found no MP4/WebM/log/CSV entries; neither archive was extracted or executed. This does not prove an execution never happened elsewhere; the user's poor-result experience remains valid, but the inspected material cannot bind that result to a particular executed recipe.

The two `api_example_15s.json` files are identical: SHA-256 `5f2dc220343a6f6fc2d07f20a343d569ac7eabefeadabe41cfea6298635b5ba2`. This anchors the analysis to saved files rather than remembered settings.

| Factor | Confirmed in saved configuration | Potential effect / what remains unknown |
| --- | --- | --- |
| INT8 | Distilled `comfy-int8-convrot` transformer **and** INT8 Gemma4 encoder | Two precision changes affect generation/conditioning. Contribution to poor quality is unmeasured; no BF16 A/B output exists in the inspected evidence. |
| Distillation | Distilled checkpoint, CFG 1; eight first-stage intervals and three refinement intervals | Not inherently broken: intended distilled schedules differ from dev. Do not apply high dev CFG or arbitrary extra steps and call it an improvement. |
| Resolution | Initial latent-video canvas 288×512, then 2× to 576×1024; 24 fps; saved example 361 frames | Only 0.147 MP in initial synthesis; small face/mouth detail is a plausible bottleneck. Upscaling does not establish recovered real detail. Actual executed dimensions are unknown. |
| Decoder | Candidate graph uses **`ltx-2.5-video-vae-conv-bf16.safetensors`**; original downloaded workflow/setup name the heavier non-conv VAE | Confirmed decoder-selection difference, not proof of incompatibility. Current publisher distinguishes Conv VAE from higher-detail DiffVAE. |
| Reference | One loaded image; preprocessing compression 18; strengths 0.7 initially and 1.0 after upsample | Five-video runner uses `ImageOps.fit` to crop/resize to target. Framing/body evidence may be lost. Actual image/crop acceptance is unverified. |
| Sampling | `euler_ancestral`; eight-step sigma list; refinement `0.85,0.7250,0.4219,0` | Current upstream constants use a different refinement start, 0.909375. This is a difference requiring an A/B, **not proof the old template was invalid**. |
| Speech/voice | `LTXVEmptyLatentAudio` followed by native generated-audio decode; no loaded fixed speech waveform in the saved API graph | Quoted text can request speech but does not lock a voice or force the exact waveform. Persistent voice/exact dialogue were not established by that design. |
| Execution provenance | Offline reports, mutable unpinned setup/download paths | Actual Comfy commit, loaded checkpoint hashes, environment, output and exception history are missing. A successful syntax test never proved visual quality. |

No saved prompts or old character images enter the new comparison. Source of current default differences: [pinned LTX constants](https://github.com/Lightricks/LTX-2/blob/c3a7efb18256cba2d76cc32f5b47811d7c9ad642/packages/ltx-pipelines/src/ltx_pipelines/utils/constants.py). **Conclusion:** the inspected candidate has several quality-relevant compromises, but causation remains unconfirmed. It does not establish LTX-2.5's maximum capability.

A later diagnosis would need the actual failed output, its embedded/executed workflow, model hashes and server log. Do not rerun or download anything to fill that gap in this step.

## 5. Pinned candidate inventory

These are public repository revisions observed during this research, **not approved production configurations**. Pinning source does not solve the runtime or prove compatibility. Metadata was read without fetching binaries.

| Candidate | Checkpoint repository | Exact revision | Recommended source / exact commit |
| --- | --- | --- | --- |
| LTX-2.5 22B | [`Lightricks/LTX-2.5`](https://huggingface.co/Lightricks/LTX-2.5/tree/69ecadd4932572caf956135d41cbcdbd697aa442) | `69ecadd4932572caf956135d41cbcdbd697aa442` | [`Lightricks/LTX-2`](https://github.com/Lightricks/LTX-2/tree/c3a7efb18256cba2d76cc32f5b47811d7c9ad642) · `c3a7efb18256cba2d76cc32f5b47811d7c9ad642` |
| Wan2.2 S2V 14B | [`Wan-AI/Wan2.2-S2V-14B`](https://huggingface.co/Wan-AI/Wan2.2-S2V-14B/tree/dab4e9c55bbe4c8c4d03db1c2c98c7f0ac9c454b) | `dab4e9c55bbe4c8c4d03db1c2c98c7f0ac9c454b` | [`Wan-Video/Wan2.2`](https://github.com/Wan-Video/Wan2.2/tree/1ea34ff48f87168174e12956e200b1d908b1c5ff) · `1ea34ff48f87168174e12956e200b1d908b1c5ff` |
| LongCat Video Avatar 1.6 | [`meituan-longcat/LongCat-Video-Avatar-1.6`](https://huggingface.co/meituan-longcat/LongCat-Video-Avatar-1.6/tree/acfc628244201fc53fb6fe8a8903c5bac9bdf68f) | `acfc628244201fc53fb6fe8a8903c5bac9bdf68f` | [`meituan-longcat/LongCat-Video`](https://github.com/meituan-longcat/LongCat-Video/tree/58eb336edc5c8c63389838727e40b8c18434e54e) · `58eb336edc5c8c63389838727e40b8c18434e54e` |
| Kandinsky S2V 1.0 Pro | [`kandinskylab/Kandinsky-S2V-1.0-Pro`](https://huggingface.co/kandinskylab/Kandinsky-S2V-1.0-Pro/tree/34145a8ce737a91da5ecb5321e66ee2405ef384d) | `34145a8ce737a91da5ecb5321e66ee2405ef384d` | [`kandinskylab/kandinsky-s2v`](https://github.com/kandinskylab/kandinsky-s2v/tree/d2a7cc24697c3ce6c150052a857455fe9995d0db) · `d2a7cc24697c3ce6c150052a857455fe9995d0db` |
| EchoMimic V3 Flash | [`BadToBest/EchoMimicV3`](https://huggingface.co/BadToBest/EchoMimicV3/tree/311e176905a8c4c24b240b530488fe636ce4d249) | `311e176905a8c4c24b240b530488fe636ce4d249` | [`antgroup/echomimic_v3`](https://github.com/antgroup/echomimic_v3/tree/7e89489ca51c0d008fc1963ec6c03fc5bd0b9397) · `7e89489ca51c0d008fc1963ec6c03fc5bd0b9397` |
| InfiniteTalk | [`MeiGen-AI/InfiniteTalk`](https://huggingface.co/MeiGen-AI/InfiniteTalk/tree/d59847ebdacf19245bfca3fb23311c0cada8378a) | `d59847ebdacf19245bfca3fb23311c0cada8378a` | [`MeiGen-AI/InfiniteTalk`](https://github.com/MeiGen-AI/InfiniteTalk/tree/50aa0a94184315407a991ae804d9b58d6d311ba8) · `50aa0a94184315407a991ae804d9b58d6d311ba8` |
| SoulX-FlashHead Pro | [`Soul-AILab/SoulX-FlashHead-1_3B`](https://huggingface.co/Soul-AILab/SoulX-FlashHead-1_3B/tree/74d81686a7bd750b276ec1ade295bc4077c5868a) | `74d81686a7bd750b276ec1ade295bc4077c5868a` | [`Soul-AILab/SoulX-FlashHead`](https://github.com/Soul-AILab/SoulX-FlashHead/tree/8ca0f753181ec972eb6eff8455638f0878a74317) · `8ca0f753181ec972eb6eff8455638f0878a74317` |
| SoulX-FlashTalk | [`Soul-AILab/SoulX-FlashTalk-14B`](https://huggingface.co/Soul-AILab/SoulX-FlashTalk-14B/tree/f3fda6499a6022862cadd39fc41ae63b64706e1b) | `f3fda6499a6022862cadd39fc41ae63b64706e1b` | [`Soul-AILab/SoulX-FlashTalk`](https://github.com/Soul-AILab/SoulX-FlashTalk/tree/2ba2e1e801d59a9f526212a5aae5d374db8f2978) · `2ba2e1e801d59a9f526212a5aae5d374db8f2978` |
| LiveAvatar (screened; not cleared) | [`Quark-Vision/Live-Avatar`](https://huggingface.co/Quark-Vision/Live-Avatar/tree/92cdccd12a91e8a63767a7c821b7c75e51d5a172) | `92cdccd12a91e8a63767a7c821b7c75e51d5a172` | [`Alibaba-Quark/LiveAvatar`](https://github.com/Alibaba-Quark/LiveAvatar/tree/c3c47d031d8bf3247428333c1fe610579c71a551) · `c3c47d031d8bf3247428333c1fe610579c71a551` |

Full public file inventories are available through `https://huggingface.co/api/models/<repo>/revision/<revision>?blobs=true`. Select the specific components below, not every alternate precision, framework format and demo in a repository.

### 5.1 LTX-2.5: proposed full-precision audio-conditioned baseline

Use upstream `ltx_pipelines.a2vid_two_stage`: full dev BF16 transformer, BF16 custom Gemma4 encoder, **DiffVAE** (non-conv video file), audio VAE, x2 spatial upsampler and the matching official distilled LoRA for stage-two refinement. The refinement adapter is part of the released two-stage recipe, not an excuse to substitute the distilled INT8 transformer.

| Required selected binary | Bytes | Publisher LFS SHA-256 |
| --- | ---: | --- |
| `diffusion_models/ltx-2.5-22b-dev-transformer-bf16.safetensors` | 42,018,190,584 | `792a2bad501ca03262c0bc2ce7a2949e85b142ce18e30894aad5bc849c8e7584` |
| `latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors` | 995,778,752 | `eb5a71fe4068ee87ccdb1c3aa635e547ca76bd2d30ae20ae889f2c325c0677e8` |
| `loras/ltx-2.5-22b-distilled-lora-450-bf16.safetensors` | 8,899,889,568 | `86370bbf79a9eb4edaa158907e2b48a5188fe4c5dc8ce30c7eb8f2f131a9bbf5` |
| `text_encoders/gemma4-12b-with-proj-ltx-2.5-bf16.safetensors` | 26,263,858,182 | `ef7243612fdae7a75cb4d5cee9433e81380675fb6c213bd98ae74a9cd16561d1` |
| `vae/ltx-2.5-audio-vae-bf16.safetensors` | 364,866,540 | `c52733d37f6a7fb7949c3dc0fb468c6cb2169e4d836983a73babb9f0d54837a5` |
| `vae/ltx-2.5-video-vae-bf16.safetensors` | 1,472,223,346 | `847e14ca7f3355debca0cea4eaa24ac0fbcdf0061da054ac89ca638a869ddba3` |

Known binary subtotal: **80,014,806,972 bytes / 74.5196 GiB**; tokenizer/processor/runtime assets and their resolved local paths must still be captured. Optional duration prediction/prompt enhancement is excluded: duration and creative text remain explicit.

Provisional request: identical supplied speech; one approved first-frame image with strength 1.0; **768×1344**, 24 fps, **289 frames**; 30 first-stage steps, video CFG 3, STG 1 on block 28, rescale 0.7, audio-to-video guidance 3, official three-interval refinement schedule. These reflect the inspected version-inheritance defaults, not an empirical optimum. All model-specific guidance/defaults must be captured explicitly before execution.

The [A2Vid source](https://github.com/Lightricks/LTX-2/blob/c3a7efb18256cba2d76cc32f5b47811d7c9ad642/packages/ltx-pipelines/src/ltx_pipelines/a2vid_two_stage.py) freezes conditioned audio and returns the source waveform in its current implementation; it should not be replaced by an empty-audio-latent workflow. Its source contains an older conflicting docstring about refining audio; actual freeze/output code is the stronger evidence.

Runtime: propose Python 3.12; [core metadata](https://github.com/Lightricks/LTX-2/blob/c3a7efb18256cba2d76cc32f5b47811d7c9ad642/packages/ltx-core/pyproject.toml) requires Transformers ≥5.8,<5.15, with 5.14.1 called out as working. DiffVAE's Linux NATTEN extra pins Torch 2.13.0 and `natten==0.21.7+torch2130cu132`; CUDA wheel index is cu132. Exact Python patch, audio/vision wheel compatibility, driver and container digest **UNVERIFIED**. Do not combine Comfy-only ConvRot files with this native loader.

Propose **one H200 141 GB, 8 physical CPU cores, 256 GiB RAM, 192 GiB scratch, 160 GiB persistent budget**. These are planning allowances, not measured minima. [Publisher system requirements](https://docs.ltx.io/open-source-model/getting-started/system-requirements/) advertise ≥32 GB VRAM /32 GB RAM/100 GB disk generally; those figures do not certify this full-BF16 12-second A2Vid/DiffVAE job.

No 12-second H200 timing is established. DFR and publisher native-4K claims are not assumed to be simultaneously validated with the selected fixed-audio path.

### 5.2 Wan2.2 S2V 14B

Select the original four `diffusion_pytorch_model-0000N-of-00004.safetensors` shards plus index/config, `models_t5_umt5-xxl-enc-bf16.pth`, `google/umt5-xxl/` tokenizer, `Wan2.1_VAE.pth` and the bundled `wav2vec2-large-xlsr-53-english/` model/config/processor. Do not download redundant Flax/PyTorch/Safetensors copies or the optional language-model evaluation bundle merely to run the PyTorch encoder.

The repository inventory is **49,148,820,007 bytes** including alternates/assets; that is not a minimum required download. The four DiT shards + T5 + VAE + one Safetensors audio-encoder binary alone total **45,723,114,888 bytes**, before configs/tokenizers.

Use pinned upstream `generate.py --task s2v-14B`, BF16 parameters, image + exact speech. [S2V config](https://github.com/Wan-Video/Wan2.2/blob/1ea34ff48f87168174e12956e200b1d908b1c5ff/wan/configs/wan_s2v_14B.py): **40 steps, shift 3, guidance 4.5**; default UniPC route must be recorded at admission. [Shared config](https://github.com/Wan-Video/Wan2.2/blob/1ea34ff48f87168174e12956e200b1d908b1c5ff/wan/configs/shared_config.py) sets **16 fps**, not TI2V's 24 fps. Use the documented 720p-area mode (`1024*704`); portrait follows the same source image's aspect with alignment. Actual output dimensions/frame count are **UNVERIFIED** until the pinned resolver/request is exercised.

Let clip count follow the 12-second audio rather than importing I2V's short frame-window limit. Pose conditioning exists, but is excluded from the common still-image test. A pose-driven comparison would be a separately labeled experiment.

[Requirements](https://github.com/Wan-Video/Wan2.2/blob/1ea34ff48f87168174e12956e200b1d908b1c5ff/requirements.txt): Torch ≥2.4, Transformers ≥4.49,≤4.51.3, Diffusers ≥0.31, NumPy <2, FlashAttention; audio/video reader dependencies and their exact lock remain unresolved. Do not install the much newer LTX/Kandinsky Transformers versions into this environment.

Propose **one H100 80 GB, 8 CPU,128 GiB RAM,128 GiB scratch,96 GiB persistent**; published single-GPU example specifies ≥80 GB with model offload and dtype conversion. Initial quality baseline uses BF16, not FP8/INT8. Offload is a placement choice, not automatically quantization. I3's actual H200 measurement is informative but not a measured H100/12-second forecast.

### 5.3 LongCat Video Avatar 1.6

Use `base_model/` (six original BF16 shards + index/config), **both** `loraA/lora.safetensors` and `loraB/lora.safetensors`, and the avatar scheduler. These selected groups total **36,752,318,571 bytes**. Additional shared `text_encoder/`, `tokenizer/` and `vae/` come from `meituan-longcat/LongCat-Video` at revision **`03b55529b1d1d4045f5fbe14d65c8c6e8116b278`**, totaling **23,252,742,299 bytes**. Do not fetch that repository's unrelated foundational DiT.

Also required by the official runner: Whisper large-v3 model/processor and `vocal_separator/Kim_Vocal_2.onnx`. The selected Whisper Safetensors binary is 3,087,130,976 bytes; Kim ONNX is 66,759,214 bytes. Known subtotal before remaining Whisper configs/tokenizers: **63,158,951,060 bytes**, about 58.82 GiB.

Use the [official single-person runner](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/run_demo_avatar_single_audio_to_video.py), `model_type=avatar-v1.6`, `stage_1=ai2v`, original BF16, **released eight-step DMD/OPSD mix**, `mix_steps=4, mix_alpha=1.0`, no INT8/FP8, no compile for first baseline. The source CLI otherwise defaults to a different mix (3,0.5), so these values must be explicit. The intended 1.6 recipe is distilled; removing its adapters or increasing to 50 steps is not a proven higher-quality 1.6 configuration.

Source uses 25 fps, 93 initial frames,13 overlap frames, then 80 added frames/segment. **Four segments generate a 333-frame workload /13.32 s before muxing**, sufficient to cover 12-second speech. Delivered MP4 duration with a 12-second soundtrack is **UNVERIFIED** until mux behavior is checked. Preserve the generated result; any additional trim/export is separately declared. The AI2V path passes the reference image and resolution mode into its geometry resolver; landscape constants in the text-only branch must not be misreported as an AI2V portrait prohibition. Exact native 720p portrait dimensions remain to be resolved. Source hardcodes seed 42+rank rather than exposing the benchmark's proposed seed switch: different-seed comparison needs an explicit, later authorized input mechanism.

Runtime: Python 3.10, Torch2.6.0+cu124, torchvision0.21.0+cu124, torchaudio2.6.0, Transformers4.41.0, Diffusers0.35.1, FlashAttention2.7.4.post1; [avatar requirements](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/requirements_avatar.txt) add audio-separator0.30.2, librosa0.11.0 and onnxruntime-gpu1.20.2. Complete Linux lock and driver **UNVERIFIED**.

Propose **one H200, 8 CPU,256 GiB RAM,192 GiB scratch,128 GiB persistent**. Upstream illustrates two-GPU context parallelism; one-GPU context size1 is a source-supported setting but exact 1.6 portrait memory/latency is untested. If it does not fit, stop and request a revised budget/configuration; do not silently quantize or allocate a second GPU.

### 5.4 Kandinsky S2V 1.0 Pro — technically specified, commercially held

Selected original non-distilled binary: `model/kandinsky_s2v_pro.safetensors`, **42,728,761,104 bytes**. Required upstream components: HunyuanVideo VAE, Qwen2.5-Omni-7B (text/audio tower) and OpenAI CLIP ViT-L/14. Main DiT alone is not a complete pipeline.

Use upstream [`s2v_pro_hd.yaml`](https://github.com/kandinskylab/kandinsky-s2v/blob/d2a7cc24697c3ce6c150052a857455fe9995d0db/src/kandinsky_s2v/configs/s2v_pro_hd.yaml): **Euler50, CFG3, scheduler scale10, 25 fps,125-frame chunks**, original weights, no π-Flow substitution or Torch compilation in the baseline. Portrait bucket nearest 9:16 is **768×1280**, not exact9:16. HD config uses module offload and VAE tiling; code notes possible tile seams. Untiled HD is not asserted to fit one 80 GB card.

Propose one H100 80 GB,8 CPU,128 GiB RAM,128 GiB scratch,128 GiB persistent. Publisher reports55 GiB HD peak and773 compute seconds per output second on one warm H100; those are **publisher measurements**, not ours or independent confirmation. The SD/HD grids and chunk counts must be kept distinct.

[Project metadata](https://github.com/kandinskylab/kandinsky-s2v/blob/d2a7cc24697c3ce6c150052a857455fe9995d0db/pyproject.toml): Python≥3.13,<3.15, Torch2.13.0 cu130, FlashAttention3==3.0.0, Transformers≥5.14.1. Its `uv.lock` improves dependency traceability but does not prove this account/driver/container works. This runtime is separate from the other candidates.

The publisher's distilled Pro alternative has16 steps/no CFG and faster reported timings. It is **not substituted** for the selected non-distilled baseline, and no quality equivalence is assumed.

**Do not schedule this candidate for unrestricted international commercial production:** see section6.

### 5.5 EchoMimic V3 Flash

Select **`echomimicv3-flash-pro/diffusion_pytorch_model.safetensors`**, **3,727,671,120 bytes**, with its config; not the sibling preview `transformer/` file. Dependencies: `alibaba-pai/Wan2.1-Fun-V1.1-1.3B-InP` at `fc913c34361f4ec879e2f9c78b4f11ae50a937d1`, including its text/image encoders, tokenizer and Wan VAE; `TencentGameMate/chinese-wav2vec2-base` at `3991242c806928916fff4a8c0e4f76acf661b743`. Do not treat the 3.73 GB Flash checkpoint as the complete cache.

[Official Flash recipe](https://github.com/antgroup/echomimic_v3/blob/7e89489ca51c0d008fc1963ec6c03fc5bd0b9397/run_flash.sh): BF16, **8 steps,Flow_UniPC,visual CFG6,audio CFG3,shift5,25 fps**, sample area768×768. From a720×1280 source, the inspected area-preserving 16-pixel-grid code calculates **576×1024**. This is a lower-resolution arm, not a secretly upscaled HD equivalent.

Twelve-second audio contains300 frame slots at25 fps. The pinned direct script floors frame counts to its VAE grid (e.g.297 frames/11.88s for stride4), potentially clipping the final words. Its default81 frames is only3.24s; upstream says long-video handling is needed beyond138 frames. A demonstrated12-second Flash execution with intact speech and stable continuation remains **UNVERIFIED**; do not merely change `video_length` and claim validation.

Source inspection also found `--enable_teacache` is `store_true` with defaultTrue: omitting the option does **not** disable caching. A no-approximation baseline needs a verified supported override or separately authorized runner adjustment; none is implemented here. Do not claim cache-free execution.

Propose one L40S 48 GB,8 CPU,128 GiB RAM,128 GiB scratch,64 GiB persistent; I3's33,726 MiB observed usage is more relevant to a direct recipe than a general12 GB marketing minimum, but it is still a short different workload.

[Dependencies](https://github.com/antgroup/echomimic_v3/blob/7e89489ca51c0d008fc1963ec6c03fc5bd0b9397/requirements.txt) are largely unpinned and include TensorFlow2.15.0,retina-face0.0.17,MoviePy2.2.1 plus Torch/Diffusers/Transformers lower bounds. These can conflict with recent Python/NumPy environments; exact working environment and reachability of any detector-weight code path are **UNVERIFIED**. Flash's no-mask path does not automatically prove all optional dependencies unnecessary.

### 5.6 Additional candidates with independent evidence

| Candidate | Quality-first provisional configuration | Components/runtime/Modal feasibility |
| --- | --- | --- |
| **InfiniteTalk** | Original single-person `single/infinitetalk.safetensors` (9,948,708,152 bytes), BF16,40 steps,text guidance5,audio guidance4,720p mode; no FusionX/LCM/TeaCache/quantization | Wan2.1-I2V-14B-480P base at `6b73f84e66371cdfe870c72acd6826e1d61cf279`, text/image encoders,WanVAE,Chinese Wav2Vec. Python3.10,Torch2.4.1 cu121,xformers0.0.28,FA2.7.4.post1 per upstream. Propose H10080 GB,8 CPU,128 GiB RAM,128 GiB scratch,96 GiB persistent; exact12s fit/time unverified. |
| **SoulX-FlashTalk** | Original released14B BF16 checkpoint, intended few-step streaming schedule; exact resolved step/chunk configuration **UNVERIFIED**, not arbitrarily increased | BundledWanVAE,UMT5,CLIP + ChineseWav2Vec. Official Torch2.7.1/torchvision0.22.1 cu128;xformers0.0.31. Propose H10080 GB,8 CPU,128 GiB RAM,128 GiB scratch,96 GiB persistent; I3 demonstrates a short H200 run, not an H10012s promise. |
| **SoulX-FlashHead Pro** | `Model_Pro/` original weights + **VAE_Wan**, notLite/VAE_LTX;512×512,25 fps; set documented `FLASHHEAD_LOSSY_ACCEL=0`; no tiny-decoder replacement | FacebookWav2Vec2-base-960h. Transformers4.57.3,FlashAttention2.8.0.post2; complete wheel set unverified. Propose L4 24 GB,4 CPU,64 GiB RAM,64 GiB scratch,32 GiB persistent; fit/performance unverified. A cropped head model cannot validate body/hands or exact vertical composition. |
| **LiveAvatar** | No approved baseline scheduled | Wan2.2-S2V base + `liveavatar.safetensors` (1,352,769,792 bytes). Independent H200 example merits follow-up, but unresolved component license scope prevents qualification as a clear-terms production candidate. |

For all candidates: CPU/RAM/scratch/persistent figures are **planning allocations**, not measured minima. Models, configs, tokenizers and container images must be versioned separately. Complete transitive dependency hashes, image digests, driver compatibility, exact peaks and error-free loading are **UNVERIFIED**. No environment was installed or merged.

## 6. Commercial rights, dependencies and regions

This is a technical reading of published terms, not project-specific legal authorization. International UGC additionally needs rights to the actual person's likeness, speech recording and scene assets; none are supplied or inferred here.

| Candidate | Exact main terms and dependencies | Geographic / commercial conclusion |
| --- | --- | --- |
| **LTX-2.5** | [Pinned LTX-2.x Community License](https://github.com/Lightricks/LTX-2/blob/c3a7efb18256cba2d76cc32f5b47811d7c9ad642/LICENSE-2_x), not the repository's Apache code license. Worldwide grant; entities with annual revenue≥US$10M need paid authorization for covered commercial use. AttachmentA also restricts competing products/services and some model-improvement uses; preserve required provenance/disclosures. [Gemma4 publisher](https://blog.google/innovation-and-ai/technology/developers-tools/gemma-4/) identifies Apache2.0 upstream terms; custom projection/checkpoint terms remain LTX-specific. | No MiniMax-style blanket EU/UK/US/Korea exclusion found. India/Modal use is conditional on sanctions,AUP,scope and threshold. A production-video business must assess the competing-service clause rather than assume revenue alone clears use. HF acceptance/access remains unverified. |
| **Wan S2V** | [Pinned Apache2.0 code license](https://github.com/Wan-Video/Wan2.2/blob/1ea34ff48f87168174e12956e200b1d908b1c5ff/LICENSE.txt), official weight card Apache2.0. UMT5 and English XLSR encoder cards Apache2.0; WanVAE part of the release. Optional CosyVoice/TTS excluded because we supply audio. | No model-specific geographic exclusion found in these terms. Commercial inference/output use is compatible with published grants, subject to notices, lawful content and the remaining artifact-level audit. |
| **LongCat 1.6** | [MIT code license](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/LICENSE), official avatar/base cards MIT;UMT5/WanVAE permissive upstream. Bundled Whisper card/license must be retained: exact upstream large-v3 card labels weights Apache2.0, while Whisper code is MIT. [Kim author reply](https://github.com/KimberleyJensen/kmdx-net_music-source-separation/issues/3) explicitly permits commercial use. | No geographic exclusion identified. Keep the exact Kim artifact hash and author permission evidence; do not turn a permission reply into a fabricated SPDX license or blanket redistribution grant. Full packaged notice mapping still required. |
| **Kandinsky Pro** | Main code/DiT MIT, QwenOmni7B LICENSE text Apache2.0 despite inconsistent API label;OpenAI CLIP MIT source. **Required HunyuanVideo VAE** follows [Tencent Hunyuan Community License](https://github.com/Tencent-Hunyuan/HunyuanVideo/blob/main/LICENSE.txt). | Excludes EU,UK,SouthKorea; clause5(c) covers Works **and outputs/results** outside the territory. Separate Tencent permission required above the stated100M-MAU threshold. India/US are within that territory, but an unrestricted international-output business is **not cleared**. No relicense/exception established for the selected VAE. |
| **Echo Flash** | Official code/weights and WanFun base Apache2.0;ChineseWav2Vec card MIT. Optional detector packages/preprocessing weights require their own notice/permission check if used. | No geographic exclusion identified in main terms. Commercial path plausible, but optional detector execution/weights and12s runner still unresolved. |
| **InfiniteTalk** | Official weights/code Apache2.0;Wan2.1 base Apache2.0;ChineseWav2Vec MIT. Avoid optionalTTS,pose/face-analysis and unofficial merged weights in baseline. | No main-license territory restriction identified; exact consumed package/artifact notices still need recording. |
| **FlashTalk** | Official code/weight LICENSE Apache2.0;WanVAE/UMT5/CLIP/Wav2Vec dependencies separately retained. | Commercial-compatible published main terms; no model-specific territory exclusion identified. Exact dependency manifest remains incomplete. |
| **FlashHead Pro** | Publisher explicitly separates DiT/WanVAE/Wav2Vec Apache2.0 from Lite's Open-RAIL-M LTXVAE. | Choose **Pro/WanVAE only** for the simpler license chain. Do not label the entire downloaded archive Apache2.0. No Pro-specific geographic exclusion found. |
| **LiveAvatar** | Apache tag + code license exist, but issue#61 asks which code/weights are covered. | **UNVERIFIED complete commercial scope**, not included as a clear-terms baseline. No assumption that “research preview” alone forbids commercial use; the unresolved artifact coverage is the issue. |

Pinned dependency anchors, useful for a later lawful download manifest:

| Component | Repository revision |
| --- | --- |
| UMT5 XXL | `google/umt5-xxl@66cb9e7e85526fe440a945569e42c72fb6cbc0ad` |
| English XLSR | `jonatasgrosman/wav2vec2-large-xlsr-53-english@569a6236e92bd5f7652a0420bfe9bb94c5664080` |
| Chinese Wav2Vec | `TencentGameMate/chinese-wav2vec2-base@3991242c806928916fff4a8c0e4f76acf661b743` |
| Facebook Wav2Vec base | `facebook/wav2vec2-base-960h@22aad52d435eb6dbaf354bdad9b0da84ce7d6156` |
| Whisper large-v3 | `openai/whisper-large-v3@06f233fe06e710322aca913c1bc4249a0d71fce1` |
| HunyuanVideo community components | `hunyuanvideo-community/HunyuanVideo@e8c2aaa66fe3742a32c11a6766aecbf07c56e773` |
| QwenOmni7B | `Qwen/Qwen2.5-Omni-7B@ae9e1690543ffd5c0221dc27f79834d0294cba00` |
| CLIP ViT-L/14 | `openai/clip-vit-large-patch14@32bd64288804d66eefd0ccbe215aa642df71cc41` |

A standalone upstream pin does not prove a bundled copy is byte-identical; that comparison remains **UNVERIFIED**. Required license text must be preserved alongside the actual artifact manifest. Do not substitute a decoder solely to evade licensing: that changes compatibility and quality and would require a new assessment.

### Modal placement

For permissively licensed candidates, global scheduling is a possible cost baseline; the operator's location in India does not itself require an India GPU. Any privacy/residency requirement must be decided explicitly. [Modal's documented storage locations](https://modal.com/docs/guide/data-residency) include US-backed durable products; do not assume a local mount inherits a container's region.

For Kandinsky's selected VAE, unqualified global placement is unsuitable because it can include excluded territories. India-only compute is a hypothetical permitted-territory option, but it does not clear excluded-territory customers/outputs. **No compliant unrestricted international configuration is established.**

[Modal region pricing](https://modal.com/docs/guide/region-selection): broad selection1.15×, narrow selection1.75× applied to GPU+CPU+RAM. India `in` is narrow; Mumbai routing is `ap-south`. The calculations below use **unrestricted base Function rates**, with India-only results explicitly multiplied by1.75 where relevant. No region/GPU stock or allocation was checked.

## 7. Controlled 12-second benchmark plan — not approved to run

### Inputs that must be manually frozen first

| Requirement | Planned common input / current state |
| --- | --- |
| Character | One adult female character, explicit characterID and immutable revision. **UNKNOWN / not supplied**; no identity traits invented. |
| Scene reference | One approved720×1280 reference still showing the same face,waist/torso and both hands where possible; identical outfit/location/light/composition. **UNKNOWN**. |
| Voice and dialogue | One rights-cleared, operator-approved dry speech recording,exactly12.000s, same words and pauses for every model. Prefer no music/clipping/reverb. Actual text,voiceID,language,WAV/checksum **UNKNOWN**. |
| Reference roles | Same selected face/body/scene associations in memory; model consumes only explicitly supported image/audio inputs. Separate multi-image identity inputs are not presumed. |
| Action | Proposed fixed eye-level camera, restrained co-speech gesture and modest expression; final wording requires human approval. No model-specific embellishments. |
| Input transforms | Record exact resize,padding,resampling,loudness/vocal separation and selected source interval per model. Preserve original approved bytes. No silent crop that removes hands/body. |
| Budget | **Approved testing budget is currently zero.** Monthly target is not execution authorization. |

Do not reuse the old unapproved LTX photos or copy public creator demo assets. No benchmark assets were created, imported or approved here.

### Runs and fairness

1. Use each candidate's intended original-precision reference+audio route. Maintain identical positive scene/action meaning; record unavoidable syntax changes, built-in negative prompts and input preprocessing. Do not automatically rewrite prompts.
2. Plan **two generations per eligible candidate**, seeds101 and202 where supported. A third, only if separately budgeted, repeats seed101 with identical inputs/environment to test repeatability. Numeric seeds across models are bookkeeping, not equivalent noise.
3. LongCat's stock seed42+rank cannot fulfill arbitrary-seed CLI instructions. Until an authorized input route is verified, label runs as same-seed repeats, not independent-seed trials. No code change occurs here.
4. Measure **one cold and one warm job** separately without attributing startup differences to quality. Record any compilation in the cold job. Reuse cached weights only after lawful access/approval; include initial model preparation in the total budget.
5. First-wave original candidates: LongCat, Wan, LTX = **6 outputs**, or9 with third repeats. Add Echo as2/3 more only after its duration/cache issues are resolved. Five named models would total10/15 outputs only if Kandinsky's rights/budget gates are cleared. Full eight-model exploration would be16/24 outputs; it is not the default funded plan. LiveAvatar is excluded pending clarification.
6. No model receives hidden face restoration,frame interpolation,beautification,mouth correction or AI upscaling. LTX's required internal two-stage upsampler is part of its native pipeline and must be disclosed. Creator4× post-upscaled demos are not native baseline evidence.
7. Review raw native outputs first, then optionally a plainly declared common presentation export. Preserve both. A square head crop is not a comparable vertical full-body result.
8. Do not silently retry after a defect or show only the best result. Retain every run,cost,failure and operator review. Stop on an unapproved budget/resource escalation.

### Unavoidable differences to disclose

| Candidate | Resolution/duration/FPS difference |
| --- | --- |
| LTX | 768×1344 is4:7, not exact9:16;289/24≈12.042s. Explicit contain/pad transform from common source must be approved; no arbitrary body crop. |
| Wan | 720p-area target; native16 fps and image-following aligned shape. Converting to25 fps does not create natural motion evidence. |
| LongCat | Image-following720p mode;four93/13-overlap segments generate13.32s of frame work before muxing. Verify delivered duration; preserve raw segment seams and selected12s evaluation interval. |
| Kandinsky | Nearest portrait HD bucket768×1280 is3:5;three5s chunks may overgenerate. Compare declared common speech interval; keep full raw output. |
| Echo Flash | 768² area gives576×1024 for9:16 source, below the≈1MP HD arms. Duration/continuation and last-word preservation unresolved. |
| InfiniteTalk/FlashTalk | Native aspect/area and streaming overlap differ; record exact shape/time and inspect all chunk boundaries. |
| FlashHead Pro | 512² face crop lacks body/hands/scene coverage; use only as a labeled head-animation control. |

Do not force identical sampling steps: each model has a different trained schedule. For the same reason, a distilled LongCat 1.6/Echo Flash baseline is legitimate while an arbitrary three-step creator acceleration is a separate experiment. Do not promise exact12s/exact9:16 output before an explicit delivery transform is validated.

### Human acceptance criteria, defined before generation

Operator inspects every complete output at normal speed with sound, then checks suspect intervals and key speech/motion events at reduced speed. The evaluator may hide model names/order to reduce bias. No automated score or numerical creative rating is introduced.

| Criterion | Required for human acceptance |
| --- | --- |
| Photorealism | Skin,hair,eyes,teeth,lighting and physical surfaces look credible at intended viewing size; no obvious wax/plastic/CGI appearance or detail collapse. |
| Facial identity | Same approved person through turns,expressions and pauses; no identity substitution or facial-geometry drift. Check against approved face references, not just frame1. |
| Body consistency | Visible shoulders,torso,limb lengths and proportions remain consistent; no morphing,extra/missing fingers or garment/anatomy merger. Unseen anatomy is marked unresolved, not assumed correct. |
| Natural movement | Co-speech head/body/hands move plausibly without robotic cadence,jerks,sliding or involuntary jumps. Intentional stillness is allowed; frozen-mouth speaking is not. |
| Expressions / blinking | Gaze,blink closures,brows and expressions remain plausible; no eye glitches,forced grin or repetitive exaggerated mouth motion. No fabricated required blink count. |
| Lip synchronization | Audible syllables and visible mouth closures/openings correspond throughout; no obvious lead/lag,missing articulation,talking during silence or truncated final words. |
| Voice consistency | Same approved vocal identity and exact dialogue retained; no substituted,added,missing or unintelligible words. A new voice must not be inferred from a prompt. |
| Temporal stability | Face,skin,hair,outfit,background and lighting stable over the full interval,especially every continuation seam. |
| Visible artifacts | No distracting flicker,warping,duplicate features,unwanted text,smearing or codec failure at delivery size. |
| Repeatability | Repeated input/seed keeps character,voice and intended action acceptable; record numerical/file differences honestly. Bitwise equality is not presumed. |

Use **exactly** the locked review decisions: **APPROVED_RECIPE**, **REPAIR_CANDIDATE**, **REJECTED_RECIPE**. Approval requires the operator to accept all applicable criteria for that shot. A correct file or a fast run cannot approve it. Mark repair candidates with actionable issues/timestamps; reject unsuitable identity/anatomy/speech failures according to the operator's judgment. Do not convert a failed run into an approval by hiding the defect or averaging categories.

With only2–3 runs, observed approvals can guide the next test but cannot establish a statistically reliable monthly acceptance probability or broad generalization. Outfit/location/angle variation across generations remains a later controlled extension, using the **same identity revision**, after the common-scene baseline passes.

### Records to capture later through the locked interface

Capture actual checkpoint/component revisions and SHA-256s, exact source commit/environment, submitted prompt and negatives, ordered input IDs/roles/checksums, audio preprocessing,actual steps/guidance/precision/cache choices,seed, native dimensions/FPS/frame count,full raw output,selected interval,execution start/end,cold/warm status,resource usage and actual charged cost. Keep planned and actual settings distinct; missing actual values remainUNKNOWN.

Use existing prepared-shot linkage and `import-generation` only in a separately authorized execution step. Outputs startUNREVIEWED; no benchmark fixture is an approved production asset. No production record, CLI extension or model adapter is created by this report.

## 8. Modal costs — official rates, scenarios and limits

### Current rate basis

[Modal pricing](https://modal.com/pricing), checked13December2026: per-second GPU prices H200=$0.001386,H100=$0.001192,L40S=$0.000553,L4=$0.000206; CPU=$0.0000131/physical-core-second; RAM=$0.00000222/GiB-second. These are **Functions**, not Sandbox rates.

**Currency assumption:** ₹90/US$ for planning only, **not a verified exchange rate**. Card conversion,taxes and FX fees are unknown. Authoritative comparisons below retain USD. ₹1,000 corresponds to about$11.11 at this assumption.

| Planning profile | PhysicalCPU / RAMGiB | USD/second including CPU/RAM | USD/hour | 15 min wall time USD / INR | 30 min wall time USD / INR |
| --- | --- | ---: | ---: | ---: | ---: |
| H200 | 8 / 256 | $0.00205912 | $7.412832 | $1.853208 / ₹167 | $3.706416 / ₹334 |
| H100 | 8 / 128 | $0.00158096 | $5.691456 | $1.422864 / ₹128 | $2.845728 / ₹256 |
| L40S | 8 / 128 | $0.00094196 | $3.391056 | $0.847764 / ₹76 | $1.695528 / ₹153 |
| L4 | 4 / 64 | $0.00040048 | $1.441728 | $0.360432 / ₹32 | $0.720864 / ₹65 |

Mapping: LTX/LongCat→H200;Wan/Kandinsky/InfiniteTalk/FlashTalk→H100;Echo→L40S;FlashHead Pro control→L4. These are provisional profiles, not measured required minima. **Per-test cost is rate×actual billed time**, not video duration×rate. CPU/RAM billing can exceed a minimum request; set and record intended limits before a future job. Disk requests can raise the RAM billing floor; proposed scratch sizes are below the already requested RAM×20 threshold. [Resource billing rules](https://modal.com/docs/guide/resources).

### What the available timings can and cannot price

- Repricing **I3's short jobs only**, under our CPU/RAM profiles: Wan≈$1.607;Echo≈$0.237;FlashTalk≈$0.683. These are calculations, **not invoices or12s estimates**. Do not scale cold-job totals linearly with video length.
- LongCatI4's755s applies to a loaded RTX5090 modified/quantized15.36s recipe. It is not evidence for a BF16H200 price.
- LTX's consumer-card test cannot be converted into an H200 runtime by a guessed speed ratio.
- Kandinsky publishes a non-distilled HD H100 warm benchmark of773s per output second. Pure extrapolation to12–15s render work gives**9,276–11,595s**, **$14.665–$18.331 / ₹1,320–₹1,650** with our H100 CPU/RAM profile, before startup/storage/fees. The15s end represents three full chunks. **Calculated extrapolation, not a12s measurement**; India pinning would multiply compute by1.75. Distilled Pro and SD results are different configurations and do not erase that baseline cost.

Actual cost per12s test for every candidate is **UNVERIFIED**. The15/30-minute profile columns are transparent planning scenarios, not invented model benchmarks.

### Total initial benchmark scenarios

For **LongCat, Wan, LTX** only, assume each run takes10 billed minutes and each model additionally incurs one10-minute cold/setup allocation at the same profile. This is deliberately an arithmetic example, not a forecast:

| Outputs | Computation | Gross total |
| --- | --- | ---: |
| Two per model:6 | 6×10 min generation +3×10 min startup, using each model's profile | **$10.25856 / ₹923** |
| Three per model:9 | 9×10 min generation +3×10 min startup | **$13.67808 / ₹1,231** |
| Add Echo2 runs +10 min startup | L40S30 min extra | **+$1.695528 / ₹153** |
| Add Echo3 runs +10 min startup | L40S40 min extra | **+$2.260704 / ₹203** |

Storage,external voice preparation,failed setup,retries,additional benchmarks,transfers,taxes and fees are **extra**. A slow run can exceed this example. Kandinsky's published full-HD extrapolation alone exceeds the monthly target for one run; it cannot honestly be fitted into the table's10-minute assumption. No total for five/eight models is presented as affordable without measured runtimes and a separately approved cap.

For any selected set:
`benchmark gross = Σ startup_i + Σ(rate_i × measured_job_seconds_i) + storage + egress + fees`.
Two/three generations per candidate is a maximum planned sample size subject to budget, not authorization to spend.

### Monthly20–30 approved videos, including failed attempts

Let `p` be the real operator approval fraction and `N` finished videos. Planning attempts≈`N/p`; failures/rejections,repair generations and technical retries all cost money. This expectation is not a guarantee of a final count.

Illustration: **10 all-in billed minutes per attempt**, including amortized startup, **50% acceptance**, no free-credit assumption:

| Profile | 20 approved≈40 attempts | 30 approved≈60 attempts |
| --- | ---: | ---: |
| H200 | $49.42 / **₹4,448** | $74.13 / **₹6,672** |
| H100 | $37.94 / **₹3,415** | $56.91 / **₹5,122** |
| L40S | $22.61 / **₹2,035** | $33.91 / **₹3,052** |
| L4 head-only control | $9.61 / **₹865** | $14.42 / **₹1,298** |

These are scenarios; theL4 row does not make a head-only model meet vertical body-production requirements. At25% acceptance, double these figures; at75%, about two-thirds, before rounding actual attempts.15/30-minute attempts cost1.5×/3×. No acceptance rate was measured.

At 30 approved/month and50% acceptance, ₹1,000 allows only about **90s(H200),117s(H100),197s(L40S)** average total billable time per attempt at the stated FX assumption, **before other costs**. None of our full12s quality configurations is demonstrated to meet that allowance. Therefore **₹1,000/month is not validated**; a higher quality-first budget may be needed, but the amount should be decided from measured trials.

### Storage,startup,credits and account access

Volume list cost is$0.09/GiB-month above the included1TiB allowance; egress$0.04/GiB above plan allowance. A fully occupied128 GiB cache would cost$11.52/month without unused allowance;512 GiB would cost$46.08. These are storage-usage scenarios, not reserved-capacity invoices. Avoid duplicate model formats and account-wide cache growth. Included allowance remaining isUNKNOWN.

Initial downloads and environment builds can incur CPU/RAM/build time; GPU-attached downloading,model loading,warmup,compilation and idle retention can add GPU charges. No download speed or cold-start time is assumed. Batch scheduling may amortize starts, but keeping a GPU warm24/7 is inappropriate for20–30 monthly clips and is not proposed.

Starter publicly advertises $30/month compute credits. **Account eligibility,remaining balance, applicability and reset status are UNVERIFIED**. Credits are not cash, a spending cap or proof that this user can allocate a GPU. [GPU access](https://modal.com/docs/guide/gpu) and [billing](https://modal.com/docs/guide/billing) require a valid payment method. The previous failed payment setup remains unresolved; no authenticated balance/payment check was established here. Modal can charge excess usage; no credit-funded execution is authorized.

## 9. Decisions and next testing order

**Production model: NOT SELECTED. No configuration is locked. Actual testing: NO-GO under the current zero-execution authorization.** This is a completed research/preparation report, not a failed generation test.

Recommended order once approvals/access/budget are supplied:

1. **LongCat 1.6:** recent independent exact-version speaking-character demonstrations and released image/audio recipe make it a useful first quality test. Start originalBF16 with the intended8-step adapter mix; resolve native portrait geometry,seed access,one-H200 fit and exact audio-component notices first.
2. **Wan2.2 S2V:** useful reproducible upstream control with independent creator commands and an independently reported Modal path. Keep16 fps visible; test40-stepBF16 with the same dry speech, not a faster quantized substitute.
3. **LTX-2.5:** conduct a clean upstreamBF16 dev+A2Vid+DiffVAE test to address the earlier configuration gaps. Confirm gated access and commercial scope first. Its placement third reflects setup/diagnostic uncertainty, not a conclusion that it is visually inferior.
4. **EchoMimicFlash:** promising lower-cost Modal comparison on independent evidence. Resolve TeaCache/duration/last-word handling before calling the12s comparison controlled; retain its lower native resolution as a disclosed difference.
5. **InfiniteTalk, then SoulX-FlashTalk:** add if the first wave fails movement/speech/temporal criteria or the approved comparison budget allows. Keep original precision and explicit streaming parameters.
6. **FlashHead Pro:** optional low-cost face-animation control only; cannot win the complete production requirement by being faster or cheaper.
7. **Kandinsky Pro:** hold until the selected decoder's international commercial restrictions are resolved and a substantially larger baseline budget is justified. Do not bypass territory restrictions or swap a decoder without validation.
8. **LiveAvatar:** revisit only after exact inference-weight/third-party commercial coverage is established.

Remaining shared blockers: no approved benchmark female character/scene/voice/dialogue supplied; no approved GPU testing budget; unresolved Modal payment/access/credits/quota; no exact environment/image locks or measured12s resource/runtime data; several model-specific duration/seed/conditioning limitations; unresolved international rights for Kandinsky and artifact scope for LiveAvatar.

The strongest model for this production remains **UNVERIFIED**. The next evidence needed is the same-input human-reviewed benchmark, with all failures retained and actual bills measured—not a promotional ranking or an inference-success signal.

## 10. Document-only verification

A pre-change SHA-256/size/modification-time baseline covered **47 existing non-Git project files**, including ignored production storage and caches. Final comparison found **47/47 unchanged**, **no removed files**, and **only this report added**. Read-only immutable SQLite inspection found **0 production records and 0 stored media files**, without importing or initializing the application.

Actual document checks: all five expressly named candidates are present; 62 distinct external source links are included; Markdown code fences are balanced; known component totals were recalculated; independent decimal arithmetic matched all four per-second resource profiles and the $10.25856/$13.67808 initial-benchmark scenarios. Source-rule frame arithmetic confirmed LongCat's 333-frame four-segment workload. These checks passed; no model or creative-quality test was run.

The component totals,source/revision strings,cost formulas and local evidence are documentation checks. No CPU registry test,public gallery,checksum or source inspection validates facial consistency,motion realism,lip sync or finished video quality. Step2/2.1 acceptance is not rerun or reclassified.

**Stop after this report. Actual GPU testing, model downloads, deployment and spending require separate authorization.**

