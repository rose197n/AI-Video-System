# LongCat runtime migration — isolated candidate for review

**15 December 2026, Asia/Calcutta. Local candidate verification: PASS. Permanent promotion: NOT PERFORMED. Cloud execution: NOT AUTHORIZED.**

The review candidate is [migration/longcat_py311_candidate](../migration/longcat_py311_candidate/README.md).
Active production memory, `preflight/step3c4`, `preflight/longcat_cost`, existing
plans/authorizations and previous evidence remain unchanged. No cloud operation,
GPU allocation, model download, native source compilation or spending occurred.

The accepted complete local CPU runtime result remains the reference. This step
prepares a reproducible implementation candidate and regression evidence; it does
not claim a newly built container, a tested Modal image or a successful H200 run.

## 1. Exact implementation proposal

The candidate has its own explicit `preflight` namespace. Imports and tests select
that namespace in a read-only, network-isolated Linux environment; active modules
are not imported as its implementation.

| Candidate change | Behavior |
| --- | --- |
| [runtime/Dockerfile](../migration/longcat_py311_candidate/preflight/step3c4/runtime/Dockerfile) | Same digest-pinned CUDA 12.4.1/cuDNN Ubuntu 22.04 base; Python changes from 3.10.19 to **3.11.18** with archive SHA-256 `e038c7241118a5a659c95520bd342a455268e2b4e1c59c0e03ff2dca98177e45`. No local Docker/registry step was run. |
| [prepare_runtime.py](../migration/longcat_py311_candidate/preflight/step3c4/runtime/prepare_runtime.py) | CPU-only, deadline-bounded preparation: hash/size-verify all system artifacts, install exact `.deb`s, install the complete hash-locked Python closure with binary-only/no-dependency substitution flags, install the exact verified FA wheel with `--no-index --no-deps --only-binary=:all:`, stage pinned official code, verify versions, run pip check and the unchanged original CPU probe. No APT version resolution, model URLs, source compiler or fallback path. |
| Dependency/artifact manifests | Preserve the original **91-package lock byte-for-byte**; add the validated **25 SDK-only pins**, including Modal **1.7.0**, to a 116-package runtime lock. Include the exact **42-package Ubuntu closure** and its SHA-256/SHA-512/dependency records. |
| [image.py / install.py](../migration/longcat_py311_candidate/preflight/longcat_cost/image.py) | Direct future Modal CPU preparation, now **2 physical CPU cores / 8 GiB RAM**, installer Function timeout **1,650s**, nested preparation deadline **1,600s**. Source-only allowlist; no model files or credentials in build context. This allocation is a proposal, not a measured cloud peak. |
| [core.py / config.py](../migration/longcat_py311_candidate/preflight/longcat_cost/config.py) | Explicit relative-path ordering makes bundle hashing portable between Windows and Linux. New runtime fingerprint, migration plan schema, runtime-bound image receipt checks, distinct model/output/claim storage names and unapproved templates. |
| Candidate CLI guards | Both copied CLIs refuse build/download/generate/cloud-run execution even with `--execute`. The prepared H200 diagnostic CLI likewise refuses execution. Review templates cannot authorize anything by themselves. |
| [gpu_numerics.py](../migration/longcat_py311_candidate/preflight/step3c4/runtime/gpu_numerics.py) | Prepared H200-only native dense/variable-length BF16 diagnostic with an independent FP32 mathematical oracle. Imported/tested only at its CPU-safe boundary; no GPU code ran. Not connected to a cloud execution adapter. |

The unchanged controller code retains its durable one-attempt claim, independent
deadline, server/subprocess bounds, `try/finally` cleanup, no application retries,
single-use/max-one Function container and blocked generation network. Actual
provider cleanup/billing behavior remains unverified. No persistent deployment
or warm GPU pool is proposed.

Exactly **14 reference files differ, seven namespace/runtime files are added and
31 reference files remain identical**. Additional candidate-only tools, tests,
provenance and review manifests are separate from the active tree.
The [file-change manifest](../migration/longcat_py311_candidate/manifests/proposed-file-changes.json)
records old/new hashes; the [unified diff](../migration/longcat_py311_candidate/manifests/proposed-existing-file-changes.diff)
contains every proposed change to an existing reference file. These are copies,
not edits to the active originals.

## 2. Immutable quality baseline and manifests

No model selection, precision or recipe change is proposed:

- Avatar `acfc628244201fc53fb6fe8a8903c5bac9bdf68f`; shared components `03b55529b1d1d4045f5fbe14d65c8c6e8116b278`; official inference code `58eb336edc5c8c63389838727e40b8c18434e54e`.
- Original BF16 main-model loading, both original adapters, eight inference steps,
  mix steps 4/alpha 1, CFG 1/1, seed 42, four segments, FA2, no quantization,
  no DiT/VAE compilation and no new offloading policy.
- Native **736×1248**, 25 FPS, **333 workload frames**; **300-frame / 12-second**
  delivery using the existing explicitly approved **702×1248** display crop.
  No lower-resolution generation, frame interpolation or prompt rewriting.
- Original model manifest: **40 files / 63,163,395,226 bytes**, unchanged SHA-256
  `f3e4d9e402e82ab9dc88c3859d6af504b9aed433273de157da33a090d47aa072`.

Review the [runtime manifest](../migration/longcat_py311_candidate/preflight/step3c4/runtime/runtime-manifest.json),
[original 91-package lock](../migration/longcat_py311_candidate/preflight/step3c4/runtime/requirements.lock),
[116-package runtime lock](../migration/longcat_py311_candidate/preflight/step3c4/runtime/runtime-requirements.lock),
[SDK additions](../migration/longcat_py311_candidate/preflight/step3c4/runtime/sdk-dependencies.json)
and [42-package system manifest](../migration/longcat_py311_candidate/preflight/step3c4/runtime/system-packages.json).
The original license/MDX inventory is retained; final image notices/SBOM remain a
pre-production check, not a new blanket license certification.

The proposed image-builder version is **2026.10**. No workspace setting was read
or changed. Before any build, verify that setting and SDK 1.7.0 in the authorized
environment. The custom Ubuntu base is retained; no Debian-base migration is
implied by the builder version. [Official builder guidance](https://modal.com/docs/guide/migrate-image-builder).

## 3. Fingerprints and replay protection

| Item | Active | Candidate |
| --- | --- | --- |
| Runtime-only fingerprint | Not present in old schema | `acdd3d562bdec267a2041774b5ea5dc414607539b5689651341d29843ddef6bf` |
| Step 3C.4 source bundle | `047f23763a3e0496f5dd7c1e6cc10056bbc7ab86be72bab7e36bd59c32974610` | `299840f7fc0679b6e8abb0bfabbb91c4424ca79a35053a307a199a5c764d5f49` |
| Cost/controller bundle | `11cf7040fe1bcedd22b62e1d5bb857538103219fb7f6f015328efe23365359fb` | `9dcae8c4df6b64b696bc7321bdc14a336d341ae0cb37d12ba98a6ef1fccc21fc` |
| CPU image plan | `aec3acdf8aa7195565d98b770185c816571c89f9f182e8a14483be771342f330` | `c48e739cdd95df0ef71c2284c5cd1d018133f72397065fa72ac2de31549f985f` |

The [fingerprint-change manifest](../migration/longcat_py311_candidate/manifests/fingerprint-changes.json)
also records new model-cache/first-generation plans, diagnostic review-plan hashes
and the full review-bundle hash. The [review-bundle manifest](../migration/longcat_py311_candidate/manifests/review-bundle.json)
binds all candidate source/tool/specification bytes. Relative paths and canonical
JSON exclude machine-local asset paths; file modification times are not inputs.

All five templates have **approved=false**, unresolved IDs and null operator
evidence. No consumed authorization or claim was copied. Old plan schemas are
rejected; new receipts must match the runtime and both source bundles. New claim
and storage namespaces cannot silently reuse the active path.

The three controller plans are review drafts: image validates structurally;
models/first remain blocked by missing real image receipts and further inputs.
The two H200 diagnostic plans explicitly say **adapter NOT CONNECTED**. Removing
review guards or otherwise preparing an execution-capable revision changes its
bundle/plan hashes again: reseal and obtain fresh approval at that point.
[Review verification](../migration/longcat_py311_candidate/evidence/review-verification.json).

## 4. Reproducibility and provenance limits

The FlashAttention artifact is the official CPython 3.11 / Torch 2.6 / CUDA 12 /
ABI FALSE release wheel, exactly **187,831,595 bytes**:

```text
SHA-256: 58853b28a5a926cae14402bfd8d4d93a45ebf8f9e79533f37ab09d0d77a99c05
```

Its local hash pins the official GitHub download, but **no publisher-signed
digest or public build attestation was available**. GitHub's asset digest was
null, the public attestation query returned 404, and the release is mutable.
Internal RECORD/ZIP verification does not supply independent publisher
authentication. The candidate does not relabel that evidence as signed provenance.
[Recorded wheel provenance](../migration/longcat_py311_candidate/provenance/official-wheel-provenance.json),
[official release](https://github.com/Dao-AILab/flash-attention/releases/expanded_assets/v2.7.4.post1).

The 58 compared Python files matched the source archive. Publisher wheel code
targets SM80/SM90; its selector describes CUDA 12.3 wheel builds, while the old
source recipe used CUDA 12.4.1. CPU loading against the retained CUDA 12.4 runtime
passed, but native numerical/visual equivalence is not established. Exact
publisher compiler/container/flags and bitwise source-build reproduction remain
UNVERIFIED. Version `2.7.4.post1` alone does not encode the wheel variant; URL,
asset identity and SHA must travel together. [Modal's official wheel-install pattern](https://modal.com/docs/examples/install_flash_attn).

Ubuntu artifacts retain exact dependencies/versions/hashes and the accepted
signed-release evidence. [Repository provenance](../migration/longcat_py311_candidate/provenance/system-provenance.json).
Future installation does not resolve newer packages. Upstream archive availability
is not guaranteed; retained verified software caches can preserve availability.
Missing/modified artifacts must fail closed, never select replacements.

## 5. Actual local validation

| Check | Actual result |
| --- | --- |
| Candidate reference/controller regressions | **98 tests**, **66.663s**, OK |
| Migration-specific tests | **20 tests**, **4.726s**, OK |
| Existing cached system/FA artifacts and installed runtime versions | All **42** system hashes, exact wheel hash and **116** runtime/SDK versions verified; no installation/download |
| Candidate unchanged original CPU probe | Exit **0**, **20.738s**, imports/MDX/CPU-only checks pass; creative quality remains UNVERIFIED |
| Windows-created candidate image plan on Linux | PASS after final sealing; explicit portable path ordering verified |
| Offline audit | PASS; original 91 packages, MDX source and 40-model manifest contract preserved |
| Candidate source bundle / all five drafts | Hashes verified; all templates unapproved |
| Existing workspace / compilation files | **285** workspace files and **5,290** retained compilation files unchanged; no owned runtime processes remain |

Installer tests use synthetic bytes and mocked subprocesses to verify hash-before-
install ordering, no source/dependency fallback, corrupt-cache rejection,
interrupted-artifact cleanup and no ready receipt on artifact failure. The new
installer was **not** executed as a fresh image build. Native checks reuse the
accepted isolated environment. No GPU test or model loader was executed.

Initial test-launch mount-point errors and two outdated test assumptions were
corrected only inside the candidate; failed-run evidence is retained alongside
the final results. The passing 98 regressions were not rerun when two additional
installer tests were added; all 20 migration tests were then run successfully.

Exact reproducible commands, using the retained Linux Python 3.11.18/SDK 1.7.0:

```powershell
$candidateLinux = '/mnt/c/Users/ctrld/OneDrive/Documents/AI-Video-System/migration/longcat_py311_candidate'
wsl.exe -d Ubuntu -- /usr/bin/python3 -B "$candidateLinux/tools/local_validate.py" tests --candidate $candidateLinux
wsl.exe -d Ubuntu -- /usr/bin/python3 -B "$candidateLinux/tools/local_validate.py" native --candidate $candidateLinux
```

Both run with network/GPU devices unavailable and candidate sources read-only.
The original probe uses writable copies only for its FFmpeg links/shim mode.
[Verification summary](../migration/longcat_py311_candidate/evidence/verification-summary.json),
[98-test log](../migration/longcat_py311_candidate/evidence/reference-regressions.log),
[20-test log](../migration/longcat_py311_candidate/evidence/migration-regressions.log),
[CPU probe](../migration/longcat_py311_candidate/evidence/candidate-original-cpu-probe.log).

## 6. Staged validation and proposed gross ceilings

The following are **five separately reviewed, single-attempt proposals**, with
no automatic progression. The [stage specification](../migration/longcat_py311_candidate/validation-stages.json)
contains resource/timer arithmetic, unmeasured fields and stop conditions.

| Stage | Resource proposal / server bound | Full-resource scenario* | Proposed phase ceiling |
| --- | --- | ---: | ---: |
| CPU image preparation | 2 cores / 8 GiB; 1,800s outer bound | $0.080447 | **$1.00** |
| H200 native/BF16 diagnostic | H200:1, 2 cores / 8 GiB; 180s | $0.471887 | **$0.50** |
| CPU model cache preparation | 2 cores / 4 GiB; 2,700s | $0.099978 | **$0.25** |
| H200 load-only diagnostic | H200:1, 4 cores / 256 GiB; 900s | $2.107056 | **$2.25** |
| First 12-second generation | H200:1, 4 cores / 256 GiB; 2,700s | $5.719152 | **$6.00** |
| Phase ceilings combined | | | **$10.00** |
| Shared storage/network reserve | Separately controlled retention and export | | **$2.00** |
| **Entire proposed validation envelope** | **Not authorized; no completion guarantee** | | **$12.00** |

*Calculated at current public Function rates, full requested resources, adding
120s startup for non-image stages and 30s termination allowance. Image-builder
bootstrap behavior is not measured. Rates: H200 $0.001386/s; CPU $0.0000131/core/s;
RAM $0.00000222/GiB/s. Volumes list $0.09/GiB-month and egress $0.04/GiB, with
advertised free allowances; unused account allowances were not assumed.
[Official pricing](https://modal.com/pricing).

For storage planning, 58.8255 GiB retained for 72 hours plus up to four post-delete
chargeable days is approximately **$1.2353 gross**, excluding outputs/additional
software storage and assuming 30-day proration. The $2 reserve is a proposal,
not verified provider settlement. [Volume charging delay](https://modal.com/docs/guide/volumes).
The reported $30 credits and $0 paid limit were not refreshed through cloud calls.
Credits do not erase gross economics or guarantee zero billing. No recurring
cost target is established by this migration.

The next possible approval is **CPU image preparation only, at $1.00**, after
review/promotion into an execution-capable revision with fresh fingerprints and
authorization. A 30-minute bounded attempt need not finish all downloads/setup.
Timeouts, a reserve and no application retries are **not hard invoice protection**:
provider rescheduling, startup/cleanup delays, lost connectivity and persistent
storage can outlast a local deadline. Stop and reconcile actual provider costs
before another approval; never quietly increase any ceiling.

### H200 gates, before any production-readiness claim

1. **Prepare and verify the CPU image.** Record its actual immutable Modal image
   ID, Python/SDK versions, runtime/source fingerprints and original CPU-probe
   receipt. Confirm owned app termination, zero runners/inputs and provider cost.
   A cached local environment is not substituted for this future cloud receipt.
2. **Native execution and BF16 numerical correctness, without weights.** Verify
   one H200/SM90 and the expected prepared image/native extension. The prepared
   diagnostic runs six dense shapes (lengths 93/256; head dimensions 64/128/256)
   and one variable-length case (35/93), original BF16, deterministic seed 42,
   no dropout. Compare to FP32 mathematical reference with TF32 disabled.
   Proposed, **not H200-calibrated**, thresholds are `atol=0.02`, `rtol=0.02`,
   relative RMS error ≤0.01, finite outputs and retained BF16 dtype. This oracle
   is a diagnostic only, never a generation attention fallback. Record native
   hashes, CUDA/device/runtime, errors, CUDA-synchronized time and Torch peak
   allocated/reserved memory. Stop on failure; no silent tolerance relaxation.
3. **Prepare weights on CPU only.** A new approval would download exactly the
   unchanged 40 manifest files into dedicated storage, verify SHA/size, reuse
   verified cache files and reject corruption. Reserve at least the missing
   model bytes plus 5 GiB disk margin. Unknown throughput means the 45-minute
   bound is not a completion promise. No GPU downloads or image-embedded weights.
4. **Load models, generate nothing.** First prepare/review a load-only wrapper
   against the pinned official runner; one is **not implemented or GPU-validated
   here**. It must preserve tokenizer/UMT5/VAE, original BF16 DiT, scheduler,
   both original LoRAs/mix schedule, Whisper/audio frontend and strict MDX CUDA
   provider behavior. Do not arbitrarily recast audio components or add offload.
   Record hash-verification time, each component's load time, host/cgroup peak,
   NVML device usage and Torch allocated/reserved peaks. Record remaining VRAM;
   a proposed ≥10 GiB post-load margin is only an engineering screen, not proof
   that full native-resolution inference fits. Any OOM, provider fallback or
   dtype mismatch stops the attempt without a lower-quality retry.
5. **Generate one original-quality video.** Require a real approved character
   ID/revision, image ID/hash/rights, exact approved 12.000s mono 48kHz PCM speech
   and transcript/voice evidence, prompt/movement/expression/camera instructions
   and crop consent. These remain unresolved; no fixtures become production
   assets. Run the unchanged 333-workload-frame recipe and 300-frame delivery.
   Capture total cold start, hashing/loading, inference/segment and export time,
   GPU/host memory and output SHA/technical geometry/AV checks. Component timing
   requires a reviewed observation wrapper; the current retained wrapper reports
   combined hash/load/inference/export time and sampled memory, not that full
   breakdown. The output remains **UNREVIEWED** until the operator chooses the
   locked APPROVED_RECIPE / REPAIR_CANDIDATE / REJECTED_RECIPE process.

Every stage requires fresh approval, immutable predecessor receipts and explicit
resource/timeout/cost limits. The kernel adapter is **not connected**, and the
load-only/phase-timing wrappers require reviewed implementation before those
approvals. Neither planning nor CPU mocks establishes their GPU behavior.

Record app/function/call IDs, resource start/stop evidence, output checksums and
actual GPU/CPU/RAM/storage/network charges. Existing workspace billing snapshots
are not settled per-attempt cost: reconcile resource-level provider charges,
credits applied and gross/net totals before advancing. Unconfirmed cleanup,
missing receipts, stale fingerprints, failed hashes, numerical errors, OOM,
timeouts or unreconciled cost block the next stage. No automatic retries, GPU
fallback, recipe reduction, warm deployment or production approval.

## 7. Preservation and decision

All **285 pre-existing workspace files**, including old plans/authorizations,
retain content hashes, sizes and modification times. The database remains at
**0 records**, unchanged SHA-256
`d02af1c627d20961d0453940aaac722a8b31c4c977215e088e4864daaedd1e1f`.
No credentials were read/copied, no global packages or WSL settings changed,
and the consumed authorization was never reused.
[Preservation evidence](../migration/longcat_py311_candidate/evidence/preservation.json),
[compilation/resource boundary evidence](../migration/longcat_py311_candidate/evidence/local-stop-and-boundaries.json).

**PASS — isolated migration candidate prepared and locally validated for review.**
**NO-GO — permanent promotion, fresh container/cloud readiness, GPU execution
and production readiness remain unapproved/unverified.** Stop here. The candidate
and proposed $12 envelope confer no authority to execute any future phase.
