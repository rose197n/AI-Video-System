# Stage 1 CPU cloud image preparation — 15 December 2026

**Overall: FAIL under the sealed execution contract.** The single authorized CPU image build and complete CPU import probe passed. The controller exited **1**, withheld `image-ready.json`, and reported cleanup **UNCONFIRMED** because Modal deleted/unregistered its temporary builder Function before the required stats lookup. No implementation fix, rebuild, retry, production promotion or subsequent stage was performed.

## Authorization and unchanged plan

The operator explicitly authorized exactly one attempt, maximum gross **$1.00**, workspace `nitish-70583`, environment `main`, builder `2026.10`, with all three required acknowledgements. Approval was first observed at 14:01:59 UTC; a conservative **15:00:59 UTC** expiry was recorded. The existing fresh draft ID `stage1-cpu-ef7530ca-6509-4da6-87e9-5bd17ef7250f` was completed using that genuine approval. Its durable local claim is consumed and must never be reused. The named replay Dict `longcat-stage1-cpu-replay-v1` was created/hydrated for control metadata and retained; no model/output Volume was created.

Sealed plan fingerprint: `b78c88e6ed65c933a2ff6ee8e7d4d0774d0259e7000787f96d2d70ab473a0848`. Authorization validation returned VALID before the single execution. Completed local tests were not repeated.

Executed once from `migration/longcat_stage1_revision`:

```powershell
& 'C:\Users\ctrld\AppData\Local\Python\pythoncore-3.14-64\python.exe' -B -u -m preflight.longcat_cost run --execute --plan plans/image.json --authorization plans/image.authorization.local.json
```

The local setup helper initially failed its working-directory assertion before any write/cloud call; the assertion was corrected, authorization was then completed, and the execution command was submitted exactly once. This was not a cloud retry.

## Actual image and runtime evidence

| Item | Actual result |
| --- | --- |
| Final image ID | `im-w3a4hmYSGme9PCBYHDgFzK` |
| App | `ap-ye2NfMtt2pDNhzmBBNPh4B` |
| CPU builder Function | `fu-XjhKh5KITvvnGmMTTye83j` |
| Probe Function | `fu-F1nMzW1VNjUDy5dN8ithvm` |
| Probe call | `fc-01M9X0H2XKBYYTSTTTB2N6NMYX` |
| Controller elapsed time | 304.349024 seconds, including its verification/billing steps |
| App lifecycle | Created 14:03:53.788868 UTC; stopped 14:08:47.499315 UTC |
| CPU import probe | `imports_passed=true`, `commercial_mdx_only=true`, `no_gpu_build=true` |
| Runtime | Python 3.11.18; Modal 1.7.0; Torch 2.6.0+cu124; CUDA runtime 12.4 |
| FlashAttention wheel SHA-256 | `58853b28a5a926cae14402bfd8d4d93a45ebf8f9e79533f37ab09d0d77a99c05` |
| Runtime fingerprint | `acdd3d562bdec267a2041774b5ea5dc414607539b5689651341d29843ddef6bf` |
| Stage 1 adapter fingerprint | `72283ba2ef77d2bf90b79a4d11190f1a421d40a6b0dd8580fb816ef02f7f5084` |
| Ready receipt | **Not published**; original controller result preserved |

The unchanged installer verifies hashes/sizes of the 42 system-package artifacts, installs the 116 pinned runtime packages (original 91 LongCat versions plus 25 SDK extras), verifies their versions, installs the exact FA wheel without dependencies/source compilation, stages hash-pinned source code, runs `pip check`, and runs the complete unmodified CPU probe. The provider logs contain `No broken requirements found.` and successful final image construction. A completed installer and the returned matching runtime/claim/adapter fields support this CPU runtime PASS. This is not a GPU-kernel, numerical-correctness, model-loading, generation-quality or production-readiness PASS. The accepted absence of a publisher-signed wheel digest/attestation remains unchanged.

## Termination: controller failure versus independent observations

Cleanup did stop the App. Its own status evidence shows the registered probe at zero runners/inputs and no Servers. The subsequent stats lookup for the temporary builder raised:

```text
NotFoundError: No Function with ID 'fu-XjhKh5KITvvnGmMTTye83j' found
```

The sealed guard correctly failed closed: `execution=COMPLETED`, `cleanup=UNCONFIRMED`, `resource=UNKNOWN`, `outputs=NOT_RETRIEVED`. It did not issue a ready receipt. This limitation was exposed by real provider lifecycle behavior and must be reviewed before any later stage; no locked code was changed to bypass it.

Independent read-only checks at **14:09:57** and **14:11:24 UTC** show **APP_STATE_STOPPED**, an empty App TaskList, zero probe runners/inputs (protobuf default zeros), and environment `main` at **0 containers / 0 GPUs**. These support that no compute remains active at observation time. They do not retroactively satisfy the sealed per-builder stats requirement or prove a missing Function's individual counters.

## Actual reported charges and reconciliation limits

At the final read-only observation, the provider's App-scoped hourly cost row reported:

| Resource | USD |
| --- | ---: |
| CPU | 0.00519422 |
| Memory | 0.00339763 |
| Network egress | 0.00050141 |
| Provider total | **0.00909327** |

The $0.00000001 difference between the resource sum and total is retained as returned. A workspace-wide query of the same execution hour returned only this App row. This is **current provider-reported App cost**, not an invoice-settled complete attempt total.

The monthly workspace summary separately returned Ephemeral Apps **$0.01192801**, network egress **$0.00054340**, other gross categories zero: combined gross breakdown **$0.01247141**. This includes prior workspace activity and is not an isolated Stage 1 cost. It must not be added to the App cost. The workspace gross breakdown changed from $0.01197827 to $0.01192801 for Ephemeral Apps between checks, while the App row stayed unchanged. The prior retained report also contains earlier activity. Exact preparation/bootstrap overhead attribution therefore remains **UNRECONCILED**.

Workspace billed amount: **$0.00000000**. Returned adjustments include Credits **−$0.01000000** and Network Egress Allowance **−$0.00054340**. The separate `metered_cost` field is **$0.01054340**; it is recorded as returned, not substituted for the sum of gross categories. Provider aggregate fields and App attribution are not assumed additive or settled. Current observed usage is well below the authorized $1 ceiling; no absolute invoice ceiling is claimed. A precise isolated final gross charge and invoice settlement remain unavailable in this evidence. No unused budget authorizes another attempt.

## Preservation and boundaries

All **467 pre-existing files** were hashed before execution and checked afterwards. The **only changed existing file** is the explicitly authorized `plans/image.authorization.local.json`. No pre-existing file is missing. Production implementation/database, model/runtime locks, original plans, accepted candidates, previous authorizations and compilation artifacts remain unchanged. New local files are execution claims/results and verification evidence, plus this report. See the preservation and new-file inventories.

Zero GPU allocations/execution, zero model-weight downloads, zero video generation, zero production promotion, no automatic retries and no later-stage execution. CUDA-enabled software wheels and pinned source code were installed on CPU as the authorized image preparation; these are not model weights. The CPU image and scoped replay metadata remain stored; no persistent compute deployment was created.

## Decisions and stop

- CPU image construction and complete CPU runtime import gate: **PASS**.
- Automatic sealed-controller verification/ready-receipt gate: **FAIL**.
- Independent observed active-resource shutdown: **PASS within the reported snapshot scope**, with individual builder stats unavailable.
- Observed budget usage below $1 / currently billed paid charges $0: **PASS at observation time**; exact complete attempt attribution/final billing: **UNRECONCILED**.
- Overall Stage 1 contract / progression: **FAIL; stop**. The authorization is consumed. No retry, subsequent-stage use of the image, or controller change was initiated.

Evidence: [raw controller results](../migration/longcat_stage1_revision/preflight/longcat_cost/outputs/dc0fba0933455c45c9303b2286f3d44f2f01a4147c905e78b915d3d3856b2a8b/result.json), [CPU probe result](../migration/longcat_stage1_revision/preflight/longcat_cost/outputs/dc0fba0933455c45c9303b2286f3d44f2f01a4147c905e78b915d3d3856b2a8b/remote-result.json), [execution log](../migration/longcat_stage1_revision/evidence/stage1-live-20261215T140159Z/execution.log), [post-execution provider evidence](../migration/longcat_stage1_revision/evidence/stage1-live-20261215T140159Z/post-execution-141124.json), [all hourly billing rows](../migration/longcat_stage1_revision/evidence/stage1-live-20261215T140159Z/billing-all-rows.json), [assessment](../migration/longcat_stage1_revision/evidence/stage1-live-20261215T140159Z/execution-assessment.json), [preservation](../migration/longcat_stage1_revision/evidence/stage1-live-20261215T140159Z/preservation-after.json).
