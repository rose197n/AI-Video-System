# Step 3A — model selection and execution feasibility

**Assessment date:** 13 December 2026, Asia/Calcutta. **Decision: NO-GO for implementation or generation.** Research and the integration assessment are complete; execution access, funding, asset approvals and model-specific quality remain unverified. Nothing in this report authorizes a purchase or an execution.

Project root and Git root were verified as `C:\Users\ctrld\OneDrive\Documents\AI-Video-System`. Step 2/2.1 source, tests, instructions, historical records and production storage are locked. This report is the only new project file. No application initialization against production, model download, GPU workload, generation, upload of production assets, paid API call, credential creation or payment was performed. Earlier LTX/ComfyUI experiments were not consulted or reused.

## 1. Recommendation and evidence standard

**Primary candidate stack:** **FLUX.2 [pro]** for reference-based approved scene stills → **Kling VIDEO 3.0**, using its **Motion Control 3.0** route when an approved movement is required, or its separate **image-to-video** route for first/last frames → **Eleven v4** for an approved persistent voice → **sync-3** for audio-driven lip synchronization. This is a hosted-service selection; these closed models cannot be installed on Modal. It offers the clearest inspected contracts for the required separate tasks. It is not a claim that these models have the best measured visual quality.

**Fallback candidate stack:** **Qwen-Image-Edit-2511** → **Wan2.2-Animate-14B** for character-image plus movement-video conditioning; **Wan2.2-TI2V-5B** is the same stack's separate ordinary image-to-video option → **Chatterbox-Turbo** for voice → **LatentSync 1.6** for lip synchronization. Prefer Modal for a future self-hosted evaluation only after its account/payment barrier is resolved. This fallback has more setup, substantial downloads and unresolved dependency-license checks. It is not an already executable free replacement.

The primary is preferred for practical manual production evaluation because it avoids building a GPU inference environment and provides dedicated motion and lip-sync interfaces. The fallback is preferred when source/weight control is more important than setup effort. Both require an operator to approve the scene image, identity/body preservation, output motion, voice and final mouth/teeth quality. No benchmark found in the inspected material establishes performance on this project's characters; no such assets exist in its library yet.

Evidence labels used here:

- **Documented:** a current official model card, repository, API specification or provider rate card describes it. This proves a published interface or claim, not project-level visual success.
- **Conditional:** usable only within documented mode, plan, format, license or input restrictions.
- **UNVERIFIED:** account-specific access, unavailable figures, actual hardware fit, measured speed, quality or combined behavior was not established.

## 2. Verified model comparison

### Selected hosted components

| Component | Documented inputs and parameters | Resolution / duration / constraints | Availability, reproducibility and cost basis |
| --- | --- | --- | --- |
| **FLUX.2 [pro]**, pinned endpoint `flux-2-pro` | Text plus `input_image` through `input_image_8`; optional seed, width, height and output format. Face/body/outfit/environment images can be manually bound to those inputs; dedicated identity/body locks are not documented. | Up to 4 MP; image generation/editing, not video. API permits eight references; the playground's ten-reference claim must not be copied into the API contract. | Hosted API, `x-key` authentication; no local GPU or weights for this selected endpoint. A pinned endpoint is preferable to the explicitly changing preview endpoint. Server weights/runtime and bitwise reproducibility: **UNVERIFIED**. MP pricing below. [Editing guide](https://docs.bfl.ai/flux_2/flux2_image_editing), [API schema](https://docs.bfl.ai/api-reference/models/generate-or-edit-an-image-with-flux2-%5Bpro%5D). |
| **Kling Motion Control 3.0**, `/motion-control/kling-3.0` | Appearance image + movement video + optional prompt/Element; `character_orientation`, resolution, audio original/off. One optional Element. No exposed seed in the inspected request schema. | 720p/1080p. Driver minimum 3 seconds; up to 10 seconds for image orientation, 30 for video orientation. Difficult movement may shorten output. Match framing/proportions; a half-body still is unsuitable for a full-body driver. | Hosted API, bearer authentication. Local VRAM not applicable; provider GPU/weights **UNVERIFIED**. It retains driver sound or removes audio; this route does not document conditioning on a separately supplied new dialogue waveform. [Official motion specification](https://kling.ai/document-api/api/video/motion-control.md). |
| **Kling VIDEO 3.0 I2V**, `/image-to-video/kling-3.0` | Prompt, `first_frame`, optional `last_frame`, Elements; duration, resolution, audio native/off, multi-shot setting. | Documented 3–15-second integer durations; 720p/1080p/4K. First frame alone or first + last; last-frame-only is unsupported. This is a different route from motion control. | Hosted API. Use the ordinary single-shot/no-native-audio branch when separate approved voice/lip sync is intended. Motion video is not a documented input to this I2V route. [Official I2V specification](https://kling.ai/document-api/api/video/3-0-omni/image-to-video.md). |
| **Eleven v4**, `eleven_v4` | Exact dialogue, persistent `voice_id`, model ID and supported voice controls. Voice cloning is available through appropriate plans. The TTS API exposes output format and a best-effort seed; it explicitly does not guarantee determinism. | Audio, not video. Published 90+ languages and up to 100,000 characters/request; five/ten-second timing must be established from actual audio, not assumed from text length. | Hosted API/UI. No local GPU. Reuse the same approved voice identity, but judge delivery/pronunciation anew. Model/version serving revisions and exact voice match remain **UNVERIFIED**. [Current models](https://elevenlabs.io/docs/overview/models), [TTS API](https://elevenlabs.io/docs/api-reference/text-to-speech/convert). |
| **sync-3** | Existing video plus replacement audio, with documented active-speaker handling. Its internal expression/occlusion/reasoning behavior is model-managed; do not copy configurable options from lipsync-2-pro indiscriminately. | Published native 4K output capability; account-plan duration/file limits apply. Actual preservation of our character is **UNVERIFIED**. It is a lip-sync stage, not body-motion transfer or voice cloning. | Hosted Studio/API. Availability varies by account/rollout and must be verified for the actual key. No local GPU; weights and deterministic seed control **UNVERIFIED**. Rate basis is output frames, commonly quoted at 25 fps. [Model contract](https://sync.so/docs/models/lipsync), [billing](https://sync.so/docs/product/billing). |

### Selected self-hosted fallback and screened alternatives

| Component | Supported purpose / relevant controls | GPU, size and limits | Commercial/integration implications |
| --- | --- | --- | --- |
| **Qwen-Image-Edit-2511** | Multi-image editing with prompt, generator/seed, inference-step and guidance controls in official examples. Identity-consistency improvements are publisher claims, not a physical body constraint. | Official repository footprint 57.7 GB. Exact minimum VRAM for the selected BF16 configuration: **UNVERIFIED**. Plan an 80 GB-class GPU for the first fit assessment, not as a verified minimum. No video or audio. | Code/weights labeled Apache-2.0; source/revision pinning possible. Complete environment/latency/portrait sizing must be measured later. [Model card](https://huggingface.co/Qwen/Qwen-Image-Edit-2511), [file inventory](https://huggingface.co/Qwen/Qwen-Image-Edit-2511/tree/main). |
| **Wan2.2-Animate-14B** | Character reference image + driving video; animation/replacement modes and preprocessing for movement/expression. Official configuration exposes steps, guidance, shift, frame window and FPS; these are not settings inherited from old experiments. | Published repository footprint 72.4 GB, including auxiliaries. Example preprocessing uses a 1280×720 area. Configuration's 77-frame window at 30 fps is not a maximum total-video-duration claim. Actual peak VRAM and 5/10-second throughput: **UNVERIFIED**; budget an 80 GB-class test target. | Main weights/code Apache-2.0; all preprocessing/optional dependencies require separate checking. Independent last-frame control and simultaneous arbitrary audio conditioning are not established for Animate. [Model card](https://huggingface.co/Wan-AI/Wan2.2-Animate-14B), [inventory](https://huggingface.co/Wan-AI/Wan2.2-Animate-14B/tree/main), [official configuration](https://github.com/Wan-Video/Wan2.2/blob/main/wan/configs/wan_animate_14B.py). |
| **Wan2.2-TI2V-5B** | Separate text/image-to-video mode; seed, frame count, size, sampler/steps/guidance and documented offloading controls. It does not supply Animate's movement-video conditioning. | Official single-GPU example requires at least 24 GB VRAM with the specified offloading controls. Nominal 720p output is 1280×704 or 704×1280 at 24 fps; this is not exact 9:16. | Apache-2.0 main project. Additional checkpoint download required. Frames/duration and any final padding/resampling must be recorded accurately. [Official instructions](https://github.com/Wan-Video/Wan2.2#run-text-image-to-video-generation). |
| **Chatterbox-Turbo** | Zero-shot voice cloning from a reference clip; text and paralinguistic tags; 350M model. | **English only** for Turbo; do not confuse its language list with the multilingual sibling. Repository footprint about 4.04 GB. Exact minimum VRAM/max continuous duration: **UNVERIFIED**; load separately from video models. | MIT-labeled model; built-in audio watermarking. Required language is currently **UNVERIFIED**; non-English requirements would block this particular fallback voice choice. [Official card](https://huggingface.co/ResembleAI/chatterbox-turbo), [files](https://huggingface.co/ResembleAI/chatterbox-turbo/tree/main). |
| **LatentSync 1.6** | Video + audio lip synchronization; documented inference-step/guidance controls. | Official minimum inference VRAM 18 GB; 512×512 face-generation training resolution, not native full-frame 4K synthesis. Tested full-frame output sizing/duration/latency here: **UNVERIFIED**. | GitHub code is Apache-2.0, but the official 1.6 checkpoint card says **OpenRAIL++**, not Apache-2.0. Do not equate code and weight licenses. Auxiliary licensing also remains **UNVERIFIED**. [Inference requirements](https://github.com/bytedance/LatentSync), [checkpoint card](https://huggingface.co/ByteDance/LatentSync-1.6). |
| **Kling 4.0 / FLUX 3.1 Video** — current alternatives, not selected | Kling 4.0 documents multimodal references, up to 30 seconds and keyframes. FLUX 3.1 documents image/video/audio references and synchronized audio. Both deserve later comparison; neither has been tested on this character library. | FLUX 3.1: 5–20 seconds, 24 fps, up to eight mixed references; `start_frame` cannot be combined with `references`. Exact project motion/voice transfer quality and consolidated-mode parity are **UNVERIFIED**. | Not rejected as worse quality. The selected stack uses independently documented motion/voice/lip contracts and explicit stage capture. FLUX 3.1's live extracted pricing table lacked numeric rates: its exact selected-mode cost is **UNVERIFIED**, not zero. [Kling 4.0 guide](https://kling.ai/document-api/api/usage-guide/kling-4-0.md), [FLUX 3.1 guide](https://docs.bfl.ai/flux_3_1/flux31_video_overview), [FLUX rate table](https://docs.bfl.ai/quick_start/pricing). |
| **Veo 3.1 / MuseTalk 1.5** — screened out of the recommended stacks | Current Gemini documentation says its Veo 3.1 Preview was shut down; separate Google Cloud Veo documentation must not be confused with that API. MuseTalk offers audio-driven lip editing, but its stated 256×256 face region and commercialization caveat make it less attractive for this high-detail fallback. | No verified same-stack advantage or account access established. MuseTalk's published V100 speed is not an end-to-end benchmark for this project. | MuseTalk permits commercial use of its trained model but separately asks users to discuss HDTF commercialization and honor auxiliary licenses. These are not blanket cleared rights. [Current Gemini status](https://ai.google.dev/gemini-api/docs/video), [separate Cloud model](https://docs.cloud.google.com/gemini/platform/models/veo/3-1-generate?hl=en), [MuseTalk license/caveats](https://github.com/TMElyralab/MuseTalk#disclaimerlicense). |

### Commercial usage status

| Stage | Verified statement | What is not established |
| --- | --- | --- |
| BFL API | BFL's official licensing help includes commercial API usage without a separate model license. | Applicable account terms, rights to uploaded faces/outfits/environments and any special promotional-credit restrictions. Do not treat open-weight FLUX variants as the same license. [Licensing help](https://help.bfl.ai/articles/9272590838-self-serve-dev-license-overview-pricing), [API terms](https://bfl.ai/legal/flux-api-service-terms). |
| Kling paid API | Paid-service terms §6.4 permit commercial use of generated content, subject to the terms and input rights. | This account's acceptance, paid API entitlement, regional availability and supplied asset rights: **UNVERIFIED**. [Official terms](https://kling.ai/document-api/guides/protocols/paid-service.md). |
| ElevenLabs | Starter includes a commercial license and instant voice cloning; free-tier audio must not be assumed commercially licensed. | Approved voice ownership/consent, actual plan and voice-clone availability: **UNVERIFIED**. [Plan details](https://elevenlabs.io/pricing). |
| sync | Proprietary service under its API/content terms, not a transferable open-weight license. | Explicit clearance of the intended advertising/output use for the actual account/plan: **UNVERIFIED** from this assessment. Paid access alone is not substituted for that check. Terms also license submitted content to the provider. [Terms](https://sync.so/terms). |
| Fallback | Qwen/Wan main artifacts are Apache-2.0; Chatterbox-Turbo is MIT. LatentSync checkpoint is OpenRAIL++ with use restrictions, distinct from its code. | The complete downloaded manifest, checkpoint terms and licenses of all encoders/detectors/preprocessing assets have **not** been cleared. Do not claim the whole fallback is commercially cleared because its top-level repository is permissive. Sources are linked in the comparison. |

## 3. Capability coverage matrix

**D** = documented interface or conditioning purpose; **C** = conditional/separate processing; **U** = UNVERIFIED or unsupported in the specified route. These letters do not grade creative quality.

| Required capability / memory input | Primary stack | Fallback stack | Boundary |
| --- | --- | --- | --- |
| Facial identity and body proportions | D: multi-reference still editing, then appearance-conditioned video | D: multi-reference editing, then character-image animation | Exact face/body preservation across shots is U for both; there is no verified independent body-proportion lock. |
| New outfit/location/camera angle | D: edit a new still; C: camera instruction or suitably matched driver | D: image editing; C: prompt/driver context | Reapprove each new scene; reference input is not proof of identity preservation. |
| Reference-based images | D: FLUX multi-image API | D: Qwen editing | Select actual reference IDs explicitly; do not send every registered image automatically. |
| Image-to-video | D: Kling I2V | D: TI2V-5B | Separate from movement-transfer mode. |
| Expressions/body movement | D: motion-video conditioning, with input restrictions | D: Animate movement/expression conditioning | Naturalness, hands/teeth/eyes and occlusion performance remain U. |
| Approved motion segment | D: movement video input | D: Animate driving video | Segment must be materialized; the memory stores boundaries but does not cut video. |
| Consistent voice / new dialogue | D: persistent Eleven voice + TTS | D: Chatterbox reference-voice synthesis, English only | Final delivery and voice consistency require human approval. |
| Accurate lip synchronization | D: sync-3 audio-driven stage | D: LatentSync stage | Accuracy and identity after mouth editing remain U, not guaranteed. |
| Starting frame | D: explicit Kling I2V first frame | D: ordinary I2V input image | An appearance image in motion mode is not silently reclassified as an exact first-frame constraint. |
| Ending frame | D: optional Kling I2V last frame | U in selected fallback modes | Joint ending-frame + motion-video + separate audio conditioning is not established in one selected route. |
| Vertical 9:16 deliverable | C: portrait still/driver, then verify or explicitly pad/crop final output | C: portrait conditioning and explicit final formatting | Kling accepts portrait inputs, but the inspected motion API lacks an explicit output aspect-ratio field; native exact dimensions are U here. TI2V's 704×1280 also needs formatting for exact 9:16. |
| Minimal visible artifacts | U | U | No model documentation or CPU registry test proves acceptable production quality. |

The primary can cover these tasks as different stages/modes, not all at once. A shot demanding both movement-video transfer and an exact ending frame is unresolved and must not be silently switched to another model or have a reference dropped. Camera changes must respect the selected mode's driver restrictions. Natural generated audio is not a substitute for a fixed approved voice.

## 4. Execution environment assessment

### Modal: preferred self-hosted GPU target, currently blocked/unverified

| Check | Observation on this machine/session | Assessment |
| --- | --- | --- |
| Public website | `https://modal.com/home` redirected to a sign-in page offering GitHub, Google, SSO or email. | Public reachability verified; authenticated workspace access **not available in the observed session**. No login, signup or payment was attempted. |
| Local access | `modal` not found on PATH; Modal SDK absent from the existing bundled Python. Default `~/.modal.toml` absent; no Modal environment-variable names were present. Values were never printed or retrieved. | No usable local authenticated route established. This does not prove no account or credentials exist elsewhere; previous-project directories were not searched. |
| Credit balance | No authenticated billing screen/API available. | **UNVERIFIED**. Advertised Starter credits are not the account's remaining balance. |
| Previous failed payment setup | No authenticated payment-status evidence available. | **UNVERIFIED and unresolved**, not assumed repaired. |
| Payment requirement | Current Modal GPU guide requires a valid payment method; billing guide also states a payment method is required. | The prior payment problem remains a practical execution blocker. [GPU guide](https://modal.com/docs/guide/gpu), [billing](https://modal.com/docs/guide/billing). |
| GPU capacity/quota | Public supported GPU types inspected; no allocation request made. | Published SKUs verified; live stock, account GPU entitlement, region and scheduling latency **UNVERIFIED**. |
| Local alternative GPU | `nvidia-smi` not found; a read-only Windows video-controller query could not access CIM. | Local GPU type/VRAM/CUDA capability **UNVERIFIED**. Do not assume this PC can run the fallback. |

Published Modal rates, in USD, were read from the [official pricing page](https://modal.com/pricing):

| GPU | Rate/second | Derived rate/hour | Role in assessment |
| --- | ---: | ---: | --- |
| A100 80 GB | $0.000747 | $2.6892 | Conservative initial large-model fit target; actual fit U |
| H100 SXM5 | $0.001192 | $4.2912 | Alternative 80 GB-class target; speed advantage U for this workload |
| L40S | $0.000553 | $1.9908 | Smaller-stage option; not assumed to fit the whole fallback |
| L4 | $0.000206 | $0.7416 | Smaller-stage option; actual fit U |
| T4 | $0.000150 | $0.5400 | Not assumed suitable for the large fallback components |

Starter advertises $30/month compute credits; actual balance remains U. CPU is $0.0000131/physical-core-second and RAM $0.00000222/GiB-second. Volume storage is $0.09/GiB-month beyond the included 1 TiB, and included egress depends on plan. These are published rates, not a quote for this account. No allocation or invoice was created.

**Storage/download planning, not an action:** sequential loading is necessary to avoid pretending all components fit simultaneously. Known repository footprints already total roughly 134 GB for Qwen, Animate and Turbo, before LatentSync, optional TI2V, libraries and scratch files. Reserve approximately 200 GB persistent plus 100 GB scratch as an initial planning allowance; exact selected-file total and peak disk/RAM are **UNVERIFIED**. Do not download duplicate repository variants by default. No weights were fetched. Modal recommends a persistent Volume for weights so they do not need to be fetched on every cold start. [Weight storage guidance](https://modal.com/docs/guide/model-weights).

Future self-hosting would require an authenticated Modal token, an enabled workspace/payment method, and compatible Python/PyTorch/CUDA/model dependencies. Public model cards do not by themselves establish all auxiliary download/gating requirements. Tokens belong outside recipes and version control; no token commands were executed. [Authentication/token reference](https://modal.com/docs/cli/latest/token).

### Most practical no-payment alternative

**Hugging Face ZeroGPU existing Spaces** are the best documented no-payment route for a limited manual feasibility check, not a production GPU reservation. Current official documentation offers free use; free signed-in accounts receive five GPU-minutes/day, unauthenticated visitors two. Available sizes are 48 GB and 96 GB RTX Pro 6000 Blackwell allocations; the larger size consumes twice the quota. A good-standing free personal account older than 30 days with verified email may host up to two ZeroGPU Spaces. Account eligibility, remaining quota, queues and complete-stack compatibility here are **UNVERIFIED**. No Space inference was invoked. [Official ZeroGPU limits](https://huggingface.co/docs/hub/en/spaces-zerogpu).

Wan's official repository links a publisher Animate Space, but its live operational status could not be verified through the research tool. Treat that demo as **UNVERIFIED**, not available capacity. Five daily minutes might not cover even one complete fallback video; measured runtime is unknown. Free demo access also does not automatically grant commercial rights or privacy guarantees for submitted production references. [Publisher's demo links](https://github.com/Wan-Video/Wan2.2).

Google Colab free is a secondary notebook possibility, but its official FAQ does not guarantee GPU type, availability, session length or capacity. It is not a verified 80 GB replacement. Actual account access was not tested. This assessment therefore identifies a no-payment experiment route, **not an established free end-to-end production solution**. [Colab FAQ](https://research.google.com/colaboratory/faq.html?hl=en).

## 5. Estimated cost per 5-second and 10-second video

### Primary: illustrative marginal cost for one candidate

Assumptions: one newly generated scene still, three image references charged at 1 MP each, a 2 MP still output, 1080p video, one motion render, one voice render, one sync-3 render at the quoted 25-fps billing basis; English text approximately 15 characters/second. No retries, tax, storage, subscriptions, minimum credit purchases, crop/resample or other processing included. These assumptions are not measured acceptance rates or exact speech duration predictions.

| Item | Calculation basis | 5-second candidate | 10-second candidate |
| --- | --- | ---: | ---: |
| FLUX.2 [pro] scene | $0.03 first output MP + $0.015 additional output MP + 3 × $0.015 reference MP | $0.090 | $0.090 |
| Kling 3 motion, 1080p | Published $0.168/output second | $0.840 | $1.680 |
| Eleven voice allocation | 75 / 150 characters; 1 credit/character, illustrative $6/30,000-credit subscription allocation | $0.015 | $0.030 |
| sync-3 | $0.133/second at 25 fps on the cited entry usage tier | $0.665 | $1.330 |
| **Illustrative total** | Sum; not an actual provider quote or cost per approved result | **$1.61** | **$3.13** |

Rate sources: [BFL MP rules](https://bfl.ai/pricing?category=flux.2), [Kling official USD rate card](https://kling.ai/document-api/pricing/base/video.md), [Eleven credit semantics](https://elevenlabs.io/docs/overview/intro), [Eleven plans](https://elevenlabs.io/pricing), [sync usage rates](https://sync.so/docs/product/billing). The allocated Eleven amount is a budgeting calculation, not a verified marginal API invoice rate; actual credit modifiers and plan terms must be checked.

For ordinary Kling 3 I2V at 1080p with no native audio, the published $0.112/second video rate yields approximately **$1.33 / $2.57** with the other assumptions unchanged. Reusing an existing approved scene removes $0.09 from either scenario. Three complete candidate attempts would cost roughly $4.83 / $9.39 in the motion scenario; human acceptance probability is **UNVERIFIED**, so cost per approved clip is also **UNVERIFIED**. Sync billing is frame-based: a different actual output FPS/frame count can change these figures.

These are not first-purchase totals. Eleven Starter currently lists $6/month after promotions; sync's cited Creator plan lists $19/month with watermark-free output, with generation usage separate. Such a subscription combination would start around $25/month before consumption and vendor credit-pack requirements. Existing paid plans, prepaid balances, minimum purchases, account discounts and sync-3 entitlement are **UNVERIFIED**. No promotion or free trial is assumed to fund commercial production. [sync plan guidance](https://support.sync.so/articles/9241555593-can-i-get-a-custom-pricing-plan-or-credit-pack-for-high-volume-video-processing).

### Fallback on Modal: unmeasured runtime sensitivity, not a benchmark

Actual 5/10-second stack runtime is **UNVERIFIED**. For planning only, assume sequential warm stages totaling 300–900 billed seconds for a five-second candidate, or 600–1,800 for ten seconds, with A100-80GB, eight physical CPU cores and 128 GiB RAM throughout. At the cited rates:

`rate = 0.000747 + 8 × 0.0000131 + 128 × 0.00000222 = $0.00113596/second`

| Scenario | 5 seconds of output | 10 seconds of output |
| --- | ---: | ---: |
| Illustrative warm compute budget | **$0.34–$1.02** | **$0.68–$2.04** |
| Measured cost / accepted result | **UNVERIFIED** | **UNVERIFIED** |

Real costs may lie outside those ranges. They exclude cold downloads/builds, retries, extra dependencies, output conversion and storage/egress beyond allowances. Credits cannot be subtracted until an actual accessible balance is verified. ZeroGPU has no cash compute charge within its free quota, but whether either clip completes within that quota is **UNVERIFIED**. This is why the fallback is not described as proven cheaper or free production.

## 6. Integration contract with the locked memory system

Inspected files: [store.py](../production_memory/store.py), [CLI](../production_memory/__main__.py), [existing reuse-cycle demonstration](../scripts/reuse_cycle.py). No implementation or record was changed. The following is a manual execution/capture contract for a future authorized step, not an adapter or implemented workflow.

### Planned input consumption

| Existing memory information | How a future operator could consume it | Unsupported or unresolved boundary |
| --- | --- | --- |
| Character ID + exact identity revision | Retrieve the immutable revision and explicitly approved identity references. Pass image bytes/instructions to the image stage; retain IDs/revision in local capture. | Vendors do not understand our registry IDs or enforce the revision. No embeddings/training or automatic reference selection is implied. |
| Face, full-body, skin, hair, outfit and environment roles | Bind selected image records to BFL's ordered image slots or Qwen's image list; preserve the slot-to-ID/checksum mapping. | Role names are intended purposes, not independently verified conditioning channels. Do not invent a separate model body-lock setting. |
| Approved scene | Consume its verified managed binary as video appearance/first-frame input for the chosen mode. | Motion-mode appearance conditioning is not documented as exact starting-frame enforcement. |
| Approved motion ID and segment bounds | Verify source generation/video, explicitly extract only the approved interval to a separate transport clip, then register that actual clip as a video reference with role `motion`. Preserve the original motion ID/boundaries and the transport reference ID/checksum. | Memory neither extracts clips nor validates the real media. The new transport reference is not automatically approved. Never upload the whole video while recording only a subsegment as actual use. |
| Approved voice reference | Establish/reuse an explicitly approved provider voice or feed the reference to fallback TTS. Register the resulting dialogue audio and approve it before use as the final lip-sync input. | A reference WAV is not itself a permanent provider voice ID. Actual provider enrollment, retained voice identity and delivery quality remain U. |
| Starting/ending images | Bind to Kling I2V `first_frame`/`last_frame` when that mode is chosen. | Last-frame-only, exact end-frame + motion transfer, and automatic substitution are not supported by this selected contract. |
| Effective instructions and parent recipe | Operator decides exact prompt, dialogue and parameter mapping; capture the original prompt unchanged and explicit deviations in the new generation. | An old seed/sampler/provider setting must not be transplanted to a different model. Unknown actuals stay UNKNOWN; no automated prompt rewriting. |
| Duration, resolution, FPS and capabilities | Request only supported values, inspect the actual returned media, and capture requested versus delivered values separately. | Five/ten-second exact delivery, vertical dimensions and cross-stage FPS/timing preservation remain U until tested. |

### Actual output and recipe capture

The existing `import-generation --data ...` supports images/videos, `prepared_shot_id`, `repair_of`, `declared_differences`, exact recipe parameters, typed `references_used`, `operational_metadata` and `external_asset_paths`. Use a new record for every actual image/video stage or repaired output. Link to the originating shot where applicable; do not present the plan's references as actual use.

An ordinary sequence would retain the still generation/recipe, import its image as a scene, obtain explicit scene approval, prepare a derived video shot with that approved scene, then capture the actual video. If a newly generated still changes a previously prepared plan, prepare a new derived shot rather than editing the historical package. The base motion/I2V output and lip-synced output should remain separate generation records. A final lip-sync repair can link to the raw video's generation through the existing `repair_of` field and record its source generation ID/checksum in settings. This preserves a validated upstream dependency without falsely assigning a new conditioning role to an input video.

Examples of actual typed use, to be filled with real approved IDs only in a later authorized execution:

```json
{
  "file": "<actual local output file>",
  "media_type": "video",
  "character_id": "<character ID>",
  "identity_revision": "<exact revision ID>",
  "prepared_shot_id": "<originating shot ID>",
  "declared_differences": "<operator declaration, or UNKNOWN>",
  "recipe": {
    "original_prompt": "<exact prompt actually submitted, or UNKNOWN>",
    "model_identifier": "kling-3.0 / motion-control",
    "model_version": "UNKNOWN",
    "provider": "Kling AI",
    "seed": "UNKNOWN",
    "duration_seconds": "UNKNOWN",
    "resolution": "UNKNOWN",
    "frame_rate": "UNKNOWN",
    "references_used": [
      {"type": "scene", "id": "<appearance scene ID>", "roles": ["scene_composition"]},
      {"type": "motion", "id": "<motion ID>", "roles": ["motion"], "start_seconds": 1, "end_seconds": 6},
      {"type": "reference", "id": "<registered extracted driver clip ID>", "roles": ["motion"]}
    ],
    "settings": {
      "actual_request_settings": "<exact non-secret request settings>",
      "provider_task_id": "<non-secret task ID>",
      "asset_slot_bindings": "<ordered ID/checksum to provider-input mapping>",
      "segment_transport_sha256": "<hash of the actual extracted segment>"
    },
    "workflow_configuration": "<exact stage configuration, or UNKNOWN>",
    "actual_cost": "UNKNOWN"
  }
}
```

This is a schema illustration, not a runnable production submission. The example segment is exactly five seconds, but those boundaries must match an existing registered motion record. The literal model/version fields must be replaced by the actual exposed identifiers; no backend revision is invented. Unknown delivered metadata is measured later before capture when possible, never replaced with requested values by assumption. Known actual generation settings belong in `recipe.settings`; timestamps/logging belong in `operational_metadata` only when non-semantic.

**Audio capture limitation:** `import-generation` accepts only `image` and `video`. TTS audio cannot receive a first-class audio generation record through this locked interface. It can be imported as a `reference` with `media_type: audio`, role `voice`, character/revision association and checksum, then explicitly approved. Preserve the exact TTS text, model/voice ID, parameters, source voice-reference IDs and actual cost in the downstream video's open recipe settings/workflow provenance. That is embedded provenance, not an audio-generation registry. IDs mentioned only inside opaque settings do not become automatically validated dependencies; the original voice-source provenance therefore requires an independent operator integrity check. If first-class standalone TTS recipe/review history is mandatory, that is an unresolved future requirement; no workaround that fabricates a video or role was implemented.

For a final sync/LatentSync result, record the actual dialogue-audio reference, source video ID/checksum and repair link. Do not list face/body/motion images as directly consumed by the lip-sync model when it only received video/audio; their real upstream use remains connected through the source generation and shot lineage. Generated audio and appearance identity remain subject to separate operator approval.

**Costs:** `recipe.actual_cost` can preserve a known provider-reported amount, currency/unit and component breakdown. Keep estimated budgets separate from actual charges; a resource-unit deduction is not an actual USD invoice unless the conversion is known. Attribute each stage once, with any aggregate labeled to avoid double counting. Modal billing attribution would need the actual runtime/resources and billing record. When cost is unavailable at import, use UNKNOWN. There is currently no cost-amendment command for immutable recipes; later invoices cannot silently overwrite them.

**Approvals and integrity:** normal approved retrieval and shot preparation validate the known dependency graph, not just an output file. Select each reusable asset explicitly and recheck its current approval. Outputs start UNREVIEWED. Record only the operator's APPROVED_RECIPE, REPAIR_CANDIDATE or REJECTED_RECIPE decision; preserve issues/times and the raw failed attempts. A successful API task does not approve visual quality, and motion approval never approves the whole video. Keep final packages PREPARED with compatibility unverified until real model-specific validation exists.

**Transport/authentication:** local paths are not provider-accessible URLs. A later operator must use an explicitly authorized upload/base64 route and preserve stable ID/checksum bindings. The locked library does not provide an uploader, media probe, cropper, model client, voice enrollment or inference scheduler. No such implementation was added. Never put auth headers, API keys, signed-URL credentials or account secrets in recipe JSON, logs or this repository. The exact creative prompt/settings can be preserved without archiving secret-bearing transport data.

## 7. Blockers and decision gate

1. **Modal access/billing unresolved:** no authenticated workspace, balance, valid payment method, GPU entitlement or allocation was verified. The previous failed payment setup cannot be treated as fixed.
2. **Primary service access/funding UNVERIFIED:** no BFL/Kling/Eleven/sync account entitlement, active model list, prepaid balance or usage authorization established. The present task prohibits paid calls and spending.
3. **Production library is empty:** no actual approved character revision, face/body references, scene, motion segment or voice reference exists for an empirical test. Synthetic registry tests cannot substitute for them.
4. **Quality UNVERIFIED:** facial/body consistency, natural movement/expression, final lip sync, artifact rates and voice stability have not been evaluated on this project. Sequential lip editing could alter identity or introduce artifacts; the composed stack is untested.
5. **Unsupported combinations remain explicit:** exact end-frame plus movement-video control and new voice waveform in one selected video call is not established. Exact 9:16 delivered dimensions, timing, model FPS and cross-stage preservation need validation.
6. **Fallback readiness UNVERIFIED:** GPU fit, complete disk/dependency manifest, measured runtime, non-English voice needs and all auxiliary/commercial license conditions remain unresolved. Free shared GPU access is not a capacity guarantee.
7. **Locked-interface limits:** no native audio-generation record, transport-clip extraction/upload, media metadata probe or post-import cost amendment exists. Existing manual image/video capture is usable; unsupported features were not silently invented.

**NO-GO for implementation, downloads or generation at the end of Step 3A.** The report provides a primary/fallback selection for a later, separately authorized evaluation. Advancing would require accessible execution resources, any necessary funded-service authorization, approved real assets, applicable usage rights and a human-reviewed model-specific pilot. No production-quality or generation-ready claim is made. Step 3A stops here.

## 8. Preservation evidence

Before writing this report, SHA-256, size and last-write time were captured for all **45 existing non-Git project files**, including the locked code, tests, historical fixtures, reports, caches and production database. Final comparison showed every existing file unchanged and only this report added. Production database: **0 records**, **0 media assets**, 16,384 bytes, SHA-256 `d02af1c627d20961d0453940aaac722a8b31c4c977215e088e4864daaedd1e1f`. The database was inspected read-only; it was never opened through `Library` for this step. No earlier test transcript is presented as a new quality test or rerun.
