# Step 3C.4 — LongCat runtime implementation

**14 December 2026, Asia/Calcutta.** Starting point: [locked Step 3C.3 preflight](step3c3-longcat-execution-preflight.md). Project directory and Git root were verified before changes. LongCat Avatar 1.6 remains the primary testing candidate; MiniMax remains on hold. No model selection was reopened.

**Local implementation: PASS within the CPU-tested scope. Execution readiness: NO-GO.** This step delivers a working local CLI, dependency/source locks, checksum-addressed downloader, isolated LongCat controller, future Modal adapter and container entry point. It does **not** claim a built/import-tested container or a successful H200 generation. No billable operation was performed.

## 1. Delivered implementation

| Component | Implemented behavior |
| --- | --- |
| [CLI and instructions](../preflight/step3c4/README.md) | Inspect, audit, create unapproved plans, seal edited plans, validate, build, download, verify models and generate. Side-effect commands require `--execute` and matching explicit authorization. |
| [Configuration and authorization](../preflight/step3c4/core.py) | Immutable quality baseline, bounded profiles, finite Decimal budgets, semantic SHA-256 fingerprints, bundle/manifest checks, explicit asset evidence and durable exclusive authorization claims. |
| [Model storage](../preflight/step3c4/models.py) | Streaming SHA-256/size validation, one-request downloads, content-addressed objects, hardlinked loader layout, restart reuse and corruption detection. Optional authorized upload to dedicated Modal Volumes. |
| [Controller](../preflight/step3c4/controller.py) | One attempt, independent deadline, `try/finally` termination, lost-create-response cleanup, bounded status/billing checks, output retrieval only after confirmed termination. |
| [Modal adapter](../preflight/step3c4/modal_backend.py) | Existing prepared image/Volumes only; one named H200 Sandbox; blocked network; no injected secrets; no generation retries; checksum-verified retrieval and pending billing evidence. |
| [Container specification](../preflight/step3c4/runtime/Dockerfile) | Digest-pinned CUDA base, checksum-pinned Python/FA2 sources, 91-package hashed lock, pinned official code and CPU-only import probe. **Not built.** |
| [Runtime entry point](../preflight/step3c4/runtime/execute.py) | Exact official eight-step recipe, local verified weights, approved image/speech, native export, declared crop, frame/geometry/AV-timeline checks and UNREVIEWED receipts. **Not executed.** |
| [Tests](../preflight/step3c4/tests/test_runtime.py) | Synthetic local tests with injected backends; no SDK/network/model/GPU execution. |

No production-memory code is imported by this package. It does not register, approve or change production assets. The existing three human review decisions remain authoritative if an eventual output is manually imported through the locked interface.

## 2. Dependency blockers resolved at packaging/metadata level

### MDX-only commercial-compatible path

The stock `audio-separator==0.30.2` distribution is deliberately **not installed**. Its broad architecture closure introduces `diffq`, whose noncommercial terms are unsuitable for this path. Instead, six exact upstream MIT files, including the license, are vendored with SHA-256 provenance in [mdx-vendor.json](../preflight/step3c4/runtime/mdx-vendor.json). A small separate `Separator` facade supports only the official **Kim_Vocal_2.onnx** call.

The vendored MDX/STFT/normalization code is unchanged. The facade preserves the selected defaults: 44.1 kHz, normalization 0.9, segment 256, hop 1024, overlap 0.25, batch 1 and denoise off. The unchanged LongCat batched separation helper uses batch 2. A narrow loader subclass checks the CUDA provider and disables ORT provider-failure fallback; its inference calculation is unchanged. Other models, Torch conversion paths, generic downloads and architecture selection are rejected. Numerical equivalence and actual CUDA initialization remain **UNVERIFIED**, rather than being inferred from source identity. [Upstream MIT license](https://github.com/nomadkaraoke/python-audio-separator/blob/v0.30.2/LICENSE), [official separation helper](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/longcat_video/audio_process/vocal_separator.py), [excluded diffq license](https://github.com/facebookresearch/diffq/blob/main/LICENSE).

| Previous blocker | Implemented resolution |
| --- | --- |
| Unavailable `libsndfile1==0.0.1` Python package | Omit the invalid declaration; `soundfile==0.13.1` Linux wheel supplies libsndfile. Future CPU probe imports SoundFile. |
| Unavailable `tritonserverclient==0.0.6` | Omit unused server client; selected standalone runner does not use it. Torch's own compatible Triton remains in the resolved lock. |
| Stock separator pulls noncommercial `diffq` | Do not install stock separator or Demucs. Vendor only the selected MIT source subset and its explicit inference dependencies. |
| Unpinned/transitive requirements | Store the complete 91-package resolution with hashes and a version/license-evidence inventory. FA2 source build is pinned separately. |
| FFprobe system-package dependency | Narrow PyAV shim implements only the exact upstream duration query. All other invocations fail. FFmpeg comes from pinned imageio-ffmpeg; no mutable apt repository is used. |

**Actual verification:** uv 0.9.18 resolved **91 exact packages successfully, exit 0**, targeting Python 3.10 / Linux x86_64-manylinux_2_28, with `--no-build --no-python-downloads` and hashes. No inference packages were installed. The host has Python 3.14 rather than 3.10; uv warned that a build would use the host interpreter, but source builds were disabled during this metadata resolution. This is evidence of dependency resolution, not executable import compatibility.

Reproduction command, using a separately installed uv 0.9.18:

```powershell
uv pip compile preflight/step3c4/runtime/requirements.in --python-version 3.10 --python-platform x86_64-manylinux_2_28 --no-build --no-python-downloads --no-config --no-header --generate-hashes --emit-index-url --index-strategy unsafe-best-match --index https://download.pytorch.org/whl/cu124 --default-index https://pypi.org/simple -o preflight/step3c4/runtime/requirements.lock
```

This command regenerates a **new Step 3C.4 file**, and may see newly published transitive versions; the committed-to-disk lock is the installation authority. Review any regenerated changes and create new plan fingerprints. [uv compile documentation](https://docs.astral.sh/uv/pip/compile/).

The offline audit passes: no `diffq`, `demucs`, stock `audio-separator`, `libsndfile1` or `tritonserverclient` distribution in the lock; no diffq/Demucs/network imports in the MDX subset; all six vendor hashes match. All 91 inventory entries have license metadata or version-specific upstream evidence. SentencePiece's missing PyPI license fields are resolved through its [v0.2.1 Apache-2.0 license](https://github.com/google/sentencepiece/blob/v0.2.1/LICENSE). Metadata is not a substitute for checking final binary notices.

The selected model/code retains its [MIT release terms](https://huggingface.co/meituan-longcat/LongCat-Video-Avatar-1.6/blob/acfc628244201fc53fb6fe8a8903c5bac9bdf68f/README.md). Whisper/UMT5/Wan provenance and terms remain as documented in Step 3C.3. Kim's [author permission](https://github.com/KimberleyJensen/kmdx-net_music-source-separation/issues/3#issuecomment-5959739555) permits commercial use; it is not relabeled as an MIT checkpoint. Preserve the upstream MIT notice, model notices, Apache notices and [FFmpeg build-specific obligations](https://ffmpeg.org/legal.html). CUDA/cuDNN packages remain subject to applicable [NVIDIA terms](https://docs.nvidia.com/cuda/eula/index.html); excluding diffq does not make those proprietary components MIT. Final image inventory/license-notice inspection remains a setup gate. No H3 territorial permission is inferred or transferred.

## 3. Exact pinned runtime and generation baseline

| Setting | Selected input |
| --- | --- |
| Avatar checkpoint | `meituan-longcat/LongCat-Video-Avatar-1.6@acfc628244201fc53fb6fe8a8903c5bac9bdf68f` |
| Shared components | `meituan-longcat/LongCat-Video@03b55529b1d1d4045f5fbe14d65c8c6e8116b278` |
| Inference source | `meituan-longcat/LongCat-Video@58eb336edc5c8c63389838727e40b8c18434e54e` |
| CUDA base | NVIDIA CUDA 12.4.1/cuDNN Ubuntu22.04 amd64 image, digest `sha256:0a1cb6e7bd047a1067efe14efdf0276352d5ca643dfd77963dab1a4f05a003a4` |
| Python | Standalone CPython **3.10.19**, release20251014; archive SHA-256 `85c96114de83d783db18137f3858bcd3b5a9c4cbe9053f0072d7b5f52154a8c9` |
| PyTorch family | Torch **2.6.0+cu124**, torchvision **0.21.0+cu124**, torchaudio **2.6.0+cu124** |
| Main libraries | Transformers **4.41.0**, Diffusers **0.35.1**, NumPy **1.26.4**, ONNX Runtime GPU **1.20.2**, SoundFile **0.13.1** |
| FlashAttention | **2.7.4.post1** source SHA-256 `f03485c9a49a4d68d0733acdcad80ab0e72afa025a777fdc2966ceccf9d51765`; force local CPU-host CUDA compilation for SM90, MAX_JOBS2, no guessed prebuilt wheel |
| Precision/attention | Original BF16 DiT/text/VAE loading; released Whisper/MDX behavior; FA2, no quantization or DiT/VAE compilation |
| Schedule | Eight steps, both original adapters, `mix_steps=4`, `mix_alpha=1.0`, text/audio CFG1.0 |
| Workload | Four segments,93 frames each,13 overlap →333 frames of work;25 FPS; single rank/context parallel1; stock seed42 |
| Native portrait | `resolution=720p`; 9:16 reference selects **736×1248** native bucket; no lower-resolution generation |
| Delivery | Original12s speech;300 video frames;702×1248 exact9:16 via explicit approved16-left/18-right H.264 display crop; no video rescale/re-encode |
| GPU/host | **H200:1**, nominal141GB VRAM; CPU `(4,4)` physical cores; RAM `(262144,262144)` MiB =256GiB; regionNone |
| Model storage | 40 SHA-256-pinned files, **63,163,395,226 bytes /58.8255GiB**; model-store free-space gate adds5GiB |

All other exact dependency versions/hashes are in [requirements.lock](../preflight/step3c4/runtime/requirements.lock), with evidence in [dependency-manifest.json](../preflight/step3c4/runtime/dependency-manifest.json). The Dockerfile pins all fetched build inputs; a final built image digest and bit-identical compiler output are **not yet verified**. Docker/BuildKit is absent locally. Actual image size, build memory/disk demand, FlashAttention compilation/import and Modal driver compatibility remain **UNVERIFIED**.

Only29 selected official code/license files are staged, each checksum-verified against [source-manifest.json](../preflight/step3c4/runtime/source-manifest.json). The future CPU build runs `pip check` and imports the complete selected runner/MDX/FA2 path without weights or CUDA access. It must succeed before recording `imports_passed`. Reference sources: [pinned official runner](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/run_demo_avatar_single_audio_to_video.py), [pinned shared checkpoint](https://huggingface.co/meituan-longcat/LongCat-Video/tree/03b55529b1d1d4045f5fbe14d65c8c6e8116b278), [Python release](https://github.com/astral-sh/python-build-standalone/releases/tag/20251014), [FlashAttention release](https://pypi.org/project/flash-attn/2.7.4.post1/).

The H200 memory/time fit is still **documented candidate feasibility**, not a measurement. Four CPUs replace the previous eight to reduce host overhead; this changes no precision, sampling or pixels. It may lengthen CPU preprocessing. RAM is retained at256GiB until measured; no unsupported128GiB assumption is introduced. Scratch/output and image-layer disk peaks must be measured on the authorized host; they are not inferred from weight size.

The official native mux and H.264 display-crop behavior remain unverified on actual output. Runtime checks demand the expected decoded dimensions,25FPS,300 delivery frames, and audio start/duration within50ms of the12s timeline. These technical checks cannot establish lip synchronization, realism, acceptable framing or identity. If they fail, stop and preserve evidence; no fallback encode, retry or silent quality change.

## 4. Model preparation and storage are separate from GPU execution

[models.json](../preflight/step3c4/models.json) supplies a complete40-file manifest with repository/revision/path/size/SHA-256. Previously unhashed small configuration/tokenizer metadata now has actual SHA-256 values. Weight checksums come from pinned official LFS metadata; no weight bytes were downloaded here.

Future local layout:

```text
C:/AI-Video-Cache/longcat-step3c4/       # explicit suggested path, not created
  objects/sha256/<digest>             # one copy per unique binary
  models/LongCat-Video/...            # hardlinks into objects
  models/LongCat-Video-Avatar-1.6/...
  models-ready.json                   # atomic integrity receipt, not approval
```

The CPU-side downloader checks capacity before streaming, hashes/limits each response, fsyncs temporary files, publishes exclusively, and rehashes existing objects before reuse. Interrupted/oversized/corrupt downloads do not publish a false ready receipt. No automatic HTTP retry or resume. The hardlinked sibling layout preserves the official loader's relative paths without another63GB copy. Unsupported hardlinks fail explicitly. Optional Modal upload sends the loader layout once, not both object/layout copies. A conflicting remote manifest stops; the GPU entry point always rehashes all40 files even if a ready marker exists.

The storage plan uses dedicated newly approved test Volumes, never production storage. Prefer a cache outside OneDrive; Git ignore does not prevent OneDrive synchronization. This implementation changes no OneDrive settings. Only new implementation cache/state/output/build paths can be written inside the existing project.

The future local Docker build produces no weights and does not push/deploy to Modal. Registry upload and a CPU-only Modal image import need a selected host/registry and separate authorization within the setup allowance. Record an actual immutable registry digest **and prepared Modal `im-...` ID**. PhaseB calls `Image.from_id` and refuses a missing ID, so it cannot implicitly prepare a registry image during GPU creation. No automatic registry-upload/image-import tool is provided for an unspecified registry; this is an explicit remaining setup gate. [Modal image API](https://modal.com/docs/reference/modal.Image).

## 5. One-attempt execution and financial safeguards

The new controller reuses Step3C.2 concepts without importing or changing the H3 implementation. Before any SDK preparation/allocation it validates baseline, runtime evidence, source/image/model hashes, approved inputs, crop approval, finite budget and one explicit authorization bound to the plan fingerprint. Local paths are excluded from semantic fingerprints; asset hashes, dialogue/prompt, model parameters, resources and budget are included.

An exclusive/fsynced claim consumes the authorization even if interrupted; a partial claim also prevents reuse. This is a **single-host local ledger**, not a distributed lock: do not run cloned/synced ledgers concurrently or delete claims to retry. Approval JSON records operator evidence; it is not cryptographic user authentication.

| Bound | First/recurring profile |
| --- | --- |
| Attempt count | One named Sandbox, one inference invocation; no allocation recreation or generation retry |
| Independent deadline |2670s from before preparation/create, driven by a separate timer |
| Server lifetime |2700s, supplied to Sandbox creation |
| Command | GNU timeout2520s, TERM then KILL after5s; `torchrun --max_restarts=0` |
| Shutdown | `finally` requests scoped `terminate(wait=True)` on success/failure/cancellation/lost create response; status checked separately |
| Retrieval | Only after confirmed termination; stream native/delivery files, check sizes/SHA-256, publish verified files and receipt |
| Billing | Persist workspace before/after snapshots; scoped settled attempt cost remains UNKNOWN until actually reconciled |

The adapter snapshots and rehashes operator inputs before upload, uses no injected secrets or outbound runtime network, and never returns raw process exceptions to the terminal. `resource.json` records the scoped name/ID for recovery when available. Resource status must be TERMINATED and the terminate request must have returned before cleanup is CONFIRMED; NOT_FOUND is not treated as proof of termination. [Modal persistence/termination semantics](https://modal.com/docs/guide/sandbox-files).

`result.json` reports execution, cleanup, resource, outputs, billing, elapsed time and `production_approval: UNREVIEWED`. `billing.json` preserves aggregate evidence; it does not label a workspace delta as an attempt cost. A completed video with pending billing is not financially closed. SDK transport retries/provider rescheduling, process death, late create responses, unavailable status and delayed accounting remain real limitations. Local timers/cleanup and the paid spend limit do **not** guarantee an invoice ceiling. The local Docker client's timeout may also leave an external daemon build running; no Modal compute is involved in that build, and its host must be checked before proceeding.

## 6. Separate proposed budgets — no authorization given

Current official displayed rates: H200 **$0.001386/s**; Sandbox CPU **$0.00003942/core/s**; Sandbox memory **$0.00000667/GiB/s**. Thus maximum-request resource arithmetic is **$11.704320/hour**, or **$8.778240/45min** for oneH200+4CPU+256GiB. Usage-based host billing may be lower; use this conservative full-request scenario. RegionNone adds no region-pin assumption. [Modal pricing](https://modal.com/pricing), [Sandbox resources](https://modal.com/docs/guide/sandbox-resources).

| Phase | Proposed gross ceiling | Basis, not measured runtime |
| --- | ---: | --- |
| A1: environment preparation | **$1.50** |4CPU/32GiB CPU-only equivalent60min = $1.336032; remainder reserve. Local Docker has no Modal compute charge. Cloud image-import/builder cost is UNVERIFIED and must fit a separately reviewed setup quote. |
| A2: model preparation/upload | **$0.50** |2CPU/4GiB equivalent45min = $0.284904, plus initial storage/transfer reserve. Actual command downloads locally; no cloud downloader is allocated. |
| **PhaseA total** | **$2.00 once** | Conditional allowance, not a guaranteed completed environment/download. If preparation exceeds the bound, stop before GPU and revise authorization. |
| **PhaseB: first generation** | **$10.00** |45min maximum compute $8.778240 + $0.10 initial storage/transfer scenario + $1.121760 reserve; includes cold start, loading/hash verification, conditioning, inference, mux and termination. |
| **Recurring generation after setup** | **$10.00/attempt initially** | Same45min bound; do not pay setup again. Startup/loading still occur and rejection/failure can consume the full attempt. |
| Optional measured short profile | **$4.50/attempt** |20min maximum compute $3.901440 + $0.10 + $0.498560 reserve. Requires an actual successful same-runtime receipt <=1000s plus fresh operator approval. Not currently eligible. |

**Setup plus the first attempt still proposes $12 total,40% of the reported credits.** The saving is avoiding repeated setup and reducing CPU8→4, not pretending an unmeasured generation is cheap. The CPU reduction saves at most about$0.426 per45min attempt at full CPU utilization. No model compression or sampling/resolution reduction is used.

The $0.10 PhaseB scenario covers, for example,64GiB retained6hours at$0.09/GiB-month using730hours/month (~$0.0473) plus1GiB charged egress ($0.04). The model payload alone is approximately **$5.29/month** before Modal's advertised1TiB free Volume allowance; actual remaining allowance, registry storage/image preparation, output retention, taxes, credit applicability and other workspace usage remain unverified. Do not assume$30 compute credits cover every category. Ongoing storage retention is separate from a one-time execution budget. [Storage/egress prices and plan allowances](https://modal.com/pricing), [budget limitations](https://modal.com/docs/guide/budgets).

At25MB/s the63.163GB model subset alone takes~42.1min; at100MB/s~10.5min; at10MB/s~105.3min and exceeds the download window. These are arithmetic throughput scenarios, not observations. FA2 build time, registry import time, H200 peak VRAM/RAM, cold/warm inference time and complete-video cost are **UNVERIFIED**. A failed load/OOM/timeout may consume the same permitted resources as success. No completion guarantee or automatic retry is offered. Account balance/payment settings were not re-read or modified in this step.

## 7. Actual local verification

Exact command, project root:

```powershell
& 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe' -B -m unittest discover -s preflight/step3c4/tests -v
```

**Actual final result:60 tests in10.241seconds; OK; exit0; no skips.** Python3.14 local CPU execution. The first restricted-filesystem run exposed denied NTFS hardlink operations and a test's wrong timeout-error expectation. The expectation was corrected; the final suite ran in the ordinary local filesystem and verified real hardlinks. No unsafe copy fallback or model-byte fixture was introduced. The two MDX provider branches use explicit stubs; they do not claim real ORT execution.

| Verification area | Evidence exercised |
| --- | --- |
| Configuration | Locked precision/steps/native geometry/resources; fingerprint stability across local paths and changes across effective inputs; modified bundle/manifest rejection; immutable/prepared image gate |
| Authorization/budget | Default unapproved templates; missing/wrong scope/attempt count/insufficient approval; invalid/nonfinite money; infeasible/excess ceilings; missing measured short-profile receipt |
| Inputs | Missing/modified/unapproved assets, exact12s WAV admission, explicit crop gate; PNG header admission explicitly distinguished from future full PIL decoding |
| Lifecycle | Successful cleanup before retrieval; exception/nonzero/create-response failure cleanup; independent timeout and external cancellation; unconfirmed shutdown blocks retrieval; duplicate prevents another create |
| Persistence/integrity | Real hardlink deduplication, restart reuse, missing/modified/oversized/corrupt data detection, disk/deadline gates, no network retry; interrupted JSON publication and partial/concurrent authorization claims |
| Modal adapter | Fake SDK verifies exact H200/CPU/RAM/timeouts/network/secrets kwargs, terminate wait, named recovery, output corruption rejection, aggregate billing remains unknown |
| Dependency/credential handling |91-package lock/inventory and six vendor hashes; no excluded closure; other-model/CPU-provider rejection via stubs; sentinel credentials never appear in receipts |
| CLI/source | Plan/seal produce unapproved templates; inspect/validate are nonexecuting; execution flag required; every new Python file compiles without importing inference libraries |

Additional command:

```powershell
& 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe' -B -m preflight.step3c4 audit
```

Result: **offline_audit PASS**,91 resolved packages,6 unchanged vendor files,40 model entries totaling63,163,395,226bytes; heavy import probe **NOT_RUN**, cloud execution **NOT_RUN**.

CPU tests establish local control/data behavior only. They do not validate actual image import, driver/kernel compatibility, Modal shutdown/billing, H200 memory fit, video quality, facial consistency, body consistency, motion realism, voice or lip synchronization.

## 8. Changed files and preservation

Only the following **35 new files** were added. No existing file was edited:

```text
docs/step3c4-longcat-runtime-implementation.md
preflight/step3c4/
  .dockerignore
  .gitignore
  __init__.py
  __main__.py
  README.md
  audit.py
  build.py
  controller.py
  core.py
  media.py
  modal_backend.py
  models.json
  models.py
  tests/test_runtime.py
  runtime/
    dependency-manifest.json
    Dockerfile
    execute.py
    ffprobe_duration.py
    mdx-vendor.json
    probe.py
    requirements.in
    requirements.lock
    source-manifest.json
    stage_source.py
    mdx_only/
      LICENSE
      audio_separator/
        __init__.py
        separator/
          __init__.py
          common_separator.py
          architectures/
            __init__.py
            mdx_separator.py
          uvr_lib_v5/
            __init__.py
            pyrb.py
            spec_utils.py
            stft.py
```

Preservation check: **all54 pre-existing non-Git files retain SHA-256, byte size and modification time; none removed.** The production database was inspected with SQLite `mode=ro&immutable=1`: **0 records**, unchanged SHA-256 `d02af1c627d20961d0453940aaac722a8b31c4c977215e088e4864daaedd1e1f`. No production media was imported. No Git commit was made.

Only public metadata, a checksum-verified temporary uv resolver wheel and small permitted source/configuration files were fetched during implementation. No model weights, GPU allocation, cloud/container build, deployment, generation or expenditure occurred. Credentials were neither inspected nor printed. New ignore rules exclude runtime caches/state/media/weights; they do not control OneDrive.

## 9. Precise next step and remaining gates

Safe now, without authorization to execute:

```powershell
$lcPython = 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe'
& $lcPython -B -m preflight.step3c4 inspect
& $lcPython -B -m preflight.step3c4 audit
& $lcPython -B -m preflight.step3c4 plan --phase prepare --output preflight/step3c4/state/prepare.local.json
```

**Recommended next authorization is PhaseA only**, after selecting a suitable local Docker host/registry and confirming its cost/retention scope. Review the generated$1.50 prepare plan and$0.50 download plan independently; template generation grants no permission. After actual operator approval, the implemented first setup command is:

```powershell
& $lcPython -B -m preflight.step3c4 build --execute --plan preflight/step3c4/state/prepare.local.json --authorization preflight/step3c4/state/prepare.authorization.local.json --output preflight/step3c4/build
```

**Do not run it under the present instruction.** Docker is missing and no execution authorization exists. Complete commands for separate model download, validation, sealing and future generation are in the [isolated operator README](../preflight/step3c4/README.md). Registry push/import commands cannot be finalized before a registry is selected; do not substitute credentials or guess an image ID.

Before PhaseB, still require:

1. Actual successful CPU container build/import probe, final registry digest, prepared Modal image ID, retained notices, verified staged model receipt and dedicated storage names.
2. Approved female fitness-character PNG with stable character/revision/asset IDs and hash; explicit face/body/framing approval. No approved character exists in the empty production library.
3. Approved original12.000s mono48kHz16/24-bit PCM speech WAV, exact transcript/dialogue, voice/usage permission and hash. No voice cloning or synthesized substitute is implemented.
4. Explicit expression/movement/camera prompt and acceptance of native-bucket preprocessing and702×1248 display crop. Nothing is invented or auto-approved.
5. Fresh one-attempt$10 PhaseB authorization against the final fingerprint; current credits/free allowances/storage/registry/builder assumptions checked without changing the$0 paid limit.
6. Actual single-H200 fit, runtime/export and settled billing evidence. Failures must stop without another GPU, quantization, lowered pixels/steps, or a retry. Human review remains required after any technical success.

| Decision | Status |
| --- | --- |
| Isolated local implementation/CPU tests | **PASS** —60 tests, offline audit and metadata resolution |
| MDX-only exclusion of noncommercial diffq | **PASS for source/locked dependency closure**; actual binary imports/numerical equivalence still unverified |
| Pinned build specification | **PASS for pinned inputs**; executable image and final digest **UNVERIFIED** |
| Live Modal lifecycle and billing | **UNVERIFIED** — mocks only; pending costs are never presented as zero |
| Phase budgets | **PROPOSED, NOT AUTHORIZED** —PhaseA$2; PhaseB$10; recurring$10 initially, conditional measured short profile$4.50 |
| Generation/execution readiness | **NO-GO** —missing host/image/setup evidence, approved assets and authorization; single-GPU execution unmeasured |
| Production approval | **NOT GRANTED** —no generated output or quality evidence |

Stopped at Step3C.4 before any billable cloud operation.
