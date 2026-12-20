# Five-model production engine

The offline CLI binds approved Production Memory references, immutable character profiles, generation settings, and correction configurations into reusable 15-second shots. It turns a persisted review of a specific video into a request for one optional correction. Every request carries `execution_authorized: false`. The CLI makes no calls to Modal or model runtimes. Local worker entry points are available to a future authorized, isolated controller. The LongCat CP2 controller, runtime image, checkpoint manifest, model Volume, and 12-second recipe are preserved.

Use [Provisioning and first integrated test](PROVISIONING.md) for exact revision-pinned acquisition commands, local wheelhouse setup, runtime receipts, and the fresh Qwen voice workflow. `provision.py plan` is print-only.

## CP2 billing and production budget

Modal’s December CSV and closed hourly billing report agree on **$2.24878888 gross** for the stopped CP2 app in `main`, inside its **$3.00** benchmark cost gate and **$6.00** attempt ceiling. Last verified available credits were **$23.24** with **$0.00** paid spend and a **$0.00** paid spend limit. Reserve **$20.00** for production. The maximum provisional qualification allowance is **$3.24 before storage** and requires explicit authorization. Invoice settlement remains unverified. [Normalized report](../../report.csv) · [Closed-hour reconciliation](../longcat_stage5_cp2/outputs/4520a866f86af4de3fbe0512941c5e8256056ba6d475ac894602da301f9b54a0/closed-hour-billing.json) · [Modal billing](https://modal.com/settings/nitish-70583/usage)

| Approved videos | Maximum all-in average from $23.24 | With an illustrative $3 reserve |
| --- | ---: | ---: |
| 20 | $1.162 | $1.012 |
| 30 | $0.774666… | $0.674666… |
| 40 | $0.581 | $0.506 |

The maximum includes failed attempts, speech, corrections, storage and delivery if covered from the same budget. At the measured 12-second CP2 cost, the balance funds at most **10 comparable attempts**, or **8 approvals** at an illustrative 80% acceptance rate across those ten attempts. Twenty and forty would cost **$44.98** and **$89.95** respectively at that measured rate, even with perfect acceptance and zero add-ons. These are arithmetic scenarios. Actual 15-second generation cost, correction frequency, approval yield, and future storage usage remain unverified. The existing 63.16 GB Volume is approximately 58.83 GiB, or **$5.29 per 30-day month** at the sealed $0.09/GiB-month rate. Reserve only projected storage for the remaining production window and confirm its billing treatment. [Modal budgets](https://modal.com/docs/guide/budgets) · [Modal rates](https://modal.com/pricing)

### Measured baseline

| 12-second metric | One H200 | Two H200s |
| --- | ---: | ---: |
| Denoising | 753.70 s | 382.52 s |
| Controller wall time | 1,061.79 s | 698.70 s |
| Modal provider-attributed gross usage | $2.08330362 | $2.24878888 |

CP2 passed the benchmark speed, objective media, cost and termination gates. It delivered 300 frames with the original encoded audio timeline. The operator rated the existing result **2/10**, so it is a technical reference. Denoising is the largest measured latency contributor and alone exceeds **300 seconds**. H200 usage accounted for **$1.83698885** and RAM for **$0.37696926** of the **$2.24878888** attempt. At the sealed **$12.21720/hour** allocation rate the **$0.50** cost target buys about **147 seconds** before speech, corrections, storage, retries, or delivery. First establish an operator-approved quality baseline, then remeasure denoising and peak host RAM before proposing acceleration or right-sizing. [CP2 A/B assessment](../longcat_stage5_cp2/outputs/4520a866f86af4de3fbe0512941c5e8256056ba6d475ac894602da301f9b54a0/final-ab-assessment.json) · [Sealed benchmark](../longcat_stage5_cp2/README.md)

## Worker handoffs

Each model has an independent manifest entry and a file-based handoff. Model workers can be versioned and replaced independently. A worker receipt should carry the adapter revision, code and checkpoint digests, input and output hashes, exact settings, timings, and actual or unknown costs. Run no worker from a `PREPARED_OFFLINE` plan. Add a worker only with separately pinned dependencies, assets, evidence and authorization. Keep Qwen and all three correction runtimes out of the LongCat environment.

| Model | Input and conditional use | Documented compatibility and remaining gate |
| --- | --- | --- |
| **LongCat Video Avatar 1.6** | Approved portrait PNG, versioned positive shot and motion directions, approved mono PCM speech. Preserve BF16, both LoRAs, FlashAttention, full-frame VAE decoding, eight-step schedule and native 736×1248 geometry. | MIT weights. The new worker uses five 93-frame segments with 13-frame overlap, for up to 413 native frames. Delivery takes the first 375 at 25 FPS and reapplies the approved 702×1248 crop. CPU tests validate the exact output timeline, crop and lossless export. GPU join behavior, memory, actual bitrate, latency and cost remain unverified. [15-second worker](longcat15.py) · [Pinned upstream runner](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/run_demo_avatar_single_audio_to_video.py) · [Official license](https://github.com/meituan-longcat/LongCat-Video#license-agreement) |
| **Qwen3-TTS 1.7B Base** | Use an existing approved take first. Otherwise use the `12Hz-1.7B-Base` voice-clone API with approved voice reference, its exact transcript, language and target dialogue. Save the raw output and its native rate. Approve pronunciation, pacing, voice consistency and the resulting 48 kHz PCM shot audio before conditioning LongCat. | Model card Apache-2.0. A pinned `qwen-tts` and tokenizer closure, speaker rights, local repeatability, and measured duration and costs are open. The upstream API returns the sample rate and provides no verified exact-15-second speech guarantee. The planner rejects short or long final takes. Preserve silent-tail decisions explicitly and avoid truncating speech or silently stretching it. [Official model card](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base) · [Voice-clone API](https://github.com/QwenLM/Qwen3-TTS/blob/main/qwen_tts/inference/qwen3_tts_model.py) |
| **MuseTalk 1.5** | Candidate-only repair when the operator identifies lip-sync errors and the face, motion, scene and original speech are otherwise usable. Provide the current video and original speech at the existing 25 FPS timeline. | Upstream uses 256×256 face crops and documents PyTorch 2.0.1/CUDA 11.8 plus MMLab packages. Keep this closure separate. The V100 developer throughput claim does not establish measured full-clip latency. Its MIT weight notice separately asks about HDTF commercialization and lists auxiliary terms. Production commercial eligibility, facial edges, teeth, detail and repeatability remain open. [Official runtime](https://github.com/TMElyralab/MuseTalk) · [Weight and dependency notice](https://huggingface.co/TMElyralab/MuseTalk/blob/main/NOTICE) |
| **TaoMate-FVSR** | Candidate-only face-texture restoration with the original approved voice track and an approved matching frame. Compare the full-scene composite against the unmodified video. Hold if identity, facial motion or lip-sync changes. | Apache-2.0 core code and checkpoint. The full-scene path uses Wan VAE, HuBERT, pose and face auxiliaries. Upstream calls out separate GPEN and weight terms. Use the shipped offline option with pinned local assets when available. Companion rights, reference and mask behavior, GPU requirements and latency remain open. [Official implementation](https://github.com/TaoLiveAIGC/TaoMate-FVSR) · [Checkpoint](https://huggingface.co/TaoLiveAIGC/TaoMate-FVSR) · [Third-party notices](https://github.com/TaoLiveAIGC/TaoMate-FVSR/blob/main/THIRD_PARTY_NOTICES.md) |
| **FlashVSR+ Turbo** | Candidate-only use when an explicit larger 9:16 resolution is required. Upscale last. Preserve the original approved audio and frame timestamps. Inspect texture shimmer, edge ringing, hair, mouth detail and motion at normal speed. | Apache-2.0 upstream and checkpoint listing. Its Linux CUDA-only worker has separate sparse-attention requirements and a 128-pixel grid on both axes. The locked portrait does not align. A proposed 1080×1920 path tests padding 702×1248 to 768×1280, processing to 1536×2560, removing the scaled padding and resizing the 1404×2496 content to delivery size. The stage does not automatically apply this transform. Crop behavior, mask-free framing, motion-sensitive temporal compression, runtime and all-in cost need validation. [Official requirements and preprocessing](https://github.com/OpenImagingLab/FlashVSR_Plus) · [Model weights](https://huggingface.co/ruchangyao/FlashVSR_plus) |

## Review and production gate

1. Verify the intended character revision, exact dialogue and voice authorization. Listen to the 15-second approved speech before using it as the single audio source throughout the job.
2. Retain native and delivery MP4s and the LongCat receipt. Check timestamps, decoded frames, dimensions, encoded audio and source hashes. Review the full shot with sound, including every continuation boundary and close-up articulation. The requested 9.9/10 realism is an aspiration. Existing human review decisions remain the acceptance authority.
3. Skip all corrections on a clean approved shot. A repair review selects one issue. Compare that candidate to its unchanged source at the same frame indices using the exact original audio track. Keep the candidate only after human confirmation that the named defect improved and there is no visible regression in identity, texture, movement, sync or scene continuity. Each additional correction needs a new review. Severe identity, voice, scene or movement defects return to the operator.
4. Before claiming five-minute production, record elapsed time from speech intake through generation, applicable correction, validation and delivery, including startup and transfer. Record approval wait separately and include it in a promised turnaround. Report cost per approved video as total attributed campaign costs, including failures, divided by human-approved deliveries. A 15-second replacement path and that turnaround and cost remain unverified.

## Local use

Run from `migration/five_model_pipeline` with Python 3.11 or later. Use the pinned WSL interpreter if needed. The CLI only emits JSON to standard output. Save submissions and results in a private workspace location such as the ignored `operator-input` directory.

```text
python -B -m unittest -v
python -B pipeline.py models
python -B pipeline.py budget --credits 23.24 --attempt-cost 2.24878888
python -B pipeline.py prepare path/to/shot.json
python -B pipeline.py route path/to/candidate.mp4 path/to/review.json
```

`shot.json` contains `shot_id`, `character_id`, `identity_revision`, `prompt`, `dialogue` and `portrait`. Supply either `speech` or `voice_reference` when available. Each asset object contains `path`, `sha256` and the operator’s `approval_id`. A `voice_reference` also contains `transcript`. A missing asset is reported as a blocker. File checks cover SHA-256, PNG headers and PCM WAV structure. Full PNG decode and approval-record validation belong to the execution adapter and review process.

`review.json` contains `review_id`, `source_sha256`, `decision` and `issues`. Use the existing `APPROVED_RECIPE`, `REPAIR_CANDIDATE` or `REJECTED_RECIPE` decision. A request for correction also supplies `correction_issue` selected from an issue in the review and `previous_corrections` if the clip already passed through a correction. A resolution repair requires `delivery_target` with explicit `width` and `height`. The route records an intent and keeps the original artifact authoritative until review.

### Repeatable production commands

Use a separate local SQLite catalog, such as `../../operator-input/engine.sqlite3`, and save each emitted JSON object before passing it to the next command.

```text
python -B production.py --catalog ../../operator-input/engine.sqlite3 settings settings.json
python -B production.py --catalog ../../operator-input/engine.sqlite3 correction correction.json
python -B production.py --catalog ../../operator-input/engine.sqlite3 profile profile.json
python -B production.py --catalog ../../operator-input/engine.sqlite3 shot shot-request.json
python -B production.py --catalog ../../operator-input/engine.sqlite3 matrix matrix-request.json
python -B adapters.py next prepared-shot.json
python -B adapters.py normalize-take /path/to/ffmpeg raw-speech.wav actor-take.wav
python -B adapters.py review ../../operator-input/engine.sqlite3 job.json delivery.mp4 decision.json
python -B adapters.py next prepared-shot.json --catalog ../../operator-input/engine.sqlite3 --candidate delivery.mp4 --review repair-routing.json
```

- `settings.json` contains `name`, `voice_language`, `approval` with `operator` and `evidence`, and five explicit `directions` named `background`, `expressions`, `body_movement`, `articulation`, and `lighting_and_texture`. The new shot's `scene` is followed by these approved directions in a fixed order. The same prompt and original portrait condition each continuation through the existing LongCat runner. Prompting and latent continuity are supported mechanisms. Their creative effect must be judged on outputs.
- `correction.json` contains `name`, `model`, `approval`, and `options`. Supported options are `extra_margin` and `batch_size` for `musetalk`, `scale` for `taomate_fvsr`, and `temporal_compression` for `flashvsr_plus`. Profiles may omit any correction. Assembly blocks a correction when its model configuration was never approved.
- `profile.json` contains `name`, `approval`, `character_id`, `identity_revision`, `portrait_reference_id`, `voice_reference_id`, `voice_transcript`, `settings_fingerprint`, and a `corrections` mapping from worker slot to approved configuration fingerprint. References must already be approved in Production Memory and belong to that identity revision. Catalog writes never modify the Production Memory database. Existing profiles remain bound to their exact settings when a newer revision is recorded.
- `shot-request.json` contains a `profile_fingerprint` and a `shot` object with `shot_id`, `scene`, `dialogue`, and optionally `speech`. Supply the exact approved WAV and its `path`, `sha256`, `approval_id`, `approval`, `voice_sha256` and `dialogue`. A Qwen take enters this same workflow only after listening and approval. `normalize-take` outputs PCM24 and permits tail silence only with `--allow-tail-padding`. Longer takes require a new reading.
- `matrix-request.json` contains `cases` with `profile_fingerprint` and a `scripts` list of shot objects, plus `repeats`. Use two or more characters, two or more dialogues per character, and two or more repetitions. Each run gets the same sealed semantic inputs for that case. Candidate reviews must explicitly check identity, voice, eyes and expression, body and anatomy, background, lip-sync, texture and lighting, continuations, and artifacts and detail. A correction review also uses `--parent` to verify the earlier video hash and exact encoded audio packets.

### Qualification boundary

`adapters.execute_worker` is the isolated Python worker handoff. It checks the sealed job and runtime receipt, expiry, one-attempt approval, provider-credit reserve, and a conservative LongCat rate scenario before reusing the sealed mount configuration. The local catalog consumes the authorization atomically. The caller supplies an already provisioned network-isolated environment, fresh artifact measurements, and provider-side timeouts and replay protection. No cloud launch command is part of this integration. Worker deadlines do not reserve or cap real provider billing.

LongCat uses the verified two-rank CP2 source overlay and verifies the model cache before inference. The new duration exposed a stream-copy boundary risk in a CPU test with reordered H.264 frames. The worker keeps the native file and makes the 375-frame delivery from a decoded crop using lossless H.264. Its additional encode time and output size must be measured on a live qualification, with the existing transfer cap enforced.

`python -B -m unittest -v` passed **27 tests in 11.118 seconds** in the pinned Python 3.11.18 runtime. The interrupted run initially reproduced one TaoMate fixture error from a missing test helper. The final suite covers worker commands, synthetic identity and fresh-speech provenance, immutable revisions, combined budget admission, replay, hash-checked local staging, and real FFmpeg and PyAV frame and audio checks. All four print-only provisioning inventories succeeded. All **98** historical files in the preservation inventory matched. All auxiliary runtime closures, fifth-segment live inference and creative acceptance remain unverified. The **300-second**, **$0.50 all-in**, **20–40 approved videos** and **9.9/10** gates remain open.
