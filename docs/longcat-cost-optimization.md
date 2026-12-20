# LongCat commercial cost preflight

**14 December 2026, Asia/Calcutta.** Read the locked [Step3C.4 report](step3c4-longcat-runtime-implementation.md) and [README](../preflight/step3c4/README.md). LongCat Avatar1.6 stays selected. No previous implementation, production record or model setting was modified.

**Recommendation:** prepare the environment directly on Modal CPU, cache the exact models in a dedicated Volume, then measure one **ephemeral H200 Function** using the unchanged BF16 quality baseline. Proposed ceilings: **$2 image setup + $0.25 CPU model preparation + $6 first generation = $8.25**, separately authorized phases. This replaces the previous local-Docker/private-registry requirement and lowers the calculated host-resource cost. It does not establish an acceptable recurring video price.

**Commercial decision: $0.05, $0.50 and $1 per approved12s video are all UNPROVEN.** No matching GPU/runtime/approval-rate measurements exist. The$6 first-test ceiling is a diagnostic authorization proposal, **not** an acceptable recurring-price claim. No current execution is authorized.

## 1. Implemented changes, with locked quality reference

New isolated package: [preflight/longcat_cost](../preflight/longcat_cost/README.md). It imports unchanged Step3C.4 utilities/entry point and has its own fingerprinted execution plans; it does not bypass the locked controller's fixed Sandbox resource validation or pretend a Function has Sandbox settings.

| Item | New behavior |
| --- | --- |
| Direct CPU image preparation | Source-only allowlist of34 unchanged files; same pinned CUDA base and SHA-verified CPython3.10.19. Modal-native image building, then bounded4CPU/32GiB installation/FA2 compilation/import probe. No local Docker or private registry. |
| CPU model preparation | Separate2CPU/4GiB Function;40 pinned files/63,163,395,226bytes; streaming SHA/size checks, interrupted-file cleanup, verified-file reuse and committed ready receipt. No GPU. |
| First GPU test | One ephemeral Function, H200:1,4CPU,256GiB; no warm pool, single-use container, one submitted input, application retries0; no deployed service. |
| Restart protection | Durable local approval claim plus remote atomic claim before expensive model imports/subprocess invocation; fixed absolute attempt expiry. |
| Cleanup/evidence | Independent timer, server Function timeout and subprocess timeout; cancel owned call, stop owned app, require latest STOPPED state and zero Function runners/inputs; retrieve checksummed output after confirmed stop. |
| Measurement | Sample device GPU memory, record cgroup host-memory peak and total hash/load/inference/export elapsed time where available. Missing metrics stay UNKNOWN; sampled GPU memory is not an exact Torch allocation peak. |

The baseline is **unchanged**: original checkpoints at the Step3C.4 revisions, original BF16 loading, both original adapters, eight steps, mix4/alpha1, FA2, CFG1/1, four segments, native736×1248/25FPS. Work remains333 generated frames; delivery remains300 frames/12s and the explicitly approved702×1248 display crop. No FP8/INT8, fewer steps, lower pixels, frame interpolation, alternate LoRA mix, prompt rewriting or automatic quality approval.

Exact checkpoint/source/dependency pins remain in the locked implementation; duplicating them into another mutable configuration is unnecessary. New plans bind both source bundles and the original model manifest. Outputs still run through the original technical validation and remain UNREVIEWED. Hardware/provider changes are not evidence of identical creative quality; human review remains necessary.

## 2. Functions versus Sandboxes

**Calculated full-request rates:** old H200 Sandbox4CPU/256GiB **$11.704320/hour**; same resources as a Function **$7.224192/hour**, a38.3% reduction.45min is respectively **$8.778240** and **$5.418144**. Rates use GPU$0.001386/s, Function CPU$0.0000131/core/s and RAM$0.00000222/GiB/s; the prior Sandbox host rates are higher. These are resource-time calculations, not generation benchmarks. [Official pricing](https://modal.com/pricing), [resource billing](https://modal.com/docs/guide/resources).

Functions have a material limitation: **`retries=0` does not disable provider crash rescheduling or preemption restarts. GPU Functions do not support `nonpreemptible=True`.** The new remote claim stops a restarted invocation from loading/generating again; an expired request also fails before generation. It cannot prevent the provider from allocating a replacement container before that guard executes. The controller stops the entire owned ephemeral app, not only one call. Explicit acknowledgment is required in the generation plan. [Crashes](https://modal.com/docs/guide/retries), [preemption and GPU restriction](https://modal.com/docs/guide/preemption).

The remote Dict's atomic `put(...,skip_if_exists=True)` behavior was checked against installed SDK1.7.0 and tested through stubs. Dict entries expire after7days without access, so the Dict is not treated as a permanent ledger: retain the durable local claim, unique approvals and fixed short absolute expiry. No concurrent OneDrive replicas or deleted claims. [Dict persistence/expiry](https://modal.com/docs/guide/dicts).

The live ability to stop/verify a Function app, checkpoint loader compatibility and actual billing remain **UNVERIFIED**. Timeouts and stop requests are not absolute invoice protection, especially if the local process/network fails or the platform restarts a container. A Function timeout is per invocation, not an app-wide lifetime cap. If the operator requires literally no possible replacement allocation, this Functions route does not meet that condition; do not silently fall back to another execution route or cost.

## 3. Lower-cost GPUs and host allocations

| Candidate | Practical assessment for this exact baseline |
| --- | --- |
| **H200** | Initial measurement choice: retains the reviewed Hopper/SM90 runtime and larger VRAM margin. Single-GPU fit/runtime are still unmeasured. It is not claimed to be the cheapest GPU per finished clip. |
| **H10080GB** | First lower-cost follow-up if measured peak memory leaves safe margin. Same Hopper kernel target; native portrait activations/continuations must fit. A lower hourly rate is insufficient if it runs too slowly. |
| **A10080GB** | Potentially stronger price reduction, but requires FA2 built for SM80 as well as a fit/performance test. The current SM90-only build must not be reused as if compatible. |
| **L40S48GB / A10040GB /24GB GPUs** | No verified unchanged full-BF16 fit. The selected runner places the full pipeline on GPU, and the weight groups plus activation/workspace demand make these unsuitable first-test assumptions. No automatic offloading/quantization adapter is available in the locked path. |
| **RTX PRO6000 / Blackwell** | An attractive hourly-price candidate does not validate the locked CUDA12.4/SM90 runtime. Requires a separate compatible compiler/kernel/runtime specification and validation before selection. No GPU-type substitution is implemented. |

Sources: [Modal supported GPU identifiers](https://modal.com/docs/guide/gpu), [pinned loader and `pipe.to`](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/run_demo_avatar_single_audio_to_video.py), [pipeline placement](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/longcat_video/pipeline_longcat_video_avatar.py). Weight download size is not an exact VRAM measurement. No new GPU benchmark or marketing speedup is substituted.

**RAM:**256GiB remains the first-test request/limit. A128GiB request is a sensible measurement-driven follow-up, not an established requirement. Loading/shard conversion/LoRA construction can temporarily retain multiple copies; total file size alone does not prove a safe host-memory limit. Request128/limit256 is not the same as a guaranteed128GiB bill or guaranteed256GiB reservation. Modal bills the greater of request and actual usage. Keep startup headroom and measure before changing it. [Memory guarantees/limits](https://modal.com/docs/guide/resources).

**CPU:** retain4cores for the diagnostic; changing to2 saves only$0.09432/hour at Function rates and might slow loading/conditioning/export. There is no measured bottleneck evidence justifying that trade yet. Subsequent CPU/RAM reductions must preserve output and improve **total cost**, not just the displayed hourly rate.

## 4. What the recurring targets require

The local `economics` command reproduces these **compute-only ceilings**, assuming all requested resources are billed throughout. The128GiB rows are hypothetical, not executable or proven-fit profiles.

| Function configuration | $/hour | Max elapsed for$0.05 | For$0.50 | For$1 |
| --- | ---: | ---: | ---: | ---: |
| H200,4CPU,256GiB — first profile |7.2242 |24.9s |249.2s |498.3s |
| H200,2CPU,128GiB — unverified |6.1069 |29.5s |294.7s |589.5s |
| H100,2CPU,128GiB — unverified |5.4085 |33.3s |332.8s |665.6s |
| A10080GB,2CPU,128GiB — unverified |3.8065 |47.3s |472.9s |945.8s |

These thresholds exclude storage, setup amortization, startup outside the measured interval, rejected outputs, failures, export/egress not already included, taxes and human labor. Timed intervals must include cold loading/hash checks, conditioning, all four segments and export rather than denoising alone. Cheaper H100/A100 rows are not performance forecasts. With equal2CPU/128GiB settings, H100 must take less than about1.13× H200 time to be cheaper; A100 less than about1.60×. No such timing ratio has been measured.

For sustainable output, use:

`cost per approved video ≈ total attempt cost / approval probability + shared recurring costs / approved count`.

Approval probability is **UNKNOWN**, and this formula never replaces human review. As an explicitly illustrative80% acceptance scenario, the proposed first Function resources at5min/attempt yield **$0.7525 compute per approved video**;10min yields **$1.5050**. Neither runtime nor80% is observed. At80%, a$1 compute allowance demands roughly399s/attempt; a$0.50 allowance roughly199s; a$0.05 allowance roughly19.9s, before other costs.

Retaining58.8255GiB of model files would be approximately$5.29/month before the advertised free Volume allowance, or$0.176–$0.265 per approved clip at30–20/month. Verify remaining allowance and applicable credit categories; do not presume storage is always free or credits make the business cost zero. Fully charged retained storage alone would exceed the$0.05 target at that volume. Setup is a separate one-time/amortized cost. [Storage/free allowances](https://modal.com/pricing).

**Result:** there is no reproducible evidence yet supporting any target price with acceptable quality. The$0.05 ideal has no established path under this baseline. The$0.50/$1 targets are conditional runtime/yield goals; they become credible only after measured full-cycle cost and explicit human acceptance. At the illustrative5min/80% scenario,20–30 approved clips imply about$15.05–$22.58 compute/month; at10min, about$30.10–$45.15, before shared costs. Credits must be reported separately from gross cost.

## 5. Caching, warm reuse and official accelerations

**Implemented now:** persist the40 original files in one model Volume; rehash and reuse them instead of downloading on GPU; use cached image layers and a prepared Modal image ID so first-generation startup never rebuilds the environment. The installer is a separate stable layer before the generation-controller source, so edits to that source need not invalidate dependency/FA2 compilation layers. The manifest has40 unique hashes, allowing one binary per destination without persistent object/layout duplication or unverified Volume hardlinks. CPU model preparation and GPU generation have separate authorizations. No model file is baked into the runtime image.

**Not implemented or priced as achieved:** warm in-memory pipeline reuse. The stock entry point launches a fresh `torchrun` process and loads models again for every attempt. A warm Volume/image cache does not remove that loading time. Genuine reuse requires an isolated persistent worker initialized once, per-shot RNG/state reset, unchanged conditioning/adapter schedule, sequential batching and output-equivalence/human tests. That is a future measured optimization, not a hidden modification to the locked runner.

For20–30 monthly outputs, keep `min_containers=0` and `buffer_containers=0`; batch only already-authorized jobs into short sessions if a validated worker is later built. Keeping one full-request H200 Function warm all730hours would calculate to about **$5,274/month**. Even2minutes of idle full-request time costs about$0.24. Never leave a GPU warm between daily/weekly jobs just to avoid loading. [Scale-to-zero and warm-pool costs](https://modal.com/docs/guide/scale), [warm container behavior](https://modal.com/docs/guide/cold-start).

The official eight-step distilled/mixed recipe is **already** the reference; its advertised speedup cannot be counted again. Official DiT/VAE compile flags are present, but compilation costs, cached-kernel behavior and numerical/visual equivalence are untested. The VAE flag also enables fused-padding/cache-view/autotune paths. Keep both disabled for the first reference. Test one acceleration at a time later with the same approved inputs and human review. INT8/FP8, altered mix/KV-cache behavior, lower resolution or fewer segments are not accepted as quality-neutral cost savings. [Pinned official flags](https://github.com/meituan-longcat/LongCat-Video/blob/58eb336edc5c8c63389838727e40b8c18434e54e/run_demo_avatar_single_audio_to_video.py).

Memory snapshots are not assumed to provide free GPU restoration: Modal documents deployment requirements and GPU snapshot maturity/constraints. They are not part of this ephemeral first test or a claimed saving. [Snapshot documentation](https://modal.com/docs/guide/memory-snapshots).

## 6. Most economical defensible first measurement

The recommended route lowers known infrastructure overhead without betting the first diagnostic on unverified80GB fit or altered precision. **Cheapest completed-generation configuration is UNKNOWN.** An H200 Function is the defensible initial measurement, not a proven economic winner.

| Separately authorized phase | Proposed ceiling | Calculated resource scenario / scope |
| --- | ---: | --- |
| CPU image preparation/probe | **$2.00** |4CPU/32GiB Function-equivalent2h = $0.889344, with$1.110656 reserve for bootstrap/probe/builder uncertainty. No weights/GPU. |
| CPU model preparation | **$0.25** |2CPU/4GiB45min = $0.094968, with$0.155032 initial storage/network reserve. No GPU. |
| First12s generation | **$6.00** |H200+4CPU+256GiB45min = $5.418144, plus$0.10 storage/export scenario and$0.481856 reserve. Loading, inference and failure all consume the same allowance. |
| **Setup + first measurement** | **$8.25** |27.5% of reported$30 credits; proposed, not authorized or spent. No fixed recurring-price conclusion. |

Image bootstrap/build pricing, compile duration, download throughput, workspace free allowances and account-specific GPU access remain **UNVERIFIED**. The$2 ceiling is a proposed controlled attempt, not a quote guaranteeing a completed environment. The45min download window also cannot guarantee63.16GB transfer. If a phase fails, stop, reconcile costs and obtain a new decision; no automatic retries or further phase launch. Ongoing cache retention is not silently covered forever by these one-time budgets. The paid spend limit remains$0, which is not treated as an absolute zero-billing guarantee.

Direct Modal preparation is documented: `.from_dockerfile()` uses Modal's builder without local Docker; a separate `.run_function(...gpu=None,cpu=4,memory=32768,timeout=6900)` installs the locked environment. Unsupported/unverified `ADD --checksum` parsing is avoided by an explicit SHA256 check immediately after URL fetch. No private registry push is needed. Actual immutable Modal image ID and source fingerprints replace the old external registry handoff for this new path. [Existing Dockerfile support](https://modal.com/docs/guide/existing-images), [CPU build functions and caching](https://modal.com/docs/guide/images).

## 7. Commands and current gates

The next executable cloud step would be **CPU image preparation only**, after separate explicit$2 authorization of the supplied unapproved plan:

```powershell
$lcPython = 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe'
& $lcPython -B -m preflight.longcat_cost run --execute --plan preflight/longcat_cost/state/image.json --authorization preflight/longcat_cost/state/image.authorization.local.json
```

**Not run; do not execute under the current instruction.** The supplied authorization has `approved:false`. The image plan is locally reviewable. It does not authorize models or generation. See the [new operator README](../preflight/longcat_cost/README.md) for receipt-bound model preparation, sealing and approval commands.

After successful setup, actual approved image/audio/dialogue/framing inputs, and a separately approved first-generation plan, its exact command is:

```powershell
& $lcPython -B -m preflight.longcat_cost run --execute --plan preflight/longcat_cost/state/first.json --authorization preflight/longcat_cost/state/first.authorization.local.json
```

The$6 plan retains12.000s mono48kHz16/24-bit PCM speech, an approved9:16 PNG, stable asset/character/revision IDs, hashes, exact dialogue/prompt, explicit crop approval and explicit Function-rescheduling acknowledgment. No production assets or approvals exist to fill these fields. Missing inputs/receipts block locally before any SDK start.

Before calling generation commercially sustainable, record actual startup and full-cycle time, observed memory headroom, terminal resource state, reconciled gross cost, storage/retention allocation and human review result. Then compute cost per **approved** output including rejected/failed attempts. The proposed first test gives one quality reference and timing observation; it does not establish long-term yield/repeatability.

## 8. Verification and changed files

Actual CPU command:

```powershell
& 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe' -B -m unittest preflight.longcat_cost.test_cost -v
```

**38 tests,3.280seconds,OK,exit0.** They cover exact economics, fixed quality/resources, budget/receipt/assets gates, local/remote duplicate claims, deadline expiry, timeout/failure/stop ordering, corruption/interrupted download cleanup, cache reuse, narrow source staging, credential-error redaction and fake-SDK Function settings/status. Installed SDK1.7.0 also accepted image/Function definitions **with client creation blocked and no app run/build/hydration**. Its local Python3.14 event-loop deprecation warnings did not fail tests. These are not cloud/runtime/visual-quality tests.

The locked Step3C.4 offline dependency/vendor audit still passes. Its60 tests were not needlessly rerun or changed; the new38 test the additive route. All89 pre-existing non-Git files are protected by a start/end SHA-256/size/mtime comparison; the production database remains empty and unchanged.

New files only:

```text
docs/longcat-cost-optimization.md
preflight/longcat_cost/
  .gitignore
  __init__.py
  __main__.py
  README.md
  backend.py
  config.py
  execution.py
  image.py
  install.py
  locked-payload.json
  remote.py
  test_cost.py
  state/image.json                         # unapproved, Git-ignored
  state/image.authorization.local.json     # approved:false, Git-ignored
```

**Local preparation PASS; live execution readiness NO-GO until authorization/setup/assets; commercial recurring economics NOT ESTABLISHED.** No GPU allocation, model-weight download, cloud build/deployment, paid API call, credential exposure, expenditure or production approval occurred. No broad model comparison was repeated.
