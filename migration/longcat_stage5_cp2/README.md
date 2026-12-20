# LongCat two-H200 context-parallel benchmark

This isolated candidate uses the same runtime image, read-only model Volume, inputs, seed, weights, BF16, FlashAttention 2, LoRA schedule, eight inference steps per segment, and output settings as the profiled one-H200 run. The comparison uses the existing 12-second portrait shot with four sequential segments, 736×1248 native output, and the 702×1248 delivery crop at 25 FPS. The five-model lineup remains LongCat Avatar 1.6, Qwen3-TTS 1.7B Base, MuseTalk 1.5, TaoMate-FVSR, and FlashVSR+ Turbo. This candidate exercises LongCat only.

## Isolated execution

- The worker launches two static ranks inside one Modal Function and the existing bounded POSIX child process group. The ranks use a per-job file rendezvous with NCCL, and the launcher stops the peer on failure. Rank 0 keeps seed 42 and supplies the conditioning through the original context-parallel pipeline.
- Only the DiT uses spatial context parallelism. The three source overlay edits install the local NCCL rendezvous, exchange the true rank-0 speech embedding shape and dtype, and replace the upstream tiled VAE branch. Rank 0 calls the same full-frame VAE as the one-GPU run. It broadcasts the unchanged decoded tensor to rank 1 before the next continuation. Rank 0 alone encodes the native MP4.
- The sealed scope retains asset and model SHA-256 verification, a read-only `/models` mount, the original runtime image, offline inference, one attempt with local and provider replay claims, output hash checks, and retrieval of both MP4s. Provider verification requires a stopped app, a terminal two-H200 task, and zero active resources in the environment.
- The server limit is 1,550 seconds with a 120-second startup limit and a 30-second cleanup allowance. The local limit is 1,520 seconds. The child limit is 1,370 seconds or the remaining local allowance minus the 90-second transfer reserve, whichever is lower. At the saved $12.21720/hour full allocation rate, the 1,700-second sizing scenario plus prorated storage and capped egress is about **$5.78 gross** under the **$6.00** ceiling. This is a cost scenario. Provider billing can exceed estimates.

## A/B acceptance

**A** is the completed one-H200 profile run. Its fingerprint, media checksums, timings, termination and billing evidence are bound into B. **B** is one fresh two-H200 run with the identical sealed inputs. The control measured 753.70 seconds of rank-0 denoising, 1,061.79 seconds controller wall time, and $2.08330362 provider-attributed gross usage. Reusing A avoids additional GPU cost. Host placement, startup and cache variation can still affect the comparison.

| Gate | Acceptance |
| --- | --- |
| Denoising | At least 1.4× faster than A, or at most 538.36 seconds over four eight-step segments. Report both ranks and wall and CUDA-event spans. |
| End to end | At least 20% faster than A, or at most 849.44 seconds on the controller clock, including validation and receipt of both MP4s. |
| Media and audio | Both files pass integrity and decode checks. The delivered output has the original geometry, 300 frames at 25 FPS, a 12-second audio timeline, and identical encoded audio packets and timing to A. |
| Objective comparison | On corresponding decoded delivery frames, pooled RGB PSNR is at least 30 dB and the lower fifth-percentile PSNR screen is at least 26 dB. The screen detects substantial divergence. |
| Human equivalence | Compare A and B side by side at normal speed with sound, then inspect the continuation boundaries and articulation. Confirm equivalent facial identity, body proportions, outfit, lighting, movement, blink and mouth timing, scene stability, and natural texture. Creative equivalence requires this explicit review. |
| Cost and cleanup | Verified stopped app and exact two-H200 terminal task. Reconcile app-attributed provider gross usage of **$3.00 or less** for benchmark acceptance. The separate **$6.00** ceiling bounds the proposed execution scenario. |

The archived control establishes the 12-second quality and measurement reference. Passing B would support further context-parallel work. A 15-second or five-model target requires separate measurements.

## Local validation and later approval

From the Windows project root, run the targeted CPU suite and archived-media self-check with the retained WSL runtime:

```powershell
$repo = '/mnt/c/Users/ctrld/OneDrive/Documents/AI-Video-System'
$cp = "$repo/migration/longcat_stage5_cp2"
wsl.exe -- /usr/bin/python3 "$repo/migration/longcat_stage3_models/tools/local_tests.py" --revision $cp --select test_cp2 --name targeted-cp2-review
wsl.exe -- /usr/bin/python3 "$cp/tools/evaluate_offline.py" --check-control
```

The profile A controller, outputs, and previous authorizations remain historical evidence. The CP2 request is unapproved. Before a future attempt, verify current workspace, pricing, at least $6.00 in available credits, the $0 paid spend limit, and the existing cache review gate. Obtain fresh authorization for the exact fingerprint, two H200s, asset upload, delivery crop, and replay Dict use. The authorization must leave room for the local deadline and expire before the still-sealed cache review cutoff. The real two-H200 P2P/NCCL path, GPU memory usage, speed, and creative equivalence remain unverified.

After a future authorized attempt, run the existing CP2 reconciler for termination and closed-hour billing. Pass the attempt directory, stopped-task receipt, and its `closed-hour-billing.json` to `tools/evaluate_offline.py` using `--termination` and `--billing`. The evaluator produces an objective report and leaves creative approval to the operator.
