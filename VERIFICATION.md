# Step 2.1 verification and decision gate

**Decision: PASS — Step 2.1 implementation verification.**

Final run on 13 December 2026: **69 CPU-only tests passed in 107.114 seconds** (37 Step 2 tests + 32 new regressions), exit code `0`. The complete Step 2.1 CLI reuse cycle and original Step 2 CLI demo both passed, exit code `0`. All five independent findings were reproduced before implementation edits and are covered by passing regressions. No required test remains failing. Step 3 was not started.

**Production readiness and creative quality remain unverified.** Fixtures are isolated synthetic declarations and opaque test bytes, not approved production media. These tests do not validate facial consistency, motion realism, identity correctness, lip synchronization or generation quality. Only the operator can approve actual creative quality.

The production library is **empty and unchanged**: zero records, zero managed binaries, identical file SHA-256/size/last-write time and directory inventory. Verification opened SQLite in immutable read-only mode, without initializing the application against production. [Actual production comparison](docs/step21-production-unchanged.txt).

## Verified baseline and before-fix evidence

Working directory and Git root were checked before edits: `C:\Users\ctrld\OneDrive\Documents\AI-Video-System`. The repository still contained the uncommitted Step 2 implementation; no unrelated files or old experiments were imported. No Git commit was requested or created.

The original source was saved under `test-output/step2-baseline/` before implementation edits. Its `production_memory/store.py` SHA-256 is:

```text
ae0033741757741a67cb1109b52f633dd142cff44a2fcce67510b172cd1e9a43
```

The 37 original tests passed before changes in 10.705 seconds: [baseline test transcript](docs/step21-baseline-tests.txt). The five findings were then reproduced against that original code with disposable fixtures: [before-fix transcript](docs/step21-before-fix.txt). Running the same reproducer against the saved snapshot after the fixes reproduced the same five findings and source hash: [reproduction recheck](docs/step21-reproduction-recheck.txt). All findings reproduced; no speculative fix was required.

| Finding | Exact before-fix observation | Resolution and passing evidence |
| --- | --- | --- |
| 1. Scene IDs cannot be captured | Import using `recipe.reference_ids=[scene_id]` rejected with `Expected reference`. Arbitrary extra recipe keys did not provide typed validation or dependency capture. | `recipe.references_used` supports explicit `type: scene`, stored roles, association, description and checksum snapshots. `test_typed_scene_motion_voice_identity_capture_preserves_exact_submission`; `test_starting_and_ending_frame_role_capture`. |
| 2. Motion IDs cannot be captured | Import using `recipe.reference_ids=[approved_motion_id]` rejected with `Expected reference`. | Typed motion use preserves segment bounds, source generation/recipe, contexts and checksum, without inheriting approval. Typed-capture and boundary-validation tests pass. |
| 3. Prepared-shot lineage unavailable | Top-level `prepared_shot_id` rejected with `Unsupported fields: ['prepared_shot_id']`. | Embedded immutable lineage links the shot ID/fingerprint/algorithm, planned inputs and parent recipe to actual capture and declared differences; atomic with recipe/output records. Full CLI cycle, restart and interruption tests pass. |
| 4. Distinct creative instructions collapse | Prepared shots with `Say /hello` and `Say /goodbye` produced identical fingerprints. Recursive timestamp-key removal also treated opaque parameters as metadata. | New fingerprint version 2 preserves creative strings and provider parameters, and excludes only structured non-semantic metadata/declarations. Creative dialogue/timestamp/settings/workflow tests pass; historical version 1 remains unchanged. |
| 5. Broken historical dependencies accepted for reuse | After deleting the historical face-reference binary, `approved('recipe')`, `_approved_record('recipe', id)` and `prepare_shot()` still succeeded. | Both retrieval paths and shot preparation use shared dependency/lineage validation. Tests delete/corrupt every input kind, output and lineage records and prove fail-closed reuse with audit access preserved. |

## Exact reproduction and verification commands

Windows PowerShell and existing Python **3.12.16**, standard library only. The Windows `python` alias was inaccessible; this existing interpreter worked without installation:

```powershell
Set-Location 'C:\Users\ctrld\OneDrive\Documents\AI-Video-System'
$Python = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1210-742-0_26.1210.742.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'

# Original-code reproductions; the saved baseline is intentionally Git ignored.
& $Python scripts/reproduce_step21.py --baseline test-output/step2-baseline

# All existing and new test methods, including the CLI cycle regression.
& $Python -m unittest discover -s tests -v

# Independently captured CLI demonstrations.
& $Python scripts/demo.py
& $Python scripts/reuse_cycle.py

# Read-only production comparison; does not invoke Library on production.
& $Python scripts/verify_production_unchanged.py
```

Before edits, the commands were `& $Python -m unittest tests.test_memory -v` and `& $Python scripts/reproduce_step21.py` against the then-current original source. The reproducer expects the old defects; use `--baseline` after applying the fixes. The saved baseline is available locally, and the implementation patch below also preserves the complete source changes needed to reconstruct the old file. Do not run the reproducer on production assets.

Optional isolated test groups:

```powershell
& $Python -m unittest tests.test_memory -v
& $Python -m unittest tests.test_step21 -v
```

Final transcripts were captured using PowerShell `2>&1 | Tee-Object -FilePath ...`, and each native exit code was checked. [All 69 test results](docs/step21-test-results.txt), [complete reuse-cycle results](docs/step21-reuse-cycle.txt), [original demo results](docs/step21-legacy-demo.txt). No networking, packages, GPU, downloads, APIs or real generation were used.

All 37 original test methods remain. The one legacy fingerprint normalization test now explicitly selects algorithm 1 for its original expectations and adds stronger version-2 assertions for semantic preservation and declared metadata/path handling. None of its original assertions were removed. The other 36 Step 2 test bodies are unchanged. This preserves backward compatibility without requiring the corrected default algorithm to repeat the original collision.

## Minimal implementation change

[Implementation diff](docs/step21-implementation.diff): **only `production_memory/store.py` changed in the implementation**, +236/-37 lines. The existing CLI dispatch already accepts JSON and needed no modification. There are no new dependencies, tables, migrations, services, model adapters or alternative storage architecture.

The changes add typed historical reference validation/snapshots, optional embedded prepared-shot lineage, reusable-recipe dependency validation, and fingerprint version 2. Append-only records, SQLite transactions, managed SHA-256 media, exact original submissions, UNKNOWN handling and explicit approval decisions are preserved.

New recipes use additive `capture_version: 2`; existing record `schema_version: 1` remains compatible. Old recipes' known ID-only fields are validated dynamically without writing back dependency snapshots. Unknown/opaque historical fields are retained, not retroactively interpreted as verified dependencies. New shot packages include `fingerprint_algorithm: 2`. Historical packages without that field mean version 1 and retain their exact stored fingerprint. There is no automatic rehash or repair of historical records.

A fixture generated with the saved original source, [step2-history.json](tests/fixtures/step2-history.json), retains this original fingerprint:

```text
11b427d4f79c68702948b05599afe26d2b83574915680a3833a145e74c6fe006
```

The historical compatibility test validates that value, links a new actual generation to the old shot, approves/retrieves its recipe, prepares a new version-2 shot and verifies every historical record remains unchanged across restart. This is synthetic audit data, never a production import.

## Required acceptance evidence

The original Step 2 acceptance map and original transcripts remain archived in [step2-verification.md](docs/step2-verification.md). Current operator instructions and all new field schemas/examples are in [README.md](README.md). Names below refer to `Step21Tests.test_...` in [tests/test_step21.py](tests/test_step21.py); all 32 methods passed.

| Group / required behavior | Passing tests |
| --- | --- |
| A. Scene, motion, identity, voice association and exact submitted information | `typed_scene_motion_voice_identity_capture_preserves_exact_submission`; `starting_and_ending_frame_role_capture` |
| A. Nonexistent IDs, invalid types/roles/segment bounds rejected | `nonexistent_reference_ids_rejected`; `invalid_reference_types_roles_and_boundaries_rejected` |
| A. Missing/corrupt input binaries rejected during capture | `missing_and_corrupted_reference_binaries_block_capture` |
| A. Historical use and full-output approval do not approve inputs | `historical_capture_and_output_approval_do_not_approve_inputs`; `current_approval_of_selected_references_checked_independently` |
| B. Complete ten-transition reuse cycle through actual CLI | `complete_reuse_cycle_through_actual_cli`; standalone CLI transcript linked above |
| B. Planned versus actual inputs, original prompt/settings, declared deviations; no inheritance of unknown actuals | `lineage_captures_plan_actuals_deviations_without_inheritance`; full CLI cycle |
| B. Explicit identity/revision association; no incompatible identity substitution | `linked_generation_requires_matching_character_and_revision`; `linked_generation_rejects_incompatible_actual_identity_reference` |
| B. Standalone generation import preserved and initially unreviewed | `standalone_import_still_supported_and_unknowns_remain_unknown`; original no-auto-approval tests |
| C. Identical effective inputs/dictionary order/operational metadata | `dictionary_order_and_operational_metadata_do_not_change_fingerprint`; original `identical_effective_inputs_have_identical_fingerprints` and redundant-override test |
| C. Dialogue and distinct path-like creative instructions affect hash | `dialogue_and_path_like_creative_instructions_change_fingerprint` |
| C. Creative timestamps, prompt, scene/motion/outfit text, settings and workflow parameters remain semantic | `creative_timestamps_settings_and_workflow_remain_semantic` |
| C. Actual generation parameters affect next-shot fingerprint | `actual_recipe_parameters_impact_next_shot_fingerprint`; full CLI cycle preserves the actual prompt/parameters in its next parent |
| C. External assets explicitly unresolved; registered inputs use stable IDs/checksums | `unresolved_external_assets_remain_explicit_and_unverified`; `registered_references_use_stable_ids_and_checksums_without_source_paths` |
| C. Historical fingerprints unchanged, version compatibility | `historical_v1_fingerprints_and_records_are_not_rewritten`; strengthened original legacy-normalization test |
| D. Intact approved recipes remain retrievable | `intact_approved_recipe_dependencies_are_retrievable` |
| D. Missing/corrupt historical reference binaries prevent every reuse path | `missing_and_corrupted_historical_inputs_prevent_all_recipe_reuse` |
| D. Missing/corrupt output prevents reuse; audit survives | `missing_and_corrupted_output_prevent_recipe_reuse_but_audit_survives` |
| D. Missing reference records and broken lineage prevent reuse | `missing_historical_reference_record_blocks_reuse`; `missing_prepared_shot_record_blocks_reuse`; `corrupt_prepared_shot_record_blocks_reuse`; `missing_lineage_parent_recipe_blocks_reuse` |
| D. Legacy known references validated without rewriting records | `legacy_id_only_recipe_references_checked_without_backfilling_history` |
| D. Repair/rejected recipes excluded; history retained | `repair_and_rejected_recipes_remain_excluded`; original review-history tests |
| D. Current selected-asset approval/integrity checked independently of parent dependencies | `current_approval_of_selected_references_checked_independently`; `selected_asset_integrity_checked_even_when_not_a_parent_dependency` |
| E. Complete lineage persists across application restart | `complete_lineage_survives_restart`; separate CLI process for every cycle transition |
| E. Interrupted recipe/generation/lineage publication rolls back | `interrupted_linked_import_rolls_back_recipe_generation_and_lineage` |
| E. Abrupt process death produces no new records or false approval | `abrupt_exit_during_linked_import_leaves_no_new_records_or_approval`; original approval-interruption tests |

The full CLI cycle registers a character, imports and explicitly approves identity/voice references and a scene, captures and explicitly approves a first generation, independently approves a motion segment, and prepares a shot with new outfit/location/dialogue. It then imports a new synthetic output linked to that shot with actual reference use/settings and declared deviations, proves UNREVIEWED status, explicitly reviews it, and prepares another shot from the newly approved recipe. It proves the planned voice was not assumed used and the planned seed was not inherited. Stable lineage and original identity/recipe/shot preservation are asserted across separate executions.

## Production and historical preservation

[Before manifest](docs/step21-production-baseline.json) and [final read-only comparison](docs/step21-production-unchanged.txt) match exactly. The empty database remains 16,384 bytes with SHA-256:

```text
d02af1c627d20961d0453940aaac722a8b31c4c977215e088e4864daaedd1e1f
```

No production media or records were added, edited or removed. The file's last-write time and directory inventory are also unchanged. All synthetic assets/approvals live in disposable temporary libraries; the retained history JSON is clearly labeled as a synthetic test fixture. The production directory was not opened through the application during Step 2.1. OneDrive settings were not touched. Git ignore does not control OneDrive synchronization.

## Delivered paths

| Path | Purpose |
| --- | --- |
| `production_memory/store.py` | Only changed implementation file: capture, lineage, fingerprint and reuse integrity |
| `production_memory/__main__.py` | Existing CLI retained unchanged |
| `tests/test_memory.py` | All 37 original methods retained; legacy fingerprint test explicitly versioned/strengthened |
| `tests/test_step21.py` | 32 targeted regressions |
| `tests/fixtures/step2-history.json` | Original-code synthetic version-1 history fixture |
| `scripts/reproduce_step21.py` | Exact five-finding reproducer |
| `scripts/reuse_cycle.py` | Actual CLI complete reuse cycle |
| `scripts/verify_production_unchanged.py` | Read-only production comparison |
| `scripts/demo.py`, `tests/support.py` | Original demo/fixtures unchanged |
| `README.md`, `VERIFICATION.md` | Updated operator guide and acceptance evidence |
| `docs/step21-*.txt`, `docs/step21-production-baseline.json`, `docs/step21-implementation.diff` | Actual evidence and minimal source diff |
| `test-output/step2-baseline/` | Local original source snapshot, Git ignored; contains no production library |

## Remaining limitations and blockers

No implementation blocker remains for Step 2.1. The existing bundled interpreter avoids the inaccessible Windows alias. No authentication, dashboard, cloud infrastructure, new dependencies or model integration was added.

Creative quality, actual media duration/type, reference correctness, cost and manual approval evidence remain operator declarations. No decoder, face/motion analysis, scoring or compatibility verification runs. Unknown generation fields remain UNKNOWN. Prepared packages remain PREPARED with UNVERIFIED model compatibility.

Fingerprints are recorded-input hashes, not proof of visual quality or completeness. Version-1 historical collisions remain historical; comparisons must use the recorded algorithm version. Explicit unresolved external paths use unresolved markers and cannot prove file/input identity. Opaque provider settings are not interpreted as model capabilities; path-like file fields are conservatively flagged while their exact text remains semantic. Operators must explicitly register dependencies and distinguish real creative parameters from non-semantic metadata. Do not put creative instructions in the logging-only `operational_metadata` container.

Historical recipe/shot integrity includes recorded planned lineage dependencies, even those not actually used. Historical approvals are not inherited or required to remain current for audit lineage; only the root recipe must currently be approved, and every explicitly selected reusable input needs its own current approval. Missing dependencies fail closed rather than being replaced or repaired. Raw `get`/`list` preserves audit access. The general `check` command verifies database/payload/binary integrity; reusable-recipe retrieval additionally validates relationships and lineage.

Approvals for references/scenes/motion remain append-only without a revocation command, as in Step 2. Database hashes/triggers are accidental-corruption safeguards, not protection against malicious coordinated rewriting, hardware failure or OneDrive conflicts. Interrupted binary publication may leave an unreferenced file; it cannot grant approval. Large-library performance and simultaneous multi-machine use are outside scope. Back up the whole closed library together.

Step 2.1 is complete. Step 3 has not begun.
