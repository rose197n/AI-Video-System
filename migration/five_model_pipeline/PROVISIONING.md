# Provisioning for the first integrated quality test

The commands below target separate Linux x86-64 workspaces. `plan` is read-only and prints the exact checkout commit and revision-pinned acquisition commands. Private, non-commercial local provisioning for technical evaluation is authorized; do not allocate GPUs, incur paid operations, dispatch provider workers, or generate media. Commercial deployment remains out of scope. This guide reuses the validated LongCat image and model Volume. No LongCat checkout, rebuild, or download is required.

## 1. Export the exact source and asset commands

Run from `migration/five_model_pipeline`. Set `PY311` to the existing pinned Python and choose a dedicated native WSL path. The printed commands are data and should be reviewed before use. They are never executed by `plan`.

```bash
PY311=/var/tmp/longcat-python311-vpqcyhgf/venv/bin/python
BASE=/var/tmp/five-model-workers
for worker in qwen3_tts musetalk taomate_fvsr flashvsr_plus; do
  "$PY311" -B provision.py plan "$worker" "$BASE/$worker/source" "$BASE/$worker/inbox"
done
```

Each Hugging Face command targets one exact revision and file. The inventory distinguishes publisher LFS SHA-256, Git blob identity, OpenMMLab filename prefixes, and third-party corroboration. The two MuseTalk parser files and four TaoMate pose files need approved full SHA-256 evidence before staging. The mirror digests recorded for MuseTalk help compare bytes from the original URLs. They do not establish publisher provenance or commercial rights. FlashVSR’s positional tensor is part of its pinned source tree. Do not fetch FlashVSR Base, Wan2.1 VAE, MuseTalk v1.0, SyncNet training weights, TaoMate’s GPEN path, or a second copy of LongCat. [Artifact manifest](auxiliary-runtimes.json) · [MuseTalk inference assets](https://github.com/TMElyralab/MuseTalk/blob/69963839c0cdb66f63a6530c98a329dc3015138b/download_weights.sh) · [TaoMate offline assets](https://github.com/TaoLiveAIGC/TaoMate-FVSR/blob/main/docs/inference.md) · [FlashVSR Turbo layout](https://github.com/OpenImagingLab/FlashVSR_Plus#model-files)

After independent artifact review and authorized acquisition, stage from the local inbox. This verifies every file before publishing any, refuses to replace an existing file, and performs no network operations. For workers with no supplemental digest requirements, `trusted-artifacts.json` can be `{}`. For each supplemental path, record an independently reviewed `sha256` and `source_evidence`. The staged destination and inbox must be separate.

```bash
"$PY311" -B provision.py stage-local "$worker" "$BASE/$worker/source" \
  "$BASE/$worker/inbox" "$BASE/$worker/trusted-artifacts.json"
```

For TaoMate, obtain the **resolved** configs from the exact OpenMMLab versions, with weights going to the inbox. The public YOLOX and RTMW download URLs and sizes are in the manifest. Use these commands only with permission to fetch those assets. Review and hash their output before staging. Supply the finished, approved face crop at job preparation. This route omits GPEN.

```bash
POSE_MIM="$BASE/taomate_fvsr/pose-venv/bin/mim"
POSE_INBOX="$BASE/taomate_fvsr/inbox/models/dwpose"
"$POSE_MIM" download mmdet --config yolox_l_8xb8-300e_coco --dest "$POSE_INBOX"
"$POSE_MIM" download mmpose --config rtmw-x_8xb320-270e_cocktail14-384x288 --dest "$POSE_INBOX"
```

## 2. Build each environment from an approved local wheelhouse

| Worker | Starting lane | Additional requirements |
| --- | --- | --- |
| Qwen3-TTS 1.7B Base | Python 3.11.18, PyTorch and torchaudio `2.6.0+cu124`, `transformers==4.57.3`, `accelerate==1.12.0` | Use the pinned `qwen-tts` checkout and its package metadata. Include the verified official `flash-attn==2.7.4.post1` wheel, SoX, libsndfile, and the model’s bundled speech tokenizer. [Pinned requirements](https://github.com/QwenLM/Qwen3-TTS/blob/022e286b98fbec7e1e916cb940cdf532cd9f488e/pyproject.toml) |
| MuseTalk 1.5 | Python 3.10, PyTorch `2.0.1+cu118`, torchvision `0.15.2+cu118`, torchaudio `2.0.2+cu118` | The official CP310 MMCV `2.0.1` wheel is available for the Torch 2.0/CUDA 11.8 lane. Include MMDetection `3.1.0`, MMPose `1.1.0`, compatible MMEngine, the pinned inference requirements, FFmpeg, GL and GLib. [Official MMCV wheel index](https://download.openmmlab.com/mmcv/dist/cu118/torch2.0.0/index.html) · [Pinned requirements](https://github.com/TMElyralab/MuseTalk/blob/69963839c0cdb66f63a6530c98a329dc3015138b/requirements.txt) |
| TaoMate-FVSR | Python 3.11.18, PyTorch `2.6.0+cu124`, torchvision `0.21.0+cu124` | Separate Python 3.10 pose lane with PyTorch `2.5.1+cu121`, MMCV `2.1.0`, MMDetection `3.3.0`, and MMPose `1.3.2`. The checked official CUDA 12.1/Torch 2.5 MMCV indexes returned 404. A reviewed wheel or an isolated source build of MMCV with CPU ops is still needed. This is a candidate build path. [Upstream pose setup](https://github.com/TaoLiveAIGC/TaoMate-FVSR#full-scene-components) · [MMCV build documentation](https://mmcv.readthedocs.io/en/latest/get_started/build.html) |
| FlashVSR+ Turbo | Python 3.11.18 candidate, PyTorch `2.6.0+cu124`, Triton `3.2.0` | Use the in-tree `flashvsr-attn==0.1.0` package and the previously verified FlashAttention wheel. Install the pinned repository requirements. Require `triton_block_sparse` and FFmpeg with FFV1, libx264 and AAC. The GPU kernel remains unvalidated. [Pinned requirements](https://github.com/OpenImagingLab/FlashVSR_Plus/blob/b515ffc6dba57fdc9ad84c66cadd87d05f27590a/requirements.txt) · [Published operator options](https://github.com/OpenImagingLab/FlashVSR_Plus#install-an-attention-backend) |

The Python and CUDA choices above are isolated candidates. The exact dependency closure must be resolved on Linux for each lane. Use the official PyTorch index printed by `plan` for its selected CUDA build, the pinned source dependency files, and the published OpenMMLab wheel where available. Save the complete transitive wheel lock as `name==version --hash=sha256:<digest>` lines, including local native and build dependencies. Build Tao’s pose MMCV only in the pose lane against the pinned Torch runtime and upstream source tag, then review the resulting wheel before admitting it. Never substitute `mmcv-lite` for the compiled ops. [Official PyTorch lanes](https://pytorch.org/get-started/previous-versions/)

For the documented CPU pose route, the candidate MMCV build command after approval is below. Use a separate build environment with the exact reviewed pose Torch and build tooling, leaving the final pose venv unused until the wheel is audited. No live CUDA kernel is needed for this build path. Source-build compatibility remains unverified. [Pinned MMCV v2.1.0 source](https://github.com/open-mmlab/mmcv/commit/57c4e25e06e2d4f8a9357c84bcd24089a284dc88)

```bash
test ! -e "$MMCV_210_SOURCE" && git init "$MMCV_210_SOURCE"
git -C "$MMCV_210_SOURCE" fetch --depth 1 https://github.com/open-mmlab/mmcv.git \
  57c4e25e06e2d4f8a9357c84bcd24089a284dc88
git -C "$MMCV_210_SOURCE" checkout --detach 57c4e25e06e2d4f8a9357c84bcd24089a284dc88
CUDA_VISIBLE_DEVICES='' MMCV_WITH_OPS=1 FORCE_CUDA=0 \
  "$POSE_BUILD_PY" -m pip --isolated wheel --no-index --no-deps --no-build-isolation \
  --wheel-dir "$POSE_WHEELHOUSE" "$MMCV_210_SOURCE"
```

Install and bind only from a reviewed local wheelhouse and existing pinned checkout. `install-offline` refuses an existing venv, an unchecked URL in a requirements file, or a direct version that differs from the lane. It uses `--no-index --no-deps --require-hashes` for the reviewed wheel lock. The source packages are installed from their pinned checkout without network dependency resolution. Run the same command with `--lane pose`, a Python 3.10 interpreter, and separate wheelhouse and lock for TaoMate’s pose environment.

The system WSL interpreter reported **3.14.4**. `python3.10`, `sox`, and `ffmpeg` were absent from its PATH, and the four worker packages were absent from that interpreter. Supply a separate Python 3.10 base for MuseTalk and the TaoMate pose lane and install SoX in the auxiliary worker environment. The pinned validation venv already provides a usable FFmpeg binary through `imageio-ffmpeg`. Scope its use through the receipt instead of relying on the host PATH.

```bash
FFMPEG=$("$PY311" -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')
"$PY311" -B provision.py install-offline "$worker" "$BASE/$worker/source" \
  "$WORKER_BASE_PY" "$BASE/$worker/venv" "$BASE/$worker/wheelhouse" "$BASE/$worker/deps.lock"

"$PY311" -B runtime_gate.py bind "$worker" "$BASE/$worker/source" \
  "$BASE/$worker/venv/bin/python" "$FFMPEG" "$BASE/$worker/evidence.json"

# TaoMate binding also needs: --pose-python "$BASE/taomate_fvsr/pose-venv/bin/python"
```

`evidence.json` supplies `licenses`, `trusted_artifacts`, and `dependency_lock_path`. For Qwen and FlashVSR, add `flash_attention_wheel_path` and `flash_attention_install_provenance`. For TaoMate, add `pose_dependency_lock_path`. Each reviewed dependency receipt lists normalized `installed_distributions`, wheel `artifact_sha256` values, and `provenance`. For this task, an operator-authorized private evaluation entry uses `APPROVED_FOR_PRIVATE_NONCOMMERCIAL_EVALUATION`, the exact scope `PRIVATE_NONCOMMERCIAL_TECHNICAL_EVALUATION`, and `commercial_clearance: DEFERRED`. This records the requested use scope; it is not a third-party license grant or commercial clearance. `APPROVED_FOR_TEST_AND_COMMERCIAL_USE` remains a separate decision and is accepted only with supporting evidence. Use `runtime_gate.py list "$worker"` for the keys. Bind performs `pip check`, masked CPU imports, exact direct version checks, source verification, FFmpeg encoder checks, and full artifact hashing. It produces a fingerprinted receipt. The worker rechecks the local dependency closure when admitting the receipt.

## 3. Required space and license gates

| Runtime assets | Exact verified-size subtotal | Open size or right |
| --- | ---: | --- |
| Qwen Base and speech tokenizer, 11 files | 4,544,170,364 bytes | Approved voice recording, transcript and voice rights. |
| MuseTalk v1.5 and inference auxiliaries, 10 files | 4,339,771,442 bytes | Private non-commercial evaluation only. The face-parser weights derive from CelebAMask-HQ, whose terms limit use to non-commercial research/education. HDTF commercial confirmation and separate commercial terms for the parser and ResNet18 remain deferred; no commercial clearance is claimed. |
| TaoMate, Wan VAE, HuBERT and pose assets, 10 files | 14,994,037,967 bytes | The pinned TaoMate model card declares Apache-2.0 for its model repository; Wan VAE and HuBERT are also Apache-2.0. YOLOX/RTMW checkpoint-specific terms were not stated in the inspected model listings. Private evaluation scope does not clear commercial use; retain publisher source and full digest for each pose asset. |
| FlashVSR Turbo, TinyDecoder and positional context, 4 files | 7,020,668,501 bytes | The pinned model card and code repository declare Apache-2.0; the in-tree Triton operator is part of that repository. FlashAttention is BSD-3-Clause. Existing artifact hashes are verified; the dependency-closure receipt and install provenance are still required. |
| **Total auxiliary minimum for currently sized files** | **30,898,648,274 bytes / 28.78 GiB** | Excludes the three unsized files, Python environments, caches and scratch. |

### Publisher evidence reviewed

This is a component-level source review, not legal advice. A framework or code license is not treated as a license for separately distributed weights unless the publisher says so.

- **MuseTalk 1.5:** The [pinned official README](https://github.com/TMElyralab/MuseTalk/blob/69963839c0cdb66f63a6530c98a329dc3015138b/README.md#commercial-use-faq) and [pinned model-card metadata](https://huggingface.co/api/models/TMElyralab/MuseTalk/revision/b32b9e5e6dcb70f4c9206ca35d094a6e9eec5975) say the code and weights may be used commercially, but the FAQ also says HDTF-related commercial use must be confirmed with the dataset maintainers. The [HDTF publisher README](https://github.com/MRzzm/HDTF/blob/main/README.md) states CC BY 4.0 for the dataset, which permits commercial reuse with attribution; the separate confirmation requested by MuseTalk is still absent. Separately, MuseTalk's [NOTICE](https://github.com/TMElyralab/MuseTalk/blob/69963839c0cdb66f63a6530c98a329dc3015138b/NOTICE) identifies the face-parser code as MIT, while the [parser publisher README](https://github.com/zllrunning/face-parsing.PyTorch/blob/master/README.md) says its pretrained model is trained on CelebAMask-HQ. The [CelebAMask-HQ dataset agreement](https://github.com/switchablenorms/CelebAMask-HQ#dataset-agreement) expressly restricts the dataset and derived data to non-commercial research/education. That blocks the parser checkpoint for commercial inference absent separate permission. The [TorchVision ResNet-18 docs](https://pytorch.org/vision/0.15/models/generated/torchvision.models.resnet18.html) identify the ImageNet-1K pretrained weights, but the inspected official sources provide no checkpoint-specific commercial grant for the linked ResNet18 artifact.
- **TaoMate-FVSR:** The pinned [Hugging Face model-card metadata](https://huggingface.co/api/models/TaoLiveAIGC/TaoMate-FVSR/revision/ac1bf4251a38eb50ef8ee01960a6cb54fc917f41) declares Apache-2.0 for the checkpoint repository; its [pinned code license](https://github.com/TaoLiveAIGC/TaoMate-FVSR/blob/8f49d0dd0c97cbfeccafc1c561719453d87c29f3/LICENSE) is Apache-2.0. The [third-party notice](https://github.com/TaoLiveAIGC/TaoMate-FVSR/blob/8f49d0dd0c97cbfeccafc1c561719453d87c29f3/THIRD_PARTY_NOTICES.md) says third-party model-weight licenses remain separate. The [official inference guide](https://github.com/TaoLiveAIGC/TaoMate-FVSR/blob/8f49d0dd0c97cbfeccafc1c561719453d87c29f3/docs/inference.md) identifies the [OpenMMLab YOLOX-L model listing](https://github.com/open-mmlab/mmdetection/blob/v2.25.0/configs/yolox/README.md) and [MMPose RTMPose listing](https://github.com/open-mmlab/mmpose/blob/v1.3.2/projects/rtmpose/README.md) for the pose checkpoints, but those listings do not give checkpoint-specific commercial terms. The Apache-2.0 framework licenses alone do not clear those weights.
- **FlashVSR+ Turbo:** The pinned [model-card metadata](https://huggingface.co/api/models/ruchangyao/FlashVSR_plus/revision/46b79520946ac67dec94d1566490690953c7debc) declares Apache-2.0 and lists the Turbo weights and shared TinyDecoder. The pinned [code license](https://github.com/OpenImagingLab/FlashVSR_Plus/blob/b515ffc6dba57fdc9ad84c66cadd87d05f27590a/LICENSE) is Apache-2.0; the positional tensor and Triton operator are in that repository. The required [FlashAttention version](https://github.com/Dao-AILab/flash-attention/blob/v2.7.4.post1/LICENSE) is BSD-3-Clause. These sources clear the stated FlashVSR commercial license gate, subject to retaining license notices. The local worker still cannot be bound until its reviewed dependency lock and FlashAttention install provenance are available.

The existing LongCat Volume is **63,163,395,226 bytes** and stays in place. Local two-copy staging of auxiliary artifacts alone needs **57.55 GiB** until the inbox copy is released. The existing LongCat venv measured **8,016,064,512 bytes / 7.47 GiB**, a reference point for five independent auxiliary environments including the pose lane. Allow **120 GiB of free host disk** for all staged models, virtual environments, wheel caches and media scratch. This is a planning allowance. Exact environment and intermediate sizes need the reviewed closures and a live run. The host `C:` drive had **269,637,615,616 bytes** free when checked. WSL’s virtual free space can exceed the underlying drive's capacity. [MuseTalk commercial FAQ](https://github.com/TMElyralab/MuseTalk#commercial-use-faq) · [TaoMate notices](https://github.com/TaoLiveAIGC/TaoMate-FVSR/blob/main/THIRD_PARTY_NOTICES.md) · [Qwen license](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base) · [FlashVSR+ model license](https://huggingface.co/ruchangyao/FlashVSR_plus)

## 4. First integrated test and budget

Reuse the original portrait and exact script from the sealed Stage 5 record. The local portrait hash matched. The Production Memory database contained zero character, identity, reference and approval records. Explicitly register the original portrait and a new recorded voice reference with its transcript and voice-cloning rights on the same identity revision, then approve the profile. The code rejects the previous ElevenLabs WAV as a reference or take. After a separately authorized Qwen run, normalize its recorded receipt and listen to the 15-second take before attaching approval. The resulting LongCat job binds both Qwen audio hashes and the original dialogue.

```bash
"$PY311" -B first_quality.py --catalog "$CATALOG" --profile "$PROFILE" voice
"$PY311" -B adapters.py normalize-take "$FFMPEG" raw-qwen.wav fresh-approved-candidate.wav
"$PY311" -B first_quality.py --catalog "$CATALOG" --profile "$PROFILE" video \
  qwen-receipt.json raw-qwen.wav fresh-approved-candidate.wav normalization.json take-approval.json
```

The actual dispatch still needs a provider-controlled, network-isolated worker with a fresh budget and authorization for each paid stage. The full integrated test starts with **Qwen → LongCat**. Add MuseTalk, TaoMate or FlashVSR only when operator review identifies a supported correction or an explicit upscale. A 375-frame correction must preserve each frame’s PTS and the original encoded audio. The quality score and whether corrections are warranted remain operator decisions. No provider run is launched by the commands above.

| Component | 15-second cost scenario |
| --- | ---: |
| Qwen on one L4, 2 CPU cores, 8 GiB, 60–180 billed seconds | $0.015–$0.045 allocated compute |
| LongCat CP2, 760–900 billed seconds at the sealed $12.21720/hour | $2.58–$3.05 allocated compute |
| **Combined estimated GPU-only cost** | **$2.12–$2.53** |
| **Combined estimated allocated compute** | **$2.59–$3.10** |

The estimate uses the measured 12-second CP2 charge of **$2.24878888**, a fifth denoise segment around 94.5 seconds from the measured continuation timings, and assumed time for 15-second export. Qwen, the fifth segment and the delivery overhead are unmeasured. The estimate excludes provision/build charges, persistent storage, egress beyond applicable allowances, corrections and rejected runs. Any correction must be individually costed after review. Public GPU rates alone are **$0.01236/minute** on L4, **$0.03318/minute** on L40S and **$0.08316/minute** on H200, with feasibility and runtimes unverified for the correction models. [Modal pricing](https://modal.com/pricing) · [CP2 closed-hour evidence](../longcat_stage5_cp2/outputs/4520a866f86af4de3fbe0512941c5e8256056ba6d475ac894602da301f9b54a0/closed-hour-billing.json)

The last verified credit balance was **$23.24**. Preserve **$20.00**. An 800-second LongCat worker deadline plus the existing 120-second startup and 30-second cleanup allowances, $0.014 overhead and $0.05 reserved for Qwen, totals **$3.288** before storage, already over the **$3.24** provisional margin. If billed at the published storage rate, the LongCat Volume alone models **$5.29/month**, with the known auxiliary bytes taking the combined model-storage scenario to **$7.88/month**. Confirm actual storage treatment and remaining credits before setting combined authorized ceilings. The current implementation has no approved budget that guarantees this integrated attempt can finish while preserving the reserve.

Use the same qualification catalog for both stages. It now reserves the gross ceiling of every claimed job in one transaction and rejects a new claim that would expose the production reserve. Those local reservations cannot bound provider billing and do not release automatically on failure.

## 5. Private Qwen voice sample

Use `qwen_sample.py` with the pinned WSL Python and a fresh, explicit operator authorization. It stages only the pinned Qwen checkpoint and missing Python packages on CPU, then runs the unchanged `qwen_worker.py` once on an L4. The raw WAV is unreviewed. Never replay an earlier authorization.

The retired upload, publisher-pull and image orchestration scripts and their original instructions are in `archive/qwen-orchestration/` for historical reference only. Leave the old receipts, authorizations and private assets in place.