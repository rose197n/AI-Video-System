# CPU-only Modal environment preparation — attempt result

**Recorded 15 December 2026, Asia/Calcutta. Decision: FAIL for environment preparation; NO-GO for model downloading or generation.**

The operator explicitly authorized one CPU-only attempt with a proposed maximum gross budget of **$2**, using the existing `preflight/longcat_cost/state/image.json`. The matching authorization was completed, and the prepared command was invoked once. No corrected build or new attempt was started.

## Execution and failure

| Item | Actual result |
| --- | --- |
| Authorization ID | `longcat-cpu-image-9399c40414d2451087a89f8e98382ee3` |
| App ID | `ap-TBLVAVXg5F1kaVztW9x795` |
| App name | `longcat-cost-image-1279e4308451917e` |
| Provider app lifetime | 14 December 2026, approximately **23:51:52–23:53:52 IST** |
| Controller elapsed time | **127.809556 seconds** |
| Semantic execution result | **FAILED** |
| Command process exit | 0 — the CLI returned a JSON failure result; this is not a successful build |
| Environment dependency installation | **NOT RUN** |
| Environment import verification | **NOT RUN** |
| GPU allocation | No GPU requested; reported resource charges contain CPU/Memory only |
| Model weights / video generation | None downloaded or generated |
| Authorization | **CONSUMED**, including after failure; no retry authorized |

Modal rejected creation of the CPU installer Function with:

> The Image for the `install_runtime` Function (`im-yHLVwMvMcoxxBEXxi5SIu4`) uses Python 3.10, which is not supported by Modal client 1.7.0.dev0+. Use an Image with a newer Python version.

The pinned runtime is CPython **3.10.19** and the installed local SDK is **1.7.0**. The failure occurred at provider Function creation, before the installer body ran. Torch/FlashAttention/MDX/official-runner imports were therefore never verified.

The previous CPU definition tests did not exercise this server-side admission rule. The preflight missed that compatibility gate. No Python version, SDK, dependency lock, model precision or source file was changed to work around it.

Exact command executed:

```powershell
& 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe' -B -m preflight.longcat_cost run --execute --plan preflight/longcat_cost/state/image.json --authorization preflight/longcat_cost/state/image.authorization.local.json
```

## Actual image IDs

These are completed **bootstrap layers**, not a complete inference environment:

| Image ID | Provider log evidence |
| --- | --- |
| `im-ugVZlgby6DETjm5fT9FlP0` | Pinned NVIDIA CUDA base imported; built in88.28s |
| `im-wX3Qy5kVNSJORIYEeDfYeW` | SHA-verified Python archive installed and locked source payload copied; built in9.09s |
| `im-r3knIiAcubP3CymdfNcl63` | Source-copy layer; built in2.36s |
| **`im-yHLVwMvMcoxxBEXxi5SIu4`** | Last completed installer-source layer; built in1.83s; installer Function rejected against this image |

**Verified usable runtime image ID: NONE.** No `image-ready.json` was produced. The last bootstrap ID must not be promoted into an imports-passed receipt or supplied to later phases as a prepared inference image.

The planned4CPU/32GiB installer allocation was never admitted. The CPU builder did perform the base/bootstrap work above; its exact peak CPU/RAM allocation was not measured. Layer build durations are not inference benchmarks.

## Resource termination

The original controller receipt retained `cleanup: UNCONFIRMED` and `resource: UNKNOWN` after the pre-Function failure. It has not been overwritten.

Independent provider checks established:

- App list observed **stopped**, **0 tasks**, at14 December23:57:56 IST.
- Latest App info at15 December **02:07:39 IST** again reports **stopped**, with **no registered Functions**.
- Latest provider stopped timestamp:14 December **23:53:52.783217 IST**.
- Final app logs show the uncaught compatibility exception and scoped SDK app stop.
- All four observed bootstrap image builds completed; the expensive installer did not start.

**Termination verification: PASS for the owned app.** No running GPU, warm service or persistent deployment was created. No later model/download/generation phase was invoked.

The diagnostic gap arose before Function hydration: the original automated status/billing path could not complete its receipts. Separate provider evidence supplies the termination and cost results below; the initial failure receipt remains available for traceability.

## Cost evidence

Latest provider observation: **15 December2026,02:07:39 IST**, covering the completed18:00UTC billing hour.

| Provider-reported field | USD |
| --- | ---: |
| Cost attributed to this app | **0.00055301** |
| CPU resource line | 0.00047300 |
| Memory resource line | 0.00008000 |
| Workspace ephemeral-app breakdown | 0.00055301 |
| Workspace top-level metered total | 0.00000000 |
| Workspace billed/invoiced total currently reported | **0.00000000** |
| Authorized proposed maximum | **2.00** |

The resource-line sum differs from the app total by0.00000001; preserve the provider's numbers rather than changing them to force agreement. The workspace top-level totals also do not yet reconcile with its resource breakdown. These are differently scoped/updated provider billing views.

**No budget overrun is observed. Reported app gross cost is $0.00055301; finalized invoice settlement remains UNVERIFIED.** The currently displayed$0 billed total is not proof that the attempt had zero economic cost. No extra spending authorization was created.

A more detailed read-only query was temporarily blocked because automatic approval review reached its usage limit. After the reset, the stopped-app and resource-level billing queries completed successfully. No browser fallback, approval bypass or new build was used.

## Integrity and authorization preservation

The current image plan still validates against the approved source fingerprints:

- Locked Step3C.4 bundle: `047f23763a3e0496f5dd7c1e6cc10056bbc7ab86be72bab7e36bd59c32974610`.
- Cost implementation bundle: `11cf7040fe1bcedd22b62e1d5bb857538103219fb7f6f015328efe23365359fb`.
- Plan fingerprint: `aec3acdf8aa7195565d98b770185c816571c89f9f182e8a14483be771342f330`.
- Model manifest SHA-256: `f3e4d9e402e82ab9dc88c3859d6af504b9aed433273de157da33a090d47aa072`.
- Production database, opened read-only/immutable: **0 records**, unchanged SHA-256 `d02af1c627d20961d0453940aaac722a8b31c4c977215e088e4864daaedd1e1f`.

The only pre-existing file intentionally edited was the explicitly authorized matching authorization JSON. All runtime source fingerprints match the approved plan. Other writes are the consumed claim, attempt outputs and this new result report. Locked implementation, existing reports, the image plan and production records were not edited.

## Evidence files

All attempt evidence is under:
`preflight/longcat_cost/outputs/1279e4308451917e61cb3d90a826c03a10598c87803bbea13f866f19ffb5d4b9/`

- [Original execution result](../preflight/longcat_cost/outputs/1279e4308451917e61cb3d90a826c03a10598c87803bbea13f866f19ffb5d4b9/result.json).
- [Final provider build logs](../preflight/longcat_cost/outputs/1279e4308451917e61cb3d90a826c03a10598c87803bbea13f866f19ffb5d4b9/provider-app-log-final.txt).
- [Initial independent status/billing](../preflight/longcat_cost/outputs/1279e4308451917e61cb3d90a826c03a10598c87803bbea13f866f19ffb5d4b9/provider-verification.json).
- [Refreshed lifecycle and resource-level cost](../preflight/longcat_cost/outputs/1279e4308451917e61cb3d90a826c03a10598c87803bbea13f866f19ffb5d4b9/provider-detail-verification-20261214T203739Z.json).
- [Local integrity and consumed-authorization verification](../preflight/longcat_cost/outputs/1279e4308451917e61cb3d90a826c03a10598c87803bbea13f866f19ffb5d4b9/local-integrity-verification.json).

## Stop decision

| Gate | Decision |
| --- | --- |
| One explicitly authorized CPU setup attempt | Completed once; authorization consumed |
| Dependency installation / imports | **FAIL / NOT RUN** — provider Python compatibility rejection |
| Usable environment image | **NONE** |
| Owned resource termination | **PASS** — stopped app, zero tasks, no registered Functions |
| Billing evidence | Provider gross app cost$0.00055301; current billed total$0; final settlement **UNVERIFIED** |
| Locked source / production integrity | **PASS** for approved bundle fingerprints and production DB checksum |
| Models / generation readiness | **NO-GO** |

Before a different attempt, a separate reviewed correction must resolve Modal-supported Python/runtime compatibility and the unhydrated-resource reporting gap. That work and any new cloud attempt require their own scope/authorization. **No retry, runtime change, model download or generation was performed after failure.**
