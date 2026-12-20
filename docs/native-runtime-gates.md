# Native runtime gates — isolated continuation

**15 December 2026, Asia/Calcutta. OpenCV closure: PASS. FlashAttention progress: recoverable; safe full compilation on this host: UNVERIFIED.**

The retained `/var/tmp/longcat-python311-vpqcyhgf` environment was reused.
Previously passed Python 3.11.18 / Modal 1.7.0 decisions were not reopened.
No Python dependency installation or controller-test rerun was performed.

## OpenCV closure: PASS

Official Ubuntu 22.04 `jammy`, `jammy-updates` and `jammy-security` **main** repositories
resolved these direct packages:

| Package | Exact version | Provides |
| --- | --- | --- |
| `libgl1` | `1.4.0-1` | `libGL.so.1` |
| `libglib2.0-0` | `2.72.4-0ubuntu2.11` | GLib and GThread libraries |

Their complete package dependency closure added **42 packages, with zero upgrades
to existing system packages**. Dependencies include GLVND/GLX, Mesa, X11/XCB,
LLVM and their required libraries. Recommendations were disabled; declared
dependencies were retained. This is a CPU-validation system-library closure,
without GPU allocation, driver execution or changes to model quality settings.

The [complete exact package manifest](../validation/native_gates/evidence/ubuntu-package-manifest.json)
records **all 42 names, versions, architectures, dependency constraints, official
archive paths, sizes, SHA-256 and SHA-512 hashes**, plus available legacy hashes.
All downloaded SHA-256 hashes matched. Total download: **49,022,600 bytes**.
All three signed repository releases verified against the Ubuntu archive keyring
from the pinned base image. [Signature evidence](../validation/native_gates/evidence/ubuntu-release-signatures.json),
[download verification](../validation/native_gates/evidence/ubuntu-download-verification.json).
Sources: [Ubuntu archive](https://archive.ubuntu.com/ubuntu/dists/jammy-updates/InRelease),
[Ubuntu security archive](https://security.ubuntu.com/ubuntu/dists/jammy-security/InRelease).

Packages were installed using `dpkg --install` **only inside the disposable Ubuntu
root filesystem**, with namespace-local root mapped to the ordinary WSL user.
Network/GPU devices were unavailable, and the Python environment was mounted
read-only. WSL's host package database, settings and resource allocations were
not modified. Installation exited 0; subsequent `dpkg --audit` was clean.
[Installation receipt](../validation/native_gates/evidence/ubuntu-isolated-install.json).

Actual verification:

- [Before `ldd`](../validation/native_gates/evidence/opencv-ldd-before.log): GL, GLib and GThread unresolved.
- [After `ldd`](../validation/native_gates/evidence/opencv-ldd-after.log): **no `not found` entries** for OpenCV's recursive linked-library closure.
- [CPU test](../validation/native_gates/evidence/opencv-cpu-functionality.log): OpenCV **4.9.0** imports; exact BGR-to-gray pixels, area resize, Gaussian blur and lossless in-memory PNG encode/decode pass. OpenCL disabled; no GPU calls. GUI/display and GPU functionality were not tested.
- All **91 installed LongCat package versions** still match the original lock; NumPy 1.26.4, Python 3.11.18 and Modal 1.7.0 remain unchanged.

## FlashAttention: recoverable progress, constrained host

The original **2.7.4.post1** archive still matches SHA-256
`f03485c9a49a4d68d0733acdcad80ab0e72afa025a777fdc2966ceccf9d51765`.
All **5,187 checked native/package source files** match that archive.

Exactly **one C++ object is complete**, `flash_api.o` (14,737,280 bytes), with
unchanged SHA-256 `72b1daf03246e555ecdca088d8f2109e509ff727385b381aea5f3cd38a4a648d`.
**84 CUDA object targets remain**, followed by linking/wheel packaging and imports.
No CUDA object completed during the previous attempt.

A Ninja **dry run on a copied build-metadata/object tree** exited 0, skipped the
completed C++ object and listed 84 pending CUDA commands. **No compiler command
executed.** The initial strictly read-only dry run was blocked when Ninja tried
to remove an interrupted depfile; repeating on the copy preserved the original
tree and resolved that diagnostic limitation. [Resume assessment](../validation/native_gates/evidence/flash-resume-assessment.json).

Future reuse requires the retained source/build paths, compiler, Python/PyTorch
ABI and identical flags. Build **in place from the retained source directory**;
a fresh tarball installation does not establish progress reuse. Preserve the
existing SM80/SM90 targets, source defaults and original precision. Partial work
inside the interrupted CUDA target must restart; only the completed C++ object
has demonstrated reuse eligibility.

| Resource/tool | Observed |
| --- | --- |
| RAM / swap | **6.45 GiB RAM**, approximately 5.8 GiB available at inspection; **2 GiB swap**, unused |
| CPU | 12 logical CPUs; effective cpuset 0–11; no additional cgroup CPU quota |
| Disk | Approximately **937 GiB free** at initial inspection |
| Compiler | CUDA NVCC **12.4.131**, GCC **11.4.0**, GNU ld **2.38** |
| Build framework | Python **3.11.18**, Torch **2.6.0+cu124**, Ninja distribution **1.11.1.4** |
| Retained flags | `MAX_JOBS=1`, `NVCC_THREADS=1`; CUDA compile commands target SM80 and SM90 |

The [original setup source](../validation/native_gates/evidence/flash-setup.py.txt)
estimates roughly **8–9 GiB peak per job at four NVCC threads**. This is an upstream
heuristic, not a measured requirement for our one-thread build. Lower thread
count may reduce memory, but worst-case peak across the 84 remaining targets,
linking peak and completion time remain **UNVERIFIED**. Disk and tools are
sufficient for planning; RAM safety is not established. Do not infer a build ETA
from the earlier deliberately stopped attempt. [Upstream versioned source](https://github.com/Dao-AILab/flash-attention/blob/v2.7.4.post1/setup.py).

**Recommendation: do not start a lengthy compilation on this 6.45 GiB WSL host.**
Prefer an already available **CPU-only Linux host with 16–32 GiB physical RAM
(32 preferred), 4 or more logical CPUs and at least 20 GiB additional build scratch
beyond the retained environment**. These are conservative planning estimates,
not verified minimum requirements or a completion guarantee. Keep one job/one
NVCC thread initially, the same CUDA/GCC/Python/PyTorch/source pins, an independent
deadline and memory/swap monitoring. No such alternative host was verified
available here. Do not change WSL allocations to implement this recommendation.

Only after a separately authorized build should the wheel be installed without
dependency changes and the original CPU runtime import probe rerun. No permanent
runtime migration or cloud execution is authorized by this report.

## Preservation and stop verification

All **189 pre-existing workspace files** retain their original content hashes,
sizes and modification times, including prior validation evidence, production
files, locks, plans, authorizations and the consumed cloud claim. Production
database: **0 records**, unchanged SHA-256
`d02af1c627d20961d0453940aaac722a8b31c4c977215e088e4864daaedd1e1f`.
[Preservation evidence](../validation/native_gates/evidence/preservation.json).

No Modal SDK/service calls, cloud builds, allocations, deployments, billing
queries, model-weight downloads, generation or spending operations occurred.
Only public software/repository HTTPS downloads were used. This is operation
evidence, not a refreshed account billing statement. The consumed cloud
authorization was not reused. No owned compiler/runtime processes remain; the
original partial objects are unchanged. [Stop/boundary evidence](../validation/native_gates/evidence/zero-cloud-and-stop.json).

New workspace files are limited to this report and `validation/native_gates/`.
The successful system-library closure remains in the disposable local rootfs;
the earlier failure report and evidence were preserved as historical results.
