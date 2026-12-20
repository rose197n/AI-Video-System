# LongCat Stage 5 timing benchmark

Local implementation and validation passed. The benchmark plan is pending fresh operator approval. This directory is isolated from the successful Stage 5 attempt.

## Configuration

The asset-bound plan matches the successful 12-second run. It reuses the same references, speech, prompt, runtime image and read-only model Volume. BF16, both LoRA adapters, FlashAttention, the original seed, four segments of eight steps, the 736×1248 native MP4 at 25 FPS and the 702×1248 delivery crop are carried forward. The plan also retains the $6.00 gross ceiling, one attempt, existing replay protection and all deadlines and cleanup checks.

The adapter checks the SHA-256 of the official runner and pipeline before inserting timer calls in memory. It passes the original runner arguments and loads the pipeline at its original import point. It records both input source hashes and the two instrumented source hashes in the receipt.

## Timing boundaries

| Scope | Measurement |
| --- | --- |
| Weight verification | Existing worker wall time for all 40 model files |
| Model loading | Runner wall time from tokenizer loading through moving the assembled pipeline to the GPU |
| Audio conditioning | Wall time from vocal separation through audio embedding creation |
| Each of four segments | Separate host wall and same-stream CUDA event spans for conditioning, eight denoising steps and VAE decode |
| Native encode | Runner wall time around the original final FFmpeg save |
| Delivery | Separate worker wall time for native validation, delivery remux and delivery validation with output hashing |
| Output transfer | Controller time from first to last received chunk, per file and combined, plus local writes, verification and publication |

CUDA events measure elapsed time on the selected stream, including gaps between commands. Host wall times and CUDA spans can overlap. The runner reports wall time outside the instrumented spans separately, along with the cost in seconds of the one final CUDA synchronization. The receiver measures end-to-end chunk arrival as observed by the local controller. That interval includes stream waits and overlapping local I/O. It does not cover initial input upload time or measure network transit in isolation.

## Local validation

Seven [targeted tests](evidence/targeted-profile-final.log) passed in the existing CPU-only WSL runtime. Controlled host and CUDA clocks verified unit conversion, per-segment step counts, 24 events, one final barrier and deterministic transfer boundaries. The tests also covered incomplete and wrong-stream timing rejection, malformed receipts, output persistence and the original runner arguments and import order. Both pinned source files compiled with the inserted calls. Removing those calls reproduced the original bytes and abstract syntax trees.

Local Python timing bookkeeping measured a median of **0.0741 ms** for four simulated segments. Building and compiling the two overlays took **102.38 ms** in the local test, including input hash checks. Actual H200 event accuracy, driver and synchronization overhead, runtime and visual quality need the separately approved benchmark.

The [integrity and cost audit](evidence/local-integrity-and-cost.json) matched all **53** captured Stage 5 artifacts, including both MP4s and the historical authorization. All **723** files in the earlier preservation inventory also matched. It verified the fresh plan fingerprint and rejected both the old authorization and the unapproved request. The profile attempt has no execution state or output directory.

To reproduce the local test from the project root in PowerShell, using the retained WSL runtime and project path:

```powershell
$repo = '/mnt/c/Users/ctrld/OneDrive/Documents/AI-Video-System'
wsl.exe -- /usr/bin/python3 "$repo/migration/longcat_stage3_models/tools/local_tests.py" --revision "$repo/migration/longcat_stage5_profile" --select test_profile --name targeted-profile-review
```

## Cost and later execution gate

The saved run took **1,031.04 s** at the controller and **1,005.63 s** on the H200 task. Applying the saved **$7.22720/hour** H200, four-core and 256 GiB allocation rate to the entire controller interval, and adding prorated storage and estimated egress for the two actual output sizes, yields a repeat-run estimate of **$2.07314 gross**. The sealed conservative scenario remains **$5.73735 gross**, or **$0.26265** below the **$6.00** ceiling. These are scenarios using saved pricing and prior timings. The overlaid benchmark has no measured cloud cost, and the scenario does not guarantee a billing cap.

A later run requires fresh asset-upload and crop approval for the profile request, current account and rate evidence, and an authorization window within the preserved model-cache review deadline. The benchmark passes only if it returns all four timing records with eight steps each, reconciles runner wall time, retrieves and validates both MP4s against the original media contract, verifies termination, and reconciles provider-attributed gross cost within the approved ceiling. Creative quality remains a human review decision.
