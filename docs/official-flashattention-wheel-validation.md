# Official FlashAttention binary — complete local CPU runtime validation

**15 December 2026, Asia/Calcutta. Decision: PASS for the complete local CPU runtime gate.**

The exact official wheel installs and loads in the retained isolated Python
3.11.18 / Modal 1.7.0 environment. The **original, unmodified complete CPU runtime
probe passed**, exit 0, in **28.443 seconds**. Source compilation is unnecessary
for this local gate. **GPU execution, generation quality and production readiness
remain UNVERIFIED.** No permanent runtime migration was performed.

## Artifact and integrity

```text
flash_attn-2.7.4.post1+cu12torch2.6cxx11abiFALSE-cp311-cp311-linux_x86_64.whl
Size: 187,831,595 bytes
SHA-256 (calculated locally):
58853b28a5a926cae14402bfd8d4d93a45ebf8f9e79533f37ab09d0d77a99c05
```

The name and download URL were confirmed against Dao-AILab's official release
API: release **197461413**, asset **224783928**, uploaded 30 January 2025. HTTPS
download followed GitHub's redirect to `release-assets.githubusercontent.com`.
The exact candidate appears in the [official release assets](https://github.com/Dao-AILab/flash-attention/releases/expanded_assets/v2.7.4.post1).
[Provenance receipt](../validation/official_flash_wheel/evidence/artifact-provenance.json).

**Publisher-verified digest/signature: unavailable in the checked public metadata.**
This asset's GitHub API `digest` is null; no checksum/signature asset was listed;
the public attestation query for its SHA-256 returned HTTP 404. This does not
prove that no private attestation exists. GitHub reports this release as mutable.
The SHA-256 above is a **locally calculated pin, not a publisher-signed checksum**.
All **76 hashed wheel RECORD entries** and ZIP CRCs verified, but internal RECORD
hashes are not independent publisher authentication. No source-to-binary build
attestation or bitwise reproducible-build proof was established.
[Release metadata](../validation/official_flash_wheel/evidence/official-release.json),
[attestation response](../validation/official_flash_wheel/evidence/publisher-attestations.json).

Modal's [official installation example](https://modal.com/docs/examples/install_flash_attn)
uses this same CUDA 12 / Torch 2.6 / ABI FALSE release family, with CPython 3.13.
It supports the installation approach; our CPython 3.11 result comes from the
actual local checks below. Its example dependencies, GPU function and cloud
commands were **not** adopted or run.

## Compatibility evidence

| Requirement | Actual result |
| --- | --- |
| Python/platform | CPython **3.11.18**, `cpython-311-x86_64-linux-gnu`; wheel tag `cp311-cp311-linux_x86_64`; native ELF64 x86-64 |
| Torch/CUDA | Torch **2.6.0+cu124**, runtime **12.4**; native extension and original CPU probe load successfully |
| C++ ABI | Installed Torch `_GLIBCXX_USE_CXX11_ABI=false`, matching the ABI FALSE candidate |
| GLIBC | Environment **2.35**; binary's highest required GLIBC version **2.14**; all required versions available |
| C++ symbol versions | Highest required **GLIBCXX_3.4.18** and **CXXABI_1.3.5**; no missing required versions |
| GPU code, static inspection only | `cuobjdump --list-elf` finds **SM80 and SM90** cubins; H200 is compute capability **9.0**. No kernel executed. [NVIDIA table](https://developer.nvidia.com/cuda/gpus) |
| Shared libraries | `ldd` with the Torch/package library context resolves every dependency; real imports require no added loader path |
| Actual native import | `flash_attn_2_cuda` loads from **venv/site-packages**; interface binds that native module; its hash matches the wheel binary; no attention fallback |
| Dependency check | `pip check`, exit 0: no broken requirements |
| Complete original CPU probe | Exit **0**; `imports_passed=true`, `commercial_mdx_only=true`, `no_gpu_build=true`; creative quality remains `UNVERIFIED` |

Running bare `ldd` on the extension alone reports Torch libraries as unresolved,
because they live in Torch's package directory. The contextual `ldd` inspection
supplied those paths **only to ldd**. Actual native import and the unchanged CPU
probe ran **without an `LD_LIBRARY_PATH` addition** and loaded successfully.
[Bare ldd](../validation/official_flash_wheel/evidence/native-ldd-unadjusted.log),
[contextual ldd](../validation/official_flash_wheel/evidence/native-ldd-torch-context.log),
[symbol assessment](../validation/official_flash_wheel/evidence/symbol-version-assessment.json),
[architecture assessment](../validation/official_flash_wheel/evidence/gpu-architecture-assessment.json).

The initial native-import diagnostic loaded the adjacent extracted copy of the
same official binary. That diagnostic was retained and corrected with **Python
`-I` isolation**; the final result explicitly identifies the installed venv
extension. The complete original probe used a separate path and passed once;
it was not rerun for this diagnostic correction.
[Final native import](../validation/official_flash_wheel/evidence/flash-native-import.log).

## Installation and original probe

Only the exact local wheel was installed, with network/GPU devices unavailable:

```text
python -B -m pip --isolated install --no-index --no-deps --only-binary=:all: --no-cache-dir <exact-official-wheel>
python -I -B <native-import-check.py>
python -B -m pip check
python -B /opt/step3c4/runtime/probe.py
```

Installation exited 0 in **9.008 seconds**. No dependency resolution, third-party
wheel, compiler, CUDA kernel, model download or inference was invoked.
[Install log](../validation/official_flash_wheel/evidence/official-wheel-install.log).

The executed probe is byte-identical to the locked workspace script. Its expected
FFmpeg links and duration-shim chmod were confined to writable copies, preserving
the original rootfs/workspace files. It exercised actual imports, excluded-package
checks, vendored MDX checksums and FFmpeg packaging; nothing was mocked.
[Probe identity](../validation/official_flash_wheel/evidence/original-probe-identity.json),
[complete output](../validation/official_flash_wheel/evidence/original-complete-cpu-probe.log),
[receipt](../validation/official_flash_wheel/evidence/original-complete-cpu-probe.json).

The unchanged probe emits a nonfatal pydub FFmpeg lookup warning before its own
link setup and an upstream TMA import banner. These are retained in the log;
no benchmark, transcoding workload or GPU test was run.

## Difference from the original source-build specification

- The original separately pinned source archive (`f03485c9a49a4d68d0733acdcad80ab0e72afa025a777fdc2966ceccf9d51765`)
  would compile locally with CUDA **12.4.1 / NVCC 12.4.131**, GCC **11.4.0** and
  setuptools **80.9.0**. Its partial build remains preserved.
- Upstream's wheel-selection code documents CUDA **12.3** builds for its CUDA 12
  wheel family. This is a publisher source declaration, not an authenticated build
  attestation for this asset. The wheel records setuptools **75.8.0** as its
  generator; the installed runtime setuptools remains **80.9.0**. Exact publisher
  compiler/flags/container provenance remains **UNVERIFIED**.
- All **58 compared Python implementation files** are byte-identical to the pinned
  source archive. Native binary equivalence against a local source build cannot
  be established because that build never completed. [Comparison](../validation/official_flash_wheel/evidence/python-source-comparison.json).
- Wheel metadata installs version **2.7.4.post1** without the filename's CUDA/Torch/ABI
  suffix. Therefore version-only pinning does **not** identify this binary. Future
  reproducibility requires its full official URL, asset identity and exact wheel
  SHA-256. The source archive hash does not verify the wheel.
- No weights, precision, sampling steps, resolution or model instructions changed.
  No quality reduction or numerical equivalence is inferred from CPU imports.
  Later separately authorized GPU validation must check actual H200 kernel
  execution, BF16 behavior, numerical correctness and full generation; human
  review remains necessary for creative quality.

## Preservation and stop decision

All **91 locked LongCat Python versions** and every other pre-existing installed
package version are unchanged. Only `flash-attn==2.7.4.post1` was added to the
isolated venv. All **5,290 original partial-compilation files** retain bytes,
sizes and modification times, with no new files in that original tree. No owned
runtime/compiler process remains. [Runtime/artifact verification](../validation/official_flash_wheel/evidence/runtime-preservation.json).

All **241 pre-existing workspace files** are unchanged, including production
implementation, prior evidence, locks, plans, authorizations and the consumed
cloud claim. Database remains empty with unchanged SHA-256
`d02af1c627d20961d0453940aaac722a8b31c4c977215e088e4864daaedd1e1f`.
[Workspace verification](../validation/official_flash_wheel/evidence/workspace-preservation.json).

**Zero Modal/cloud compute operations or spending, zero GPU execution, zero
source compilation, zero model downloads and no reused cloud authorization.**
Only public official software/repository downloads were used; no account billing
query was made. Large binaries remain outside OneDrive in the retained local
environment. New workspace files are limited to this report and
`validation/official_flash_wheel/`.

**PASS: complete local CPU runtime compatibility with this exact official wheel.**
**GPU execution / production readiness: UNVERIFIED; no execution authorization.**
The locked production runtime still specifies its original source-build path.
Any adoption into that runtime requires an explicit reviewed migration and new
plan/authorization fingerprints; no such migration or cloud attempt was made.
Local reproduction commands are in the new [validation README](../validation/official_flash_wheel/README.md).
