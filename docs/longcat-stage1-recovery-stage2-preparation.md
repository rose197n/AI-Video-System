# Stage 1 recovery acceptance and Stage 2 H200 diagnostic preparation

**Local preparation: PASS. Recovery acceptance: NOT APPROVED. Stage 2 execution: BLOCKED.** No cloud calls, rebuilds, GPU allocation, model downloads or expenditure occurred in this step. Historical Stage 1 remains **FAIL** and its authorization remains consumed. The new proposal is isolated in [migration/longcat_stage2_diagnostic](../migration/longcat_stage2_diagnostic/README.md).

## Recovery finding

The requested [read-only addendum](../migration/longcat_stage1_revision/evidence/stage1-readonly-verification-20261215T1500Z/ADDENDUM.md) contains 22 successful read-only queries, captured at 15:21:33–15:21:50 UTC on 15 December 2026. This step read those files locally and did **not** rerun their network verification scripts or the completed CPU runtime probe.

The raw evidence supports a separately approved recovery acceptance **without rebuilding** image `im-w3a4hmYSGme9PCBYHDgFzK`:

- Image lookup and the seven-step build chain resolve the exact image. Six steps belong to Stage 1; the inherited cached step predates it and is not added to the Stage 1 attempt cost.
- All six Stage 1 build tasks and its probe task have terminal, successful provider records. The inherited cached build task is also terminal. Both relevant Apps are stopped with empty active-task lists; `main` has zero containers and GPUs. A missing Function is never used as proof of termination.
- App-scoped and workspace-wide reports for the **closed** 14:00–15:00 UTC hour agree on the single owned App row, gross **$0.00909327**, below its original $1 cap. CPU $0.00519422, memory $0.00339763, network $0.00050141. The $0.00000001 category-sum discrepancy is retained as provider rounding, not rewritten. Monthly summary fields are excluded from attempt attribution.
- **Invoice settlement remains UNVERIFIED.** A closed-hour usage report is not a settled invoice or a guarantee against later provider adjustments. Acceptance must explicitly retain that distinction.
- The existing remote CPU probe passed with matching runtime/wheel/adapter/claim fields. Image metadata reports matching versions for 104 of the 116 locked runtime packages, plus the FA wheel. Twelve packages supplied through Modal's runtime dependency path are absent from image metadata: aiohappyeyeballs, aiohttp, aiosignal, attrs, frozenlist, grpclib, h2, hpack, hyperframe, propcache, typing-extensions and yarl. Their versions are supported by the unchanged successful installer's effective-version check, **not by image metadata**. The future worker rechecks the 116 effective versions before numerical work; it does not reinstall or substitute them.

The new offline validator independently checks raw chain/task ownership, terminal results, App/task/environment state, closed-hour matching cost rows, version evidence, historical result, consumed-claim input hashes and preservation evidence. It does not merely trust an `established=true` assessment flag.

## Minimum recovery contract

[plans/recovery.json](../migration/longcat_stage2_diagnostic/plans/recovery.json) binds the exact image, original App, runtime, original FAIL, consumed old authorization, evidence byte hashes, $0.00909327 provider-attributed usage and **UNVERIFIED invoice settlement**. Its sole permitted use is a Stage 2 model-free H200 diagnostic. It grants no rebuild or production approval.

After a **fresh, explicit recovery approval only**, the local `accept-recovery` command can write a new `RECOVERY_ACCEPTED_FOR_STAGE2_ONLY` receipt and exclusive local claim. The receipt is a separate review event with its own UUID and actual operator evidence. It is **not** a retroactive `image-ready.json`, does not change the original controller result, and conveys no GPU spending authorization. No real recovery receipt, claim or approved authorization was created here.

## Stage 2 adapter and unchanged baseline

| Item | Exact proposal |
| --- | --- |
| Phase | Native FlashAttention/BF16 diagnostic only (`kernel_bf16`) |
| Image | Existing `im-w3a4hmYSGme9PCBYHDgFzK`; no build method |
| Runtime | Python 3.11.18; Modal 1.7.0; original 91 LongCat packages + 25 SDK packages; accepted 42 system-package closure |
| FA wheel | Official 2.7.4.post1; SHA-256 `58853b28a5a926cae14402bfd8d4d93a45ebf8f9e79533f37ab09d0d77a99c05` |
| GPU / CPU / RAM | One H200 / 2 physical cores / 8 GiB, equal CPU/RAM requests and limits |
| Server / startup / independent deadline | 180s / 120s / 330s, absolute expiry additionally enforced |
| Diagnostic child | At most 150s, shortened to remaining absolute expiry; TERM then KILL for its process group |
| Cleanup / status / billing bounds | 30s / 20s / 20s; each cleanup action attempted even after earlier errors |
| Concurrency | min 0, buffer 0, max 1, single-use, retries 0; no warm pool or persistent deployment |
| Control storage | Existing `longcat-stage1-cpu-replay-v1` only; no automatic recreation or Volume |
| Source delivery | Two hash-verified temporary source snapshots mounted at `/opt/stage2` with `copy=False` |
| Network | Function network blocking requested; HF offline flags; no Secrets/model/output Volumes |
| Budget | **Proposed $0.75 gross**, one separately approved attempt; NOT AUTHORIZED |

The SDK 1.7.0 `copy=False` implementation attaches files at container startup while retaining the existing image ID. The adapter checks the hydrated image ID against the pinned ID. It never calls a build, installer or model-download method. Module-based dispatch uses the pinned image's `/opt` Python path, avoiding cross-minor-version serialization of Windows Python bytecode. Only the new package initializer and diagnostic control module are uploaded, not the workspace or credentials.

The original `gpu_numerics.py` already in the image is used **unchanged**, after checking its checksum. It invokes native FA2 BF16 for lengths 93/256 and head dimensions 64/128/256, plus the existing variable-length case. The FP32 mathematical oracle is solely a numerical reference, never a generation attention fallback. Tolerances remain **atol 0.02 / rtol 0.02 / relative RMS <=0.01**, explicitly still an initial, uncalibrated H200 gate. Missing cases, nonfinite values, source/version/receipt mismatch, unexpected GPU type/count/capability, unsupported BF16, precision change or numerical failure stop the attempt. Actual timings, native module path and Torch peak allocated/reserved GPU memory are recorded. This does not measure full-model VRAM requirements or video quality.

The complete original model/weights/source revisions and BF16/FA2/eight-step/736×1248/25 FPS/four-segment recipe, sampling, seed and conditioning remain byte-preserved in historical inputs and unchanged in the new plan. No model files, character or speech inputs are needed for this model-free diagnostic; model loading and generation remain separate, unauthorized stages.

## Authorization, termination and billing safeguards

Local validation requires the new recovery acceptance **and** a separate Stage 2 approval before constructing the inert backend or making service calls. It rejects changed plans/source, old IDs, mismatched receipts, absent risk acknowledgements, insufficient expiry, wrong budget or missing current account/pricing evidence. It claims a new local ID exclusively before cloud access. A raw atomic remote dispatch claim occurs before GPU submission, followed by an independent atomic body claim before heavy imports. Both writes use `retry=None` and an explicit deadline; ambiguous outcomes are not retried. Existing Dict expiry is not a permanent ledger, so local claims and absolute expiry remain mandatory.

Cleanup attempts cancellation, App stop, context exit and temporary source cleanup independently. Confirmation uses stopped App lifecycle, an empty App task list, zero resources in `main`, and terminal records for all discovered owned task IDs. A terminal failed/OOM task can establish cleanup but cannot pass the diagnostic. Missing task records, unknown ownership/status or no discovered tasks remain UNCONFIRMED. The adapter no longer depends on a temporary image-builder Function's continued existence.

Immediate Stage 2 billing output is **PENDING_CLOSED_HOUR_RECONCILIATION**, not zero cost or settled billing. No automatic stage progression occurs even after numerical success and termination. Future closed-hour provider attribution must be reviewed before any later stage. No invoice settlement is fabricated.

Timeouts, request limits, atomic guards and retries=0 do not guarantee an absolute invoice ceiling or exclude all provider replacement/bootstrap allocations. Internal Modal control-plane connectivity under requested network blocking, runtime source mounting, native H200 execution and actual cloud cleanup remain **untested cloud behavior**. A failure does not authorize disabling network protection, changing precision, switching attention or retrying.

## Budget evidence and remaining financial gate

The retained [validation-stages.json](../migration/longcat_py311_candidate/validation-stages.json) proposed H200 **$0.001386/s**, CPU **$0.0000131/core/s**, RAM **$0.00000222/GiB/s**. These came from [Modal pricing](https://modal.com/pricing); **current prices were not fetched in this no-cloud-call step**. They are assumptions for the following calculated scenarios, not measurements or completion guarantees.

| Full-resource charged duration | Calculated GPU + 2 CPU + 8 GiB RAM |
| --- | ---: |
| 60 seconds | $0.08579760 |
| 180 seconds | $0.25739280 |
| 330 seconds | $0.47188680 |
| 390 seconds (startup + server + cleanup + 60s extra reserve) | **$0.55768440** |

The former $0.50 diagnostic ceiling left only $0.02811320 against its 330s scenario. **$0.75** is proposed to retain the same runtime/quality and give $0.19231560 beyond the larger 390s resource scenario for unmeasured startup, uploads/egress and platform overhead. This is neither measured H200 cost nor a quote. No model storage, download or build cost is part of this stage; the measured Stage 1 preparation is not repeated or added to this attempt authorization.

Before execution, the operator must provide fresh account/price evidence: available credits >=$0.75, paid spend limit $0.00, and current H200/CPU/RAM rates matching the sealed plan. The authorization validator blocks if these are missing or rates differ; changed prices require a reviewed new plan. The account was not queried here, and old $30/$0 statements are not substituted for fresh evidence. The paid limit is not an absolute no-billing guarantee.

## Targeted local verification

**56 new CPU tests passed**, no skips, **48.480s** test time / **50.047s** wrapper wall time, exit **0**, in retained Linux Python **3.11.18 / Modal 1.7.0**. The project was read-only, network namespace disabled, no GPU devices or credentials mounted. No dependencies were installed. The old 118/35-test suites and the completed native CPU runtime probe were not repeated.

Coverage: raw recovered-evidence corruption/missing/nonterminal/owner/image/package/cost/open-hour rejection; separate recovery and Stage 2 approvals; old-ID/replay/expiry/price/credit/budget gates; receipt integrity; immutable quality/resources; source snapshot checks; actual SDK declarations without hydration; dispatch claim before GPU definition; retry-free atomic claims; ambiguous/duplicate outcomes; deadline and late-result rejection; native-result binding and nonfinite rejection; partial-start/failure/success cleanup; actual small CPU child timeout/process-group cleanup; terminal-task recovery versus missing records; credential-safe result files; and no automatic progression.

During development, new tests identified and corrected an enum namespace error (`GenericResult.GENERIC_STATUS_*`) and overreliance on incomplete package metadata. Final tests pass with those corrections. No historical implementation or evidence was changed to make them pass.

Exact command (local only):

```powershell
wsl.exe -d Ubuntu -- /usr/bin/python3 -B /mnt/c/Users/ctrld/OneDrive/Documents/AI-Video-System/migration/longcat_stage2_diagnostic/tools/local_controls.py --revision /mnt/c/Users/ctrld/OneDrive/Documents/AI-Video-System/migration/longcat_stage2_diagnostic
```

[Test log](../migration/longcat_stage2_diagnostic/evidence/targeted-linux.log), [isolation/result receipt](../migration/longcat_stage2_diagnostic/evidence/targeted-linux.json). Offline CLI checks also show review/validate PASS, while unapproved recovery and Stage 2 commands BLOCK before any cloud adapter. GPU numerical correctness, actual allocation/cleanup and paid/credit cost are not locally verified.

## Fresh fingerprints

| Artifact | SHA-256 fingerprint |
| --- | --- |
| Runtime, unchanged | `acdd3d562bdec267a2041774b5ea5dc414607539b5689651341d29843ddef6bf` |
| Recovery contract | `4cb9093869c0f093ae1ee0a4c8bd72fb2159dab833b10b1a789d5d2f9f928647` |
| Stage 2 adapter | `46a2a130a9aeab8e131569242cff54809d453af3e54a7ce86d2fe751a9c2220e` |
| Stage 2 execution plan | `1a7e0d408271d2f1163fc0f107ae07815a7a12fc55b398e100fbb03339eaffca` |
| Input hash manifest bytes | `1008638db40d57fc17c188afeb79f5ed7458ce8f96400902397e5fdbbbef6031` |
| New review bundle (source, tests, tools, README, manifests and plans) | `e4b963ef8acd705f9648b13f0029aba5cc5a926ad77b25f2dc4d7f16eed5ec73` |

The plan/contract use relative logical paths and fixed semantic values; no creation timestamp or absolute workstation path is inserted into those records. Evidence artifacts are byte-hashed, deliberately binding their captured observations. The old Stage 1 runtime, bundle and plan fingerprints were not resealed.

## Files and stop point

New implementation: `stage2/core.py` (evidence/contracts/authorization), `backend.py` (existing-image H200 adapter), `remote.py` (guarded native diagnostic), `execution.py` (deadline/cleanup/results), `__main__.py` (CLI), `__init__.py`, plus `prepare.py`, targeted tests, local isolation runner, pinned input hashes, plans, unapproved templates and README. All live operations are confined to the future Stage 2 branch; preparation used offline commands only.

All **501 pre-existing workspace files remain unchanged**, including the historical FAIL, consumed authorization/claim, original plans, Step 2/2.1 code/database and recovered verification evidence. There is no real new approval, acceptance receipt or execution claim. The retained Linux environment was mounted read-only for tests; no permanent migration occurred. See the preservation and new-file inventories.

**Operator boundary:** first decide whether to accept recovery solely for this existing-image diagnostic despite unverified invoice settlement and unsigned-wheel provenance. That $0 local decision is independent of a separate **one-attempt $0.75 Stage 2 H200 authorization**, which also needs current account/pricing confirmations, exact plan/receipt fingerprints, actual written evidence, fresh UUIDs and a bounded UTC expiry. All templates remain false/unresolved. [Complete fields and exact future commands](../migration/longcat_stage2_diagnostic/README.md).

**Decisions:** recovery evidence eligibility **PASS for review**; isolated adapter/local tests **PASS**; historical Stage 1 **FAIL preserved**; invoice settlement **UNVERIFIED**; cloud/GPU execution readiness **BLOCKED pending explicit approvals and fresh confirmations**. Stop here. No approval has been supplied or inferred, and no GPU action or later stage has begun.
