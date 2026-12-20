"""Targeted Step 2.1 regressions. Every library and binary is an isolated fixture."""

import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from production_memory import Library, MemoryError
from production_memory.store import canonical, fingerprint_view, shot_fingerprint, UNKNOWN
from tests.support import TEST_APPROVAL, character, fixtures, generation, reference, shot_input

PROJECT = Path(__file__).resolve().parents[1]


class Step21Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="step21-test-")
        self.root = Path(self.temp.name)
        self.files = fixtures(self.root / "fixtures")
        self.lib = Library(self.root / "library")
        self.assoc = character(self.lib)
        self.face = reference(self.lib, self.files, self.assoc, approved=False)
        self.voice = reference(self.lib, self.files, self.assoc, approved=False,
                               file=self.files["audio"], media_type="audio", roles=["voice"])
        scene_file = self.root / "scene.png"
        scene_file.write_bytes(Path(self.files["image"]).read_bytes() + b"-SCENE-FIXTURE")
        self.scene = self.lib.import_scene({**self.assoc, "file": str(scene_file),
                                           "description": "Scene at a /fork at timestamp 4.2"})
        self.source, _ = generation(self.lib, self.files, self.assoc)
        self.motion = self.lib.import_motion({"generation_id": self.source["id"], "start_seconds": 1,
                        "end_seconds": 3, "description": "Turn /left at timestamp 1.0",
                        "character_context": "synthetic", "camera_context": "static"})
        output = self.root / "actual-output.video"
        output.write_bytes(Path(self.files["video"]).read_bytes() + b"-ACTUAL-OUTPUT")
        self.output = str(output)

    def tearDown(self):
        self.lib.close()
        self.temp.cleanup()

    def uses(self):
        return [{"type": "reference", "id": self.face["id"], "roles": self.face["roles"]},
                {"type": "scene", "id": self.scene["id"], "roles": ["starting_frame"]},
                {"type": "motion", "id": self.motion["id"], "roles": ["motion"], "start_seconds": 1, "end_seconds": 3},
                {"type": "reference", "id": self.voice["id"], "roles": ["voice"]}]

    def capture(self, uses=None, approved=False, **overrides):
        data = {**self.assoc, "file": self.output, "media_type": "video",
                "recipe": {"original_prompt": "Exact prompt /literal at timestamp 4.2\n  ", "duration_seconds": 5,
                           "references_used": self.uses() if uses is None else uses,
                           "settings": {"timestamp": "creative cue", "seed": 19}}}
        data.update(overrides)
        gen = self.lib.import_generation(data)
        if approved:
            self.review(gen, "APPROVED_RECIPE")
        return gen, data

    def review(self, gen, decision):
        return self.lib.review_generation({"generation_id": gen["id"], "decision": decision, "approval": TEST_APPROVAL})

    def prepared(self):
        for kind, record in (("reference", self.face), ("reference", self.voice),
                             ("scene", self.scene), ("motion", self.motion)):
            getattr(self.lib, f"approve_{kind}")({"id": record["id"], "approval": TEST_APPROVAL})
        gen, _ = self.capture(approved=True)
        data = shot_input(self.assoc, self.face, gen)
        data["reference_selections"].append({"id": self.voice["id"], "roles": ["voice"]})
        data["scene_selections"] = [{"id": self.scene["id"], "roles": ["starting_frame"]}]
        data["motion_ids"] = [self.motion["id"]]
        return self.lib.prepare_shot(data), gen, data

    def test_typed_scene_motion_voice_identity_capture_preserves_exact_submission(self):
        gen, data = self.capture()
        recipe = self.lib.get(gen["recipe_id"])
        self.assertEqual(recipe["original_submission"], data)
        self.assertEqual(recipe["parameters"]["references_used"], data["recipe"]["references_used"])
        deps = recipe["reference_dependencies"]
        self.assertEqual({d["id"] for d in deps}, {self.face["id"], self.scene["id"], self.motion["id"], self.voice["id"]})
        for dep in deps:
            self.assertEqual(dep["character_id"], self.assoc["character_id"])
            self.assertEqual(dep["identity_revision"], self.assoc["identity_revision"])
            self.assertEqual(len(dep["asset"]["sha256"]), 64)
        motion = next(d for d in deps if d["type"] == "motion")
        self.assertEqual((motion["start_seconds"], motion["end_seconds"]), (1, 3))
        self.assertEqual(motion["generation_id"], self.source["id"])
        self.assertEqual(motion["recipe_id"], self.source["recipe_id"])
        self.assertEqual(self.lib.generation_status(gen["id"]), "UNREVIEWED")

    def test_starting_and_ending_frame_role_capture(self):
        ending = reference(self.lib, self.files, self.assoc, approved=False, scope="scene", roles=["ending_frame"])
        uses = [{"type": "reference", "id": ending["id"], "roles": ["ending_frame"]}, self.uses()[1]]
        gen, _ = self.capture(uses)
        self.assertEqual([d["roles"] for d in self.lib.get(gen["recipe_id"])["reference_dependencies"]],
                         [["ending_frame"], ["starting_frame"]])

    def test_nonexistent_reference_ids_rejected(self):
        for kind in ("reference", "scene", "motion"):
            with self.subTest(kind=kind), self.assertRaises(MemoryError):
                self.capture([{"type": kind, "id": "missing", "roles": ["voice"]}])

    def test_invalid_reference_types_roles_and_boundaries_rejected(self):
        invalid = [{"type": "video", "id": self.source["id"], "roles": ["motion"]},
                   {"type": "scene", "id": self.face["id"], "roles": ["starting_frame"]},
                   {"type": "scene", "id": self.scene["id"], "roles": ["voice"]},
                   {"type": "reference", "id": self.face["id"], "roles": []},
                   {"type": "reference", "id": self.face["id"], "roles": ["bogus"]},
                   {"type": "motion", "id": self.motion["id"], "roles": ["motion"], "start_seconds": 0},
                   {"type": "scene", "id": self.scene["id"], "roles": ["starting_frame"], "end_seconds": 2}]
        for selection in invalid:
            with self.subTest(selection=selection), self.assertRaises(MemoryError):
                self.capture([selection])

    def test_missing_and_corrupted_reference_binaries_block_capture(self):
        for record in (self.face, self.scene, self.motion, self.voice):
            path = self.lib.verify_blob(record["asset"])
            original = path.read_bytes()
            try:
                for mode in ("missing", "corrupt"):
                    if mode == "missing":
                        path.unlink()
                    else:
                        path.write_bytes(b"CORRUPTED-TEST-FIXTURE")
                    with self.subTest(record=record["id"], mode=mode), self.assertRaises(MemoryError):
                        self.capture()
                    path.write_bytes(original)
            finally:
                path.write_bytes(original)

    def test_historical_capture_and_output_approval_do_not_approve_inputs(self):
        gen, _ = self.capture(approved=True)
        self.assertIn(gen["recipe_id"], {r["id"] for r in self.lib.approved("recipe")})
        for kind in ("reference", "scene", "motion"):
            self.assertEqual(self.lib.approved(kind), [])
        self.assertEqual(self.lib.generation_status(self.source["id"]), "UNREVIEWED")
        data = shot_input(self.assoc, self.face, gen)
        with self.assertRaisesRegex(MemoryError, "Unapproved"):
            self.lib.prepare_shot(data)

    def test_lineage_captures_plan_actuals_deviations_without_inheritance(self):
        shot, parent, _ = self.prepared()
        original_shot, original_recipe = copy.deepcopy(shot), self.lib.get(parent["recipe_id"])
        differences = {"dialogue": "operator changed line", "voice": "planned voice omitted"}
        gen, data = self.capture(prepared_shot_id=shot["id"], declared_differences=differences,
                                 recipe={"original_prompt": "Actual /line", "references_used": [self.uses()[1]]})
        recipe = self.lib.get(gen["recipe_id"])
        self.assertEqual(recipe["original_submission"], data)
        self.assertEqual(recipe["parameters"]["settings"], UNKNOWN)
        self.assertEqual(recipe["parameters"]["seed"], UNKNOWN)
        self.assertEqual(recipe["parameters"]["voice_reference_ids"], UNKNOWN)
        self.assertEqual(len(recipe["reference_dependencies"]), 1)
        lineage = gen["lineage"]
        self.assertEqual(lineage["prepared_shot_id"], shot["id"])
        self.assertEqual(lineage["prepared_shot_fingerprint"], shot["input_fingerprint"])
        self.assertEqual(lineage["planned_inputs"]["parent_recipe_id"], parent["recipe_id"])
        self.assertEqual(lineage["operator_declared_differences"], differences)
        self.assertEqual(len(lineage["planned_inputs"]["selected_references"]), 3)
        self.assertEqual(len(lineage["planned_inputs"]["motion_references"]), 1)
        self.assertEqual(self.lib.get(shot["id"]), original_shot)
        self.assertEqual(self.lib.get(parent["recipe_id"]), original_recipe)
        self.assertEqual(self.lib.generation_status(gen["id"]), "UNREVIEWED")

    def test_linked_generation_requires_matching_character_and_revision(self):
        shot, _, _ = self.prepared()
        other = character(self.lib)
        for assoc in (other, {"character_id": UNKNOWN, "identity_revision": UNKNOWN}):
            with self.subTest(assoc=assoc), self.assertRaisesRegex(MemoryError, "mismatch"):
                self.capture(prepared_shot_id=shot["id"], **assoc)
        new = self.lib.revise_identity({"character_id": self.assoc["character_id"], "parent_revision": self.assoc["identity_revision"],
                                       "identity": {}, "approval": TEST_APPROVAL})
        with self.assertRaisesRegex(MemoryError, "mismatch"):
            self.capture(prepared_shot_id=shot["id"], identity_revision=new["id"])

    def test_linked_generation_rejects_incompatible_actual_identity_reference(self):
        shot, _, _ = self.prepared()
        other = character(self.lib)
        wrong = reference(self.lib, self.files, other, approved=False)
        with self.assertRaisesRegex(MemoryError, "Actual identity reference"):
            self.capture([{"type": "reference", "id": wrong["id"], "roles": wrong["roles"]}], prepared_shot_id=shot["id"])

    def test_standalone_import_still_supported_and_unknowns_remain_unknown(self):
        gen, _ = self.capture(recipe={})
        self.assertEqual(gen["lineage"], UNKNOWN)
        self.assertEqual(self.lib.get(gen["recipe_id"])["parameters"]["references_used"], UNKNOWN)
        self.assertEqual(self.lib.generation_status(gen["id"]), "UNREVIEWED")

    def test_complete_lineage_survives_restart(self):
        shot, _, _ = self.prepared()
        gen, _ = self.capture(prepared_shot_id=shot["id"], approved=True)
        recipe = self.lib.get(gen["recipe_id"])
        self.lib.close()
        self.lib = Library(self.root / "library")
        self.assertEqual(self.lib.get(gen["id"]), gen)
        self.assertEqual(self.lib.get(recipe["id"]), recipe)
        self.assertEqual(self.lib.get(shot["id"]), shot)
        self.assertEqual(self.lib._approved_record("recipe", recipe["id"]), recipe)

    def test_complete_reuse_cycle_through_actual_cli(self):
        result = subprocess.run([sys.executable, "scripts/reuse_cycle.py"], cwd=PROJECT,
                                text=True, encoding="utf-8", capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS: full reuse cycle through actual CLI", result.stdout)
        self.assertIn("production library never opened", result.stdout)

    def test_intact_approved_recipe_dependencies_are_retrievable(self):
        gen, _ = self.capture(approved=True)
        self.assertEqual(self.lib.approved("recipe")[0]["id"], gen["recipe_id"])
        self.assertEqual(self.lib._approved_record("recipe", gen["recipe_id"])["id"], gen["recipe_id"])

    def test_missing_and_corrupted_historical_inputs_prevent_all_recipe_reuse(self):
        gen, _ = self.capture(approved=True)
        before = self.lib.get(gen["recipe_id"])
        for record in (self.face, self.scene, self.motion, self.voice):
            path = self.lib.verify_blob(record["asset"])
            original = path.read_bytes()
            try:
                for mode in ("missing", "corrupt"):
                    path.unlink() if mode == "missing" else path.write_bytes(b"CORRUPTED")
                    with self.subTest(record=record["id"], mode=mode):
                        for operation in (lambda: self.lib.approved("recipe"),
                                          lambda: self.lib._approved_record("recipe", gen["recipe_id"]),
                                          lambda: self.lib.prepare_shot({**self.assoc, "recipe_id": gen["recipe_id"]})):
                            with self.assertRaises(MemoryError):
                                operation()
                        self.assertEqual(self.lib.get(gen["recipe_id"]), before)  # Audit access remains.
                        self.assertEqual(self.lib.get(gen["id"]), gen)
                    path.write_bytes(original)
            finally:
                path.write_bytes(original)

    def test_missing_and_corrupted_output_prevent_recipe_reuse_but_audit_survives(self):
        gen, _ = self.capture(approved=True)
        path = self.lib.verify_blob(gen["asset"])
        path.unlink()
        for mode in ("missing", "corrupt"):
            if mode == "corrupt":
                path.write_bytes(b"CORRUPTED")
            with self.subTest(mode=mode), self.assertRaises(MemoryError):
                self.lib.approved("recipe")
            self.assertEqual(self.lib.get(gen["id"]), gen)
            self.assertEqual(self.lib.get(gen["recipe_id"])["id"], gen["recipe_id"])

    def test_repair_and_rejected_recipes_remain_excluded(self):
        gen, _ = self.capture(approved=True)
        for decision in ("REPAIR_CANDIDATE", "REJECTED_RECIPE"):
            self.review(gen, decision)
            self.assertEqual(self.lib.approved("recipe"), [])
            with self.assertRaises(MemoryError):
                self.lib._approved_record("recipe", gen["recipe_id"])
        self.assertEqual(len(self.lib.retrieve_generation(gen["id"])["reviews"]), 3)

    def remove_record(self, identifier):
        # Simulate damaged storage only inside a disposable fixture database.
        with self.lib.db:
            self.lib.db.execute("DROP TRIGGER records_no_delete")
            self.lib.db.execute("DELETE FROM records WHERE id=?", (identifier,))

    def test_missing_historical_reference_record_blocks_reuse(self):
        gen, _ = self.capture(approved=True)
        self.remove_record(self.scene["id"])
        with self.assertRaisesRegex(MemoryError, "Unknown record"):
            self.lib.approved("recipe")
        self.assertEqual(self.lib.get(gen["id"]), gen)

    def test_legacy_id_only_recipe_references_checked_without_backfilling_history(self):
        params = copy.deepcopy(self.lib.get(self.source["recipe_id"])["parameters"])
        params.pop("references_used")
        params["reference_ids"] = [self.face["id"]]
        with self.lib.db:
            recipe = self.lib._new("recipe", {**self.assoc, "parameters": params,
                    "shot_attributes": {}, "source_generation_id": "generation_legacy_fixture",
                    "original_submission": {"note": "Synthetic historical ID-only capture"}})
            gen = self.lib._new("generation", {**self.assoc, "asset": self.source["asset"], "media_type": "video",
                    "recipe_id": recipe["id"], "repair_of": UNKNOWN, "initial_status": "UNREVIEWED"},
                    identifier="generation_legacy_fixture")
        self.review(gen, "APPROVED_RECIPE")
        count = self.lib.check()["record_count"]
        self.assertEqual(self.lib._approved_record("recipe", recipe["id"]), recipe)
        self.assertEqual(self.lib.check()["record_count"], count)
        self.lib.verify_blob(self.face["asset"]).unlink()
        with self.assertRaises(MemoryError):
            self.lib._approved_record("recipe", recipe["id"])
        self.assertEqual(self.lib.get(recipe["id"]), recipe)
        self.assertNotIn("reference_dependencies", self.lib.get(recipe["id"]))

    def test_selected_asset_integrity_checked_even_when_not_a_parent_dependency(self):
        gen, _ = self.capture([], approved=True)
        for kind, record, selection in (
            ("reference", self.face, {"reference_selections": [{"id": self.face["id"], "roles": self.face["roles"]}]}),
            ("scene", self.scene, {"scene_selections": [{"id": self.scene["id"], "roles": ["starting_frame"]}]}),
            ("motion", self.motion, {"motion_ids": [self.motion["id"]]})):
            getattr(self.lib, f"approve_{kind}")({"id": record["id"], "approval": TEST_APPROVAL})
            path = self.lib.verify_blob(record["asset"])
            original = path.read_bytes()
            try:
                path.write_bytes(b"CORRUPTED-SELECTED-INPUT")
                self.lib._approved_record("recipe", gen["recipe_id"])  # Parent is independently intact.
                with self.subTest(kind=kind), self.assertRaises(MemoryError):
                    self.lib.prepare_shot({**self.assoc, "recipe_id": gen["recipe_id"], **selection})
            finally:
                path.write_bytes(original)

    def test_missing_prepared_shot_record_blocks_reuse(self):
        shot, _, _ = self.prepared()
        gen, _ = self.capture(prepared_shot_id=shot["id"], approved=True)
        self.remove_record(shot["id"])
        with self.assertRaisesRegex(MemoryError, "Unknown record"):
            self.lib._approved_record("recipe", gen["recipe_id"])
        self.assertEqual(self.lib.get(gen["id"]), gen)

    def test_corrupt_prepared_shot_record_blocks_reuse(self):
        shot, _, _ = self.prepared()
        gen, _ = self.capture(prepared_shot_id=shot["id"], approved=True)
        with self.lib.db:
            self.lib.db.execute("DROP TRIGGER records_no_update")
            self.lib.db.execute("UPDATE records SET payload='{}' WHERE id=?", (shot["id"],))
        with self.assertRaisesRegex(MemoryError, "Corrupt record"):
            self.lib._approved_record("recipe", gen["recipe_id"])

    def test_missing_lineage_parent_recipe_blocks_reuse(self):
        shot, parent, _ = self.prepared()
        gen, _ = self.capture(prepared_shot_id=shot["id"], approved=True)
        self.remove_record(parent["recipe_id"])
        with self.assertRaisesRegex(MemoryError, "Unknown record"):
            self.lib._approved_record("recipe", gen["recipe_id"])
        self.assertEqual(self.lib.get(gen["recipe_id"])["id"], gen["recipe_id"])

    def test_current_approval_of_selected_references_checked_independently(self):
        gen, _ = self.capture(approved=True)  # No input approvals.
        for selection in ({"scene_selections": [{"id": self.scene["id"], "roles": ["starting_frame"]}]},
                          {"motion_ids": [self.motion["id"]]},
                          {"reference_selections": [{"id": self.voice["id"], "roles": ["voice"]}]}):
            with self.subTest(selection=selection), self.assertRaisesRegex(MemoryError, "Unapproved"):
                self.lib.prepare_shot({**self.assoc, "recipe_id": gen["recipe_id"], **selection})

    def test_dictionary_order_and_operational_metadata_do_not_change_fingerprint(self):
        shot, _, data = self.prepared()
        reordered = json.loads(json.dumps(data, sort_keys=True))
        reordered["operational_metadata"] = {"timestamp": "later", "import_path": "D:\\machine\\private"}
        second = self.lib.prepare_shot(reordered)
        self.assertEqual(shot["input_fingerprint"], second["input_fingerprint"])
        self.assertEqual(second["fingerprint_algorithm"], 2)

    def test_dialogue_and_path_like_creative_instructions_change_fingerprint(self):
        _, _, data = self.prepared()
        hashes = []
        for dialogue in ("ordinary line", "different line", "Say /hello", "Say /goodbye", "C:\\creative\\one", "C:\\creative\\two"):
            data["changes"]["dialogue"] = dialogue
            hashes.append(self.lib.prepare_shot(data)["input_fingerprint"])
        self.assertEqual(len(set(hashes)), len(hashes))

    def test_creative_timestamps_settings_and_workflow_remain_semantic(self):
        first = {"original_prompt": "Cue at timestamp 4.2", "dialogue": "Say /hello",
                 "motion_description": "turn /left", "scene_description": "fork /left", "outfit": "A/B pattern",
                 "settings": {"timestamp": 4.2, "created_at": "creative sunrise"},
                 "workflow_configuration": {"timestamps": [1, 2], "file": "C:\\creative\\one"}}
        def digest(value):
            return hashlib.sha256(canonical(fingerprint_view(value)[0]).encode()).hexdigest()
        baseline = digest(first)
        variants = []
        for field in ("original_prompt", "dialogue", "motion_description", "scene_description", "outfit"):
            changed = copy.deepcopy(first)
            changed[field] += " changed at timestamp 5.0"
            variants.append(changed)
        for field, key, value in (("settings", "timestamp", 4.5), ("settings", "created_at", "creative sunset"),
                                   ("workflow_configuration", "timestamps", [1, 3]),
                                   ("workflow_configuration", "file", "D:\\creative\\two")):
            changed = copy.deepcopy(first)
            changed[field][key] = value
            variants.append(changed)
        for changed in variants:
            with self.subTest(changed=changed):
                self.assertNotEqual(digest(changed), baseline)

    def test_actual_recipe_parameters_impact_next_shot_fingerprint(self):
        _, _, data = self.prepared()
        one = self.lib.prepare_shot(data)
        # Same immutable IDs/effective instructions; test the serialized recipe inputs directly.
        changed = copy.deepcopy(one)
        changed["parent_recipe"]["parameters"]["settings"]["seed"] = 20
        self.assertNotEqual(shot_fingerprint(changed), one["input_fingerprint"])
        changed = copy.deepcopy(one)
        changed["parent_recipe"]["parameters"]["workflow_configuration"] = {"timestamp": "new creative cue"}
        self.assertNotEqual(shot_fingerprint(changed), one["input_fingerprint"])

    def test_unresolved_external_assets_remain_explicit_and_unverified(self):
        _, _, data = self.prepared()
        data["external_asset_paths"] = ["C:\\unregistered\\asset.png"]
        shot = self.lib.prepare_shot(data)
        self.assertEqual(shot["fingerprint_status"], "UNRESOLVED_EXTERNAL_ASSETS")
        self.assertIn("unresolved external asset", " ".join(shot["unresolved_requirements"]))
        self.assertEqual(shot["external_asset_paths"], data["external_asset_paths"])
        self.assertNotIn("VERIFIED", shot["fingerprint_status"])
        gen, _ = self.capture(external_asset_paths=["/unregistered/actual.png"], approved=True)
        parent = self.lib.prepare_shot({**self.assoc, "recipe_id": gen["recipe_id"]})
        self.assertEqual(parent["fingerprint_status"], "UNRESOLVED_EXTERNAL_ASSETS")

    def test_registered_references_use_stable_ids_and_checksums_without_source_paths(self):
        _, _, data = self.prepared()
        one = self.lib.prepare_shot(data)
        for field in ("selected_references", "motion_references"):
            for item in one[field]:
                self.assertEqual(len(item["asset"]["sha256"]), 64)
                self.assertNotIn("original_filename", item["asset"])
                self.assertNotIn("file", item)
        moved = self.root / "moved-original.png"
        Path(self.files["image"]).rename(moved)
        self.assertEqual(self.lib.prepare_shot(data)["input_fingerprint"], one["input_fingerprint"])

    def test_interrupted_linked_import_rolls_back_recipe_generation_and_lineage(self):
        shot, _, _ = self.prepared()
        counts = {kind: len(self.lib.list(kind)) for kind in ("recipe", "generation", "review", "shot")}
        original = self.lib._new
        for fail_kind in ("recipe", "generation"):
            def interrupted(kind, *args, **kwargs):
                result = original(kind, *args, **kwargs)
                if kind == fail_kind:
                    raise OSError("Synthetic interruption after insertion")
                return result
            with patch.object(self.lib, "_new", side_effect=interrupted), self.assertRaises(OSError):
                self.capture(prepared_shot_id=shot["id"])
            self.assertEqual({kind: len(self.lib.list(kind)) for kind in counts}, counts)
        self.assertEqual(self.lib.get(shot["id"]), shot)

    def test_abrupt_exit_during_linked_import_leaves_no_new_records_or_approval(self):
        shot, _, _ = self.prepared()
        counts = {kind: len(self.lib.list(kind)) for kind in ("recipe", "generation", "review")}
        script = '''
import json, os, sys
from production_memory import Library
lib = Library(sys.argv[1])
original = lib._new
def crash(kind, *args, **kwargs):
    result = original(kind, *args, **kwargs)
    if kind == 'generation':
        os._exit(91)
    return result
lib._new = crash
lib.import_generation(json.loads(sys.argv[2]))
'''
        data = {**self.assoc, "file": self.output, "media_type": "video", "prepared_shot_id": shot["id"], "recipe": {}}
        result = subprocess.run([sys.executable, "-c", script, str(self.lib.root), json.dumps(data)], capture_output=True)
        self.assertEqual(result.returncode, 91, result.stderr)
        self.lib.close()
        self.lib = Library(self.root / "library")
        self.assertEqual({kind: len(self.lib.list(kind)) for kind in counts}, counts)
        self.assertEqual(self.lib.get(shot["id"]), shot)
        self.assertTrue(self.lib.check()["ok"])

    def test_historical_v1_fingerprints_and_records_are_not_rewritten(self):
        fixture = json.loads((PROJECT / "tests/fixtures/step2-history.json").read_text(encoding="utf-8"))
        for kind, record in fixture["records"]:
            with self.lib.db:
                self.lib._new(kind, record, identifier=record["id"])
        history = fixture["records"][-1][1]
        self.assertNotIn("fingerprint_algorithm", history)
        self.assertEqual(shot_fingerprint(history), history["input_fingerprint"])
        self.lib._validate_shot_integrity(history)
        new = self.lib.prepare_shot({"character_id": history["character_id"], "identity_revision": history["identity_revision"]})
        self.assertEqual(new["fingerprint_algorithm"], 2)
        gen, _ = self.capture(prepared_shot_id=history["id"], character_id=history["character_id"],
                              identity_revision=history["identity_revision"], recipe={})
        self.assertEqual(gen["lineage"]["fingerprint_algorithm"], 1)
        self.assertEqual(gen["lineage"]["prepared_shot_fingerprint"], history["input_fingerprint"])
        self.review(gen, "APPROVED_RECIPE")
        self.lib._approved_record("recipe", gen["recipe_id"])
        self.lib.close()
        self.lib = Library(self.root / "library")
        for _, record in fixture["records"]:
            self.assertEqual(self.lib.get(record["id"]), record)


if __name__ == "__main__":
    unittest.main()
