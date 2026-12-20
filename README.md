# Step 2.1: character and production memory with complete reuse lineage

A local, model-independent library for manually registered assets, exact generation recipes, human review, and derived shot packages. Python standard library only. Nothing here generates media, analyzes faces or motion, scores quality, or verifies model capabilities.

The reuse cycle is complete: approved inputs → prepared shot → manual external generation → actual recipe/reference capture linked to the shot → explicit human review → next prepared shot. Planned inputs and actual inputs are recorded separately.

**Human approval is the only creative authority.** A successful import or checksum check never constitutes visual approval. Recipes with unknown parameters may be explicitly approved; those unknowns remain recorded. An approved recipe is a starting point, not a promise of future quality.

## Run and verify

Use Python 3.10 or newer from this project root. No installation or package download is required.

```powershell
Set-Location 'C:\Users\ctrld\OneDrive\Documents\AI-Video-System'
python -m unittest discover -s tests -v
python scripts/demo.py
python scripts/reuse_cycle.py
python -m production_memory --help
```

On the machine used for verification, the Windows `python` alias was inaccessible. This bundled interpreter worked; substitute its path for `python` if needed:

```powershell
$Python = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1210-742-0_26.1210.742.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'
& $Python -m unittest discover -s tests -v
& $Python scripts/demo.py
& $Python scripts/reuse_cycle.py
```

The demo executes the complete workflow through separate CLI processes using disposable synthetic fixtures in the operating system's temporary directory. Its fixture video is deliberately an opaque test payload, not generated video. Test approvals are assertions within isolated tests, never production approvals. Temporary libraries are removed afterward. Neither command accesses the default production library.

Actual Step 2.1 results, before-fix reproductions, implementation diff and acceptance evidence: [VERIFICATION.md](VERIFICATION.md). The original [Step 2 test results](docs/test-results.txt) and [demo results](docs/demo-results.txt) remain archived unchanged.

## Storage and record rules

The library is created lazily on the first CLI operation. The supplied production library contains no records or media. Default storage, relative to the working directory:

```text
library/
  memory.sqlite3                 # append-only identities, references, scenes,
                                 # generations, recipes, reviews, approvals,
                                 # motion segments, issue definitions, shots
  blobs/sha256/<first-two>/<hash> # unaltered media bytes, deduplicated by SHA-256
```

Select another local directory using `--library PATH` **before** the subcommand. Use the same directory across executions. Binary filenames are checksums; record IDs are independent stable identifiers. Original filenames are retained as metadata. `asset-path` resolves a record's media after verifying its checksum; open that file in your own viewer/player. The CLI does not assess or play media.

Every saved record has a schema version and ID. SQLite transactions, full synchronous writes, and append-only SQL triggers protect record publication and history. Generation and recipe creation commit together. Each review/approval is a separate atomic insertion. Binaries are copied to a temporary file, flushed, hashed, and atomically renamed on the same filesystem under a writer lock. Existing binaries are verified rather than replaced. An interruption can leave an unreferenced binary or temporary file, but cannot make it approved. There is no automatic cleanup of orphaned files.

Step 2.1 uses the same database and binary layout. New recipes add `capture_version: 2` and typed reference dependency snapshots. A linked generation embeds its lineage in that generation record; generation, recipe and lineage commit in one transaction. No existing records or fingerprints are migrated or rewritten.

References, scenes, generations and motion records start with `initial_status: UNREVIEWED`. That immutable field describes import time. Current reference/scene/motion approval is the presence of a separate `approval` record. `approved` returns these with `approval_status: APPROVED`; recipe retrieval uses the latest generation review and returns `approval_status: APPROVED_RECIPE`. `show-generation` returns current status and the entire review history. Raw `get` and `list` are audit access and may include unapproved records; use `approved` for reusable selections.

`check` verifies SQLite integrity, record payload hashes, and referenced binary hashes. Approved retrieval, approval, generation viewing, and shot preparation verify relevant binaries and fail closed on corruption. Audit `get`/`list` do not assert that media is reusable. A checksum proves byte integrity, not facial consistency or quality. Files removed from their original import locations do not affect managed copies.

Reusable recipes require their source generation's latest review to be `APPROVED_RECIPE`, an intact output, intact known historical reference records/binaries, and valid lineage. Dependency checks follow associated source recipes, repair links and originating shot/parent records; they check integrity without inheriting approvals. Missing planned lineage dependencies also block normal reuse, even if the operator did not use them in the actual generation. Historical audit access through `get`/`list` remains available. Approved retrieval fails with an error rather than silently returning a broken recipe or replacing its assets. Preparing a shot additionally checks the current approval and integrity of every selected reusable asset independently.

Git ignores the library, operator input, media, weights, credentials and caches. Keep all private JSON submissions and exports inside ignored `operator-input/`, `private/` or `exports/` directories; do not place private assets beside source code. **Git ignore has no effect on OneDrive synchronization.** This implementation does not change OneDrive settings. Avoid simultaneous edits from different OneDrive machines. With all library processes closed, back up the entire library directory together; restore it together. This is a single-operator local library, without authentication, encryption, multi-user control or sync conflict resolution.

## CLI input and commands

Mutation commands accept `--data path.json` or `--data -` for a JSON object on standard input. Use UTF-8; a BOM in a JSON file is accepted. Duplicate JSON keys, non-finite numbers and unsupported top-level fields are rejected. Output is JSON; errors go to stderr. Exit codes: `0` success, `1` failed integrity check, `2` invalid input or unavailable data. Do not infer creative approval from exit code zero.

| Command | Input / purpose |
| --- | --- |
| `register-character` | `name`, permanent `identity`, explicit `approval`; returns character and revision |
| `revise-identity` | `character_id`, `parent_revision`, complete new `identity`, `approval` |
| `import-reference` | `file`, `media_type`, `scope`, `roles`, optional association, description, angle, framing |
| `approve-reference` | `id`, `approval` |
| `import-scene` | `file`, character/revision, location, outfit, camera framing, description, optional `recipe_id` |
| `approve-scene` | `id`, `approval` |
| `import-generation` | `file`, `media_type`, optional character/revision, `recipe`, `shot_attributes`, `repair_of`, optional `prepared_shot_id`, `declared_differences`, `operational_metadata`, `external_asset_paths` |
| `review-generation` | `generation_id`, one of the three decisions, `approval`, optional issues and feedback |
| `import-motion` | `generation_id`, segment boundaries, description, optional character/camera contexts |
| `approve-motion` | motion `id`, `approval` (independent of generation review) |
| `register-issue` | new unique `code`, `category`, `label` |
| `prepare-shot` | explicit association, selections, recipe, changes, capabilities, unresolved requirements |
| `get ID` | retrieve any immutable record |
| `show-generation ID` | output, exact recipe, current status, review history, verified managed file |
| `asset-path ID` | verified managed file for reference, scene, generation or motion |
| `list KIND` | raw records, including unapproved records |
| `approved KIND` | approved `reference`, `scene`, `recipe` or `motion` |
| `issues` | full issue catalog, including custom extensions |
| `check` | integrity report; never a quality assessment |

`list` kinds: `character`, `identity`, `reference`, `scene`, `generation`, `recipe`, `review`, `motion`, `approval`, `shot`, `issue_type`.

Approved filters: `--character-id ID`, `--identity-revision ID`, `--role ROLE`. Filters retrieve exact operator associations; they do not establish compatibility. `get` retrieves any historical identity revision by its ID. Never select a revision implicitly by name or “latest”.

## Manual operator workflow

These examples are instructions for an operator with actual assets. Replace file paths, identity descriptions and approval evidence with information you have personally verified. Do not run approval examples as a substitute for inspecting the assets. No example files are imported automatically.

For convenient PowerShell JSON input, define this function once. Use `python` or the verified interpreter path above:

```powershell
$Python = 'python' # Or the full path above.
$Library = Join-Path $PWD 'library'
function pm {
    param([string]$Command, [hashtable]$Data)
    $result = ($Data | ConvertTo-Json -Depth 100) |
        & $Python -m production_memory --library $Library $Command --data -
    if ($LASTEXITCODE -ne 0) { throw "Memory command failed: $Command" }
    $result | ConvertFrom-Json
}
# Fill these explicitly after your manual inspection.
$Approval = @{operator='YOUR NAME'; evidence='YOUR actual inspection notes / approval evidence'}
```

Register the approved identity attributes. Missing attributes become `UNKNOWN`. Identity keys are limited to `facial_characteristics`, `skin_characteristics`, `body_proportions`, `hair_characteristics`; values are operator-supplied text or JSON. Do not put outfit, expression or other shot changes into identity data.

```powershell
$registration = pm 'register-character' @{
    name='Character name'
    identity=@{facial_characteristics='YOUR approved description';
               skin_characteristics='UNKNOWN'; body_proportions='UNKNOWN'}
    approval=$Approval
}
$CharacterId = $registration.character.id
$RevisionId = $registration.identity.id

$face = pm 'import-reference' @{
    file='C:\YOUR-ASSETS\approved-face.png'; media_type='image'; scope='identity'
    character_id=$CharacterId; identity_revision=$RevisionId
    roles=@('facial_identity','skin_appearance'); angle='front'; framing='close-up'
    description='YOUR description'
}
& $Python -m production_memory --library $Library asset-path $face.id
# Inspect the media yourself, then explicitly approve:
pm 'approve-reference' @{id=$face.id; approval=$Approval}

$body = pm 'import-reference' @{
    file='C:\YOUR-ASSETS\approved-body.png'; media_type='image'; scope='identity'
    character_id=$CharacterId; identity_revision=$RevisionId
    roles=@('body_proportions'); angle='front'; framing='full-body'
}
pm 'approve-reference' @{id=$body.id; approval=$Approval}
```

Import and independently approve optional voice references using `media_type='audio'` (or `'video'`), `scope='identity'`, `roles=@('voice')` and the same association. If unavailable, omit the selection; do not substitute another voice. References may have multiple assigned roles. Supported roles:

```text
facial_identity  body_proportions  skin_appearance  hair  outfit
environment  scene_composition  motion  voice  starting_frame  ending_frame
```

Identity roles (`facial_identity`, `body_proportions`, `skin_appearance`, `hair`) require identity scope and the exact character/revision association. Identity scope can also hold voice references. Other roles use scene scope, with optional character association. Image roles use image media, motion uses video, and voice uses audio/video. These are storage classifications, not assertions about any model. To use the same binary in identity and scene contexts, explicitly register separate reference records; storage deduplicates the bytes.

Import a manually generated output with its exact submitted prompt/settings. Never copy settings from earlier experiments or guess missing values. All documented recipe fields absent or supplied as JSON `null` become the literal string `UNKNOWN`; this normalization also applies inside settings. The original input JSON object, including original `null` values and original prompt whitespace, remains unchanged under `recipe.original_submission`. JSON formatting itself is not preserved as a source document. Extra recipe fields are retained for external tools without interpreting them.

```powershell
$generation = pm 'import-generation' @{
    file='C:\YOUR-ASSETS\manual-output.mp4'; media_type='video'
    character_id=$CharacterId; identity_revision=$RevisionId
    recipe=@{
        original_prompt='YOUR EXACT ORIGINAL PROMPT, verbatim'
        model_identifier='UNKNOWN'; model_version='UNKNOWN'; provider='UNKNOWN'; seed='UNKNOWN'
        duration_seconds='UNKNOWN'; resolution='UNKNOWN'; frame_rate='UNKNOWN'
        reference_ids=@($face.id,$body.id)
        audio_reference_ids='UNKNOWN'; voice_reference_ids='UNKNOWN'
        settings='UNKNOWN'; workflow_configuration='UNKNOWN'; actual_cost='UNKNOWN'
    }
    shot_attributes=@{outfit='YOUR recorded outfit'; location='YOUR recorded location'}
}
& $Python -m production_memory --library $Library show-generation $generation.id
```

When known, `resolution` can be `{width: 1280, height: 720}`, `settings` and `workflow_configuration` may contain the original JSON objects, and `actual_cost` may be `{amount: ..., currency: ...}`. Store the operator's exact information; these objects are not executed or interpreted. Paste original workflow content, rather than relying on a path to a file that might disappear. Duration and frame rate must be finite positive numbers or `UNKNOWN`. Source duration is operator-declared, never inferred by media analysis. Reference IDs must already exist but need not be approved to document a past attempt; recording their use never approves them.

### Capture actual typed references

Use `recipe.references_used` to capture the references **actually used** by the external generation tool:

```json
{
  "references_used": [
    {"type": "reference", "id": "reference_YOUR_ID", "roles": ["facial_identity"]},
    {"type": "scene", "id": "scene_YOUR_ID", "roles": ["starting_frame"]},
    {"type": "motion", "id": "motion_YOUR_ID", "roles": ["motion"], "start_seconds": 1, "end_seconds": 3},
    {"type": "reference", "id": "reference_YOUR_VOICE_ID", "roles": ["voice"]}
  ]
}
```

Allowed types are `reference`, `scene`, `motion`. Roles must be explicitly assigned to the referenced record. A scene supports its stored `scene_composition` and `starting_frame` roles; ending frames use separately registered references with role `ending_frame`. Motion type supports role `motion`; its registered segment bounds are always captured. If bounds are submitted, they must match the registered segment exactly; a different segment requires another explicitly registered motion record. Missing IDs, wrong types/roles or missing/corrupted binaries reject the import. Reference associations, descriptions, roles and checksums are snapshotted under `recipe.reference_dependencies`.

Unapproved inputs may be captured to document history. Approving the generated output never approves those inputs or motion segments. Reuse still requires explicit input approvals. The legacy `reference_ids`, `audio_reference_ids` and `voice_reference_ids` remain supported as reference-record IDs only. Legacy generic/audio ID lists do not establish which assigned roles were used; dependency snapshots retain `roles: UNKNOWN`. Typed references record the selected roles explicitly. The original submitted object is retained exactly in `original_submission`; no planned reference list is filled in for missing actual data.

Keep unresolved, unregistered file dependencies in the top-level `external_asset_paths` list. These are explicit operator declarations, not an instruction to read or import those files. To resolve one, explicitly register it and use its typed ID/roles on a subsequent record. Do not alter historical recipes. Put only verified non-semantic logging/import information in the top-level `operational_metadata` object. Output-affecting settings and workflow configuration belong in `recipe`, where their contents remain semantic, including keys named `timestamp` or `created_at`.

Only these three generation review decisions are accepted:

```powershell
# After manual inspection, select exactly one decision:
pm 'review-generation' @{
    generation_id=$generation.id; decision='APPROVED_RECIPE'; approval=$Approval
    feedback='YOUR observations'; issues=@()
}
```

`APPROVED_RECIPE` enables reuse of the exact recorded recipe. `REPAIR_CANDIDATE` preserves the output/recipe/issues for repair. `REJECTED_RECIPE` preserves the failed output/recipe/feedback. Both repair and rejection exclude the recipe from normal approved retrieval. A later explicit review appends history and changes the current decision; it never overwrites the original generation, recipe or earlier reviews. Numerical rating fields are rejected.

Example repair review (use it only if that is your actual decision):

```powershell
pm 'review-generation' @{
    generation_id=$generation.id; decision='REPAIR_CANDIDATE'; approval=$Approval
    feedback='YOUR written feedback'
    issues=@(
        @{code='EYES.eye_glitches'; description='Eye distortion'; start_seconds=4.2; end_seconds=4.5},
        @{code='HANDS.finger_distortion'},
        @{code='OTHER.custom'; description='YOUR custom issue description'}
    )
}
$repaired = pm 'import-generation' @{
    file='C:\YOUR-ASSETS\repaired.mp4'; media_type='video'
    character_id=$CharacterId; identity_revision=$RevisionId
    repair_of=$generation.id; recipe=@{original_prompt='EXACT prompt for repaired attempt'}
}
```

The repaired output starts unreviewed and gets its own recipe. Missing parameters remain `UNKNOWN`; nothing is silently inherited from the old attempt. Issues support multiple selections, optional descriptions and optional single timestamps (`start_seconds`) or ranges (`start_seconds`, `end_seconds`). Times are seconds, nonnegative, ordered and within declared source duration when known. `OTHER.custom` requires a description. The full built-in catalog covers every requested category and issue:

```powershell
& $Python -m production_memory --library $Library issues
pm 'register-issue' @{code='CUSTOM.your_issue'; category='CUSTOM'; label='Your issue label'}
```

Extensions add unique issue codes. Each review stores a snapshot of its issue labels, so later additions never rewrite historical feedback.

Import generated scene stills separately; approval of a related video does not approve a scene image. When the still's exact recipe is available, first `import-generation` with `media_type='image'` and its original recipe, then use that generation's `recipe_id` below. Otherwise retain `UNKNOWN`.

```powershell
$scene = pm 'import-scene' @{
    file='C:\YOUR-ASSETS\scene.png'; character_id=$CharacterId; identity_revision=$RevisionId
    location='YOUR location'; outfit='YOUR outfit'; camera_framing='YOUR angle and framing'
    description='YOUR scene description'; recipe_id='UNKNOWN'
}
pm 'approve-scene' @{id=$scene.id; approval=$Approval}
```

Approve a motion segment independently of the full-video decision:

```powershell
$motion = pm 'import-motion' @{
    generation_id=$generation.id; start_seconds=1.0; end_seconds=3.0
    description='YOUR movement description'; character_context='YOUR context'; camera_context='YOUR context'
}
# Inspect this exact segment before approving it.
pm 'approve-motion' @{id=$motion.id; approval=$Approval}
```

The source must be a video generation. Start must be nonnegative and end greater than start; end cannot exceed declared duration when known. Unknown duration stays unknown, so the operator must verify boundaries themselves. The segment stores the source ID, original video checksum and recipe ID; no clipping, motion analysis or transfer occurs. A segment of a repair/rejected source can be approved. Neither segment nor full-video approval grants the other approval.

Retrieve explicitly approved candidates, then select their IDs yourself:

```powershell
& $Python -m production_memory --library $Library approved reference --character-id $CharacterId --identity-revision $RevisionId
& $Python -m production_memory --library $Library approved reference --role voice
& $Python -m production_memory --library $Library approved scene
& $Python -m production_memory --library $Library approved recipe
& $Python -m production_memory --library $Library approved motion
```

Prepare a shot with an **approved** parent recipe. If you reviewed the example generation as repair/rejected, select a different approved recipe or explicitly review it again only after a genuine new manual decision. Shot changes cannot contain identity fields:

```powershell
$shot = pm 'prepare-shot' @{
    character_id=$CharacterId; identity_revision=$RevisionId
    recipe_id=$generation.recipe_id
    reference_selections=@(
        @{id=$face.id; roles=@('facial_identity','skin_appearance')},
        @{id=$body.id; roles=@('body_proportions')}
    )
    scene_selections=@(@{id=$scene.id; roles=@('scene_composition','starting_frame')})
    motion_ids=@($motion.id)
    changes=@{
        location='YOUR new location'; outfit='YOUR new outfit'; action='YOUR new movement'
        expression='YOUR expression'; camera_framing='YOUR angle and framing'
        dialogue='YOUR exact dialogue'; duration_seconds=5; lighting='YOUR lighting'
    }
    required_generation_capabilities=@('YOUR operator-declared capability requirements')
    unresolved_requirements=@('YOUR known unresolved requirement, if any')
}
$shot | ConvertTo-Json -Depth 100
& $Python -m production_memory --library $Library get $shot.id
```

Add approved voice reference selections to `reference_selections` with role `voice` when available. Selections must use explicitly assigned roles; unapproved, nonexistent or corrupt selected assets fail with an error and are never substituted. Identity references must match the exact selected revision. Other explicitly selected scene/motion character context differences are recorded as unresolved for the operator; this is not a model compatibility rule.

Shot attributes are `location`, `outfit`, `action`, `expression`, `camera_framing`, `dialogue`, `duration_seconds`, `lighting`. Action includes body movement; camera framing may describe both angle and framing. Unchanged shot attributes come from the parent recipe's separately recorded `shot_attributes`; prompt text is preserved exactly. New shot instructions are a structured overlay, not a rewritten prompt. `requested_changes` records the operator's overlay, including redundant changes.

The package includes schema version, exact character/revision and identity attributes, selected IDs/roles/checksums, source motion/recipe links, unchanged parent recipe parameters, effective instructions, operator-declared required capabilities, unresolved requirements, and SHA-256 input fingerprint. Without a recipe/reference/capability declaration, preparation can still record a `PREPARED` package with explicit missing requirements. Unknown identity, recipe and shot fields remain listed; recorded parent references not explicitly selected are flagged. No missing assets or settings are invented.

### Fingerprint algorithm and compatibility

New packages use `fingerprint_algorithm: 2`. SHA-256 hashes a versioned canonical UTF-8 JSON view containing selected IDs/roles/checksums and descriptions, immutable parent ID/recipe, effective instructions and requirements. Selection order, dictionary order and redundant overrides do not change effective fingerprints. New shot ID, record creation time, original filenames and source import locations are excluded.

Version 2 preserves creative text and opaque settings/workflow configuration exactly. Dialogue such as `Say /hello` and `Say /goodbye` hashes differently. A parameter named `timestamp`, `created_at` or `operational_metadata` inside provider settings remains semantic. Only the schema's top-level `operational_metadata` logging container is omitted; equivalent parent-recipe logging metadata is not included in shot inputs either. Do not put output-affecting instructions there.

Registered assets use stable IDs/checksums. Explicit `external_asset_paths` declarations are represented by unresolved markers in the hash view, with visible requirements and `fingerprint_status: UNRESOLVED_EXTERNAL_ASSETS`. They never establish verified input identity. Opaque settings whose file/path fields look like machine paths are retained in the hash and flagged for operator classification; they are never stripped automatically. All original content remains saved. Other packages say `fingerprint_status: RECORDED_INPUTS_ONLY`, which is not a completeness, compatibility or quality certification. Segment times and creative timing instructions remain semantic inputs.

Historical packages lacking `fingerprint_algorithm` are version 1. Their stored fingerprints and records are unchanged; the exact legacy algorithm is retained for historical validation only (`fingerprint_view(..., version=1)` in the Python API). New shots always use version 2. Hashes from different algorithm versions must not be compared as equivalent input identities. No historical collision is silently repaired or reinterpreted. A synthetic original-code history fixture exercises backward compatibility.

Prepared packages are snapshots, not continuing authorizations. A subsequent source recipe review can remove it from approved retrieval; preparing a new shot rechecks current approvals. Inspect approvals and integrity again before later real production integration. Packages only say `PREPARED` and `model_compatibility: UNVERIFIED`. There is no model execution, conditioning, prompt optimization or compatibility verification in Step 2.

### Complete the reuse cycle after manual external generation

Import a new output using the prepared shot ID, its **actual** prompt, settings and references, and your declared differences:

```powershell
$actual = pm 'import-generation' @{
    file='C:\YOUR-ASSETS\next-manual-output.mp4'; media_type='video'
    character_id=$CharacterId; identity_revision=$RevisionId
    prepared_shot_id=$shot.id
    declared_differences=@{dialogue='YOUR deviation, or explicitly record none'; voice='YOUR actual difference'}
    recipe=@{
        original_prompt='EXACT prompt actually submitted to the external tool'
        settings='UNKNOWN'; seed='UNKNOWN'; duration_seconds='UNKNOWN'
        references_used=@(
            @{type='reference'; id=$face.id; roles=@('facial_identity')},
            @{type='scene'; id=$scene.id; roles=@('starting_frame')},
            @{type='motion'; id=$motion.id; roles=@('motion')}
        )
    }
    shot_attributes=@{location='YOUR actual location'; outfit='YOUR actual outfit'; dialogue='YOUR actual line'}
    operational_metadata=@{captured_at='YOUR logging timestamp, if useful'}
    external_asset_paths=@()
}
& $Python -m production_memory --library $Library show-generation $actual.id
# Inspect the new output, then make your explicit decision:
pm 'review-generation' @{generation_id=$actual.id; decision='APPROVED_RECIPE'; approval=$Approval}
# Select inputs again explicitly for the next shot:
$nextShot = pm 'prepare-shot' @{
    character_id=$CharacterId; identity_revision=$RevisionId; recipe_id=$actual.recipe_id
    reference_selections=@(@{id=$face.id; roles=@('facial_identity')})
    scene_selections=@(@{id=$scene.id; roles=@('starting_frame')}); motion_ids=@($motion.id)
    changes=@{outfit='YOUR next outfit'; location='YOUR next location'; dialogue='YOUR next line'}
    required_generation_capabilities=@('YOUR explicit requirements')
}
```

The new generation begins UNREVIEWED. Its `lineage` stores the originating shot ID, recorded fingerprint/algorithm, planned character/revision, parent recipe, selected references/roles, scene/motion/voice associations, instructions and requirements. Actual parameters and actual reference dependencies remain in its new recipe. Omitted actual fields stay UNKNOWN; they are never copied from the plan. `declared_differences` remains UNKNOWN if omitted. Linked imports require an explicit matching character and identity revision; mismatched identity references are rejected. Historical capture validates the plan's integrity without assuming its old approvals are still current. Standalone imports without a prepared shot continue to work.

An intentional identity change always creates a new revision:

```powershell
$revision2 = pm 'revise-identity' @{
    character_id=$CharacterId; parent_revision=$RevisionId
    identity=@{facial_characteristics='YOUR complete newly approved identity description'}
    approval=$Approval
}
& $Python -m production_memory --library $Library get $RevisionId
```

New revisions are complete declarations: omitted fields become `UNKNOWN` rather than being inferred. Existing revisions and their approved references remain retrievable. New revisions require their own explicitly associated references and approvals. No historical identity or original recipe can be edited through the CLI.

## Implementation and limits

- [production_memory/store.py](production_memory/store.py): storage, validation, histories, retrieval, fingerprints and shot preparation.
- [production_memory/__main__.py](production_memory/__main__.py): operator CLI.
- [tests/test_memory.py](tests/test_memory.py), [tests/support.py](tests/support.py): reproducible isolated CPU tests.
- [scripts/demo.py](scripts/demo.py): complete workflow across separate CLI processes.
- [scripts/reuse_cycle.py](scripts/reuse_cycle.py): complete prepared-shot → actual generation → approved recipe → next-shot CLI cycle.
- [tests/test_step21.py](tests/test_step21.py): typed capture, lineage, fingerprint and dependency-integrity regressions.
- [scripts/reproduce_step21.py](scripts/reproduce_step21.py): five before-fix reproductions against the saved original source.
- [.gitignore](.gitignore): local production, credentials, media, weights and caches.

This step validates software behavior only. Media type, duration, identity attributes, costs and creative approval are operator assertions; no media decoding, face verification, motion realism or video quality validation is performed. Evidence is free-form local operator testimony, not authenticated proof. Reference/scene/motion approvals are append-only and do not currently have a revocation command; generation decisions do retain all later reviews. Storage checks detect accidental corruption, not a malicious user rewriting both the database and its checksums. Recovery from real hardware failure or OneDrive conflicts depends on an intact local backup. A very large library is outside this minimal implementation's performance scope.

No earlier experiments, prompts, settings, workflows, models, generated media or unapproved character references were imported. No GPU, API, downloads, cloud deployment or model adapters are used. Step 2.1 ends here; Step 3 has not begun.
