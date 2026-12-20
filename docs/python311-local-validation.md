# Isolated Python 3.11 / Modal SDK 1.7.0 validation

**15 December 2026, Asia/Calcutta. Overall decision: FAIL for complete LongCat runtime signoff.**

**Python 3.11 / Modal SDK 1.7.0 compatibility: PASS within the tested local scope.**
The requested upgrade path is supported, and its local SDK/controller checks work.
Do not permanently promote the complete runtime yet: a declared native dependency
fails to import, and the required FlashAttention build/import remains unverified.
No production file, locked dependency version, runtime plan or authorization was changed.

## Actual environment

The project path and Git root were verified before validation. Tests used the
existing local WSL Ubuntu installation, with portable **CPython 3.11.18**, an
isolated virtual environment and **Modal 1.7.0**. No global Python or SDK was changed.

The original **91-package LongCat lock** was combined with SDK 1.7.0 into a temporary
116-package hashed installation lock. All original LongCat versions and allowed
hash blocks were retained. Installed-package metadata confirms **zero changed
LongCat versions**. Pip itself is an additional bootstrap tool, outside that lock.
FlashAttention remains separately pinned to **2.7.4.post1**, source SHA-256
`f03485c9a49a4d68d0733acdcad80ab0e72afa025a777fdc2966ceccf9d51765`.

Native checks used a locally extracted, digest-verified copy of the original base:

```text
nvidia/cuda@sha256:0a1cb6e7bd047a1067efe14efdf0276352d5ca643dfd77963dab1a4f05a003a4
Ubuntu 22.04; nvcc 12.4.131; g++ 11.4.0
Torch 2.6.0+cu124; torchvision 0.21.0+cu124; torchaudio 2.6.0+cu124
```

This was local OCI extraction, not a Docker/Modal image build. Public software
packages, compiler libraries and checksum-pinned official Python source were
downloaded locally. **No model weights, assets or generated media were downloaded.**

Controller tests ran with OS-level networking disabled, the project mounted
read-only and no GPU device nodes. Native diagnostics/builds likewise had no
network or GPU access. Only source staging and public software downloads used
network access. The environment used an empty Modal config and offline model-hub
settings, without loading operator credentials.

## Results

| Check | Actual evidence | Decision |
| --- | --- | --- |
| Python / SDK | CPython 3.11.18; installed/imported Modal 1.7.0 | PASS |
| Combined dependency resolution | 116 packages; exit 0; 12.974 seconds | PASS |
| Original-hash installation dry run | Exit 0; 4.939 seconds | PASS |
| Actual package installation | Exit 0; 1,017.330 seconds; hashes required | PASS |
| All 91 installed LongCat versions | Zero differences against original lock | PASS |
| Complete installed dependency metadata | `pip check`: “No broken requirements found.”; exit 0; 2.436 seconds | PASS |
| Existing Step 3C.4 CPU tests | **60 tests**, 56.014 seconds, OK | PASS |
| Existing cost-controller CPU tests | **38 tests**, 38.138 seconds, OK | PASS |
| Native module diagnostics | Torch, torchvision, torchaudio, Transformers, Diffusers, SoundFile, ONNX Runtime, MDX separator and official runner imported | PASS for these nine imports |
| OpenCV 4.9.0.80 | `ImportError: libGL.so.1: cannot open shared object file` | FAIL |
| FlashAttention source build | Started without GPU/network; deliberately stopped after 513.180 seconds; exit 137 | INCOMPLETE / UNVERIFIED |
| Unmodified original CPU runtime probe | Exit 1; `ModuleNotFoundError: No module named 'flash_attn'` | FAIL |
| GPU visibility in native inventory | `cuda_available=false`; `cuda_device_count=0` | PASS for local CPU-only boundary |
| Historical/production preservation | All **115** pre-existing files retain bytes, sizes and modification times; database has 0 records | PASS |

The 98 controller tests exercise local definitions and mocked execution paths.
They do not exercise Modal's server admission rules. The native imports are real
imports in the pinned Linux base, without inference or model loading.

OpenCV's missing library is a system-package closure problem observed in this
base; it is **not evidence of a Python 3.11 regression**. The selected runner
imported without it in the diagnostic run. Whether a later selected execution
path needs OpenCV remains unverified; its declared package cannot currently be
treated as import-tested.

FlashAttention compilation used the original verified source and temporary local
`MAX_JOBS=1`, `NVCC_THREADS=1` settings. The local WSL host has approximately
6.6 GiB RAM plus 2 GiB swap. After the independent OpenCV failure, the build was
stopped rather than extending a lengthy local validation. Its generated build
graph contains 84 CUDA object targets. **There is no demonstrated FlashAttention
compiler incompatibility, OOM, or source-build timeout:** completion was not
established. Exit 137 records deliberate termination, not an inferred OOM.
No guessed wheel, version substitution or attention fallback was installed.

Earlier public-download timeouts, an initial invalid installer-flag combination
and missing synthetic cache identity in the disposable harness are retained in
the attempt logs. Corrected local runs are explicitly recorded separately.
These were local validation-tool issues; locked implementation was not patched.

## Integrity and resource boundary

The production database was opened read-only and immutable. Its unchanged SHA-256 is:

```text
d02af1c627d20961d0453940aaac722a8b31c4c977215e088e4864daaedd1e1f
```

The local compiler PID namespace was terminated; its init process disappeared,
and the follow-up local cleanup found no owned runtime/compiler processes.
Redundant local OCI archives/cache were removed. The temporary interpreter,
installed packages, extracted base and partial build files remain outside OneDrive
in `/var/tmp/longcat-python311-vpqcyhgf` for inspection (**approximately 15.6 GiB**);
the exact retained disk usage is recorded in [local-cleanup.json](../validation/python311/evidence/local-cleanup.json).
WSL itself was not stopped or reconfigured.

**Zero Modal service calls, cloud allocations, cloud builds, deployments or new
cloud spending operations were performed in this validation.** No account balance
or billing query was made; this is not a refreshed billing statement for the
previous failed cloud attempt. No model precision, native resolution, sampling
recipe or production-approval state was changed.

## Supported path and remaining gates

Modal documents Python 3.11+ for SDK 1.7.0 and excludes Python 3.10 Function
images. Its 2026.10 image builder supports Python 3.11–3.15. Thus Python 3.11
addresses the documented version rejection, while local checks cannot confirm
future server admission or image construction. [SDK release notes](https://modal.com/docs/sdk/py/releases),
[image-builder migration guide](https://modal.com/docs/guide/migrate-image-builder).

Before permanent implementation, resolve and verify the Linux system-library
closure without changing locked Python package versions; complete the original
FlashAttention source build on an adequately provisioned **CPU-only** host; then
rerun the original runtime probe and review the resulting complete image spec.
Additional native-library errors may appear after the first missing library is
resolved. No runtime/system-package fix was applied here.

A later approved migration must explicitly update the interpreter archive pin,
derived manifests, bundle/plan fingerprints and corresponding authorization.
The old Python 3.10 image plan and its consumed authorization remain unchanged
and must not be reused as a Python 3.11 cloud retry. No future cloud attempt is
authorized by these results.

GPU kernels, provider initialization, GPU memory fit, generated quality, timing,
cost and Modal-injected runtime dependency interactions remain **UNVERIFIED**.
This report does not establish production readiness.

## Reproduction and evidence

Exact local commands and isolation details are in the new
[validation README](../validation/python311/README.md). The principal test commands
run by the isolated Python 3.11 interpreter were:

```text
python -B -m unittest discover -s preflight/step3c4/tests -v
python -B -m unittest preflight.longcat_cost.test_cost -v
python -B -m pip check
python -B /opt/step3c4/runtime/probe.py
```

Evidence:

- [Machine-readable summary](../validation/python311/evidence/final-summary.json).
- [Installed native inventory](../validation/python311/evidence/native-inventory.log).
- [Version/hash comparison](../validation/python311/evidence/version-comparison.json).
- [Step 3C.4 test output](../validation/python311/evidence/step3c4-tests.log) and [cost-controller test output](../validation/python311/evidence/cost-controller-tests.log).
- [Independent native imports](../validation/python311/evidence/module-diagnostics.log) and [original probe failure](../validation/python311/evidence/original-runtime-import-probe.log).
- [Build receipt](../validation/python311/evidence/flash-source-build.json), [deliberate stop](../validation/python311/evidence/local-build-stop.json) and [saved compiler log](../validation/python311/evidence/native-build-ninja.log).
- [Preservation check](../validation/python311/evidence/preservation.json).

Only this new report and the isolated `validation/python311/` tooling/evidence
were added. Existing reports, README, controllers, runtime/dependency locks,
plans, authorizations and production records remain unchanged.
