import copy
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from production_memory import Library, MemoryError
from production_memory.store import DECISIONS, UNKNOWN, canonical, fingerprint_view, sha256_file
from tests.support import TEST_APPROVAL, character, fixtures, generation, reference, shot_input


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="production-memory-test-")
        self.root = Path(self.temp.name)
        self.files = fixtures(self.root / "fixtures")
        self.lib = Library(self.root / "library")
        self.assoc = character(self.lib)

    def tearDown(self):
        self.lib.close()
        self.temp.cleanup()

    def approved_setup(self):
        ref = reference(self.lib, self.files, self.assoc)
        gen, data = generation(self.lib, self.files, self.assoc, ref, "APPROVED_RECIPE")
        return ref, gen, data

    def test_character_registration_survives_restart(self):
        expected = self.lib.get(self.assoc["identity_revision"])
        self.lib.close()
        self.lib = Library(self.root / "library")
        self.assertEqual(self.lib.get(expected["id"]), expected)
        self.assertEqual(self.lib.get(self.assoc["character_id"])["name"], "Synthetic Test Character")

    def test_identity_revisions_append_and_cannot_update_or_delete(self):
        old = self.lib.get(self.assoc["identity_revision"])
        new = self.lib.revise_identity({"character_id": self.assoc["character_id"],
                                       "parent_revision": old["id"],
                                       "identity": {"facial_characteristics": "intentional new identity"},
                                       "approval": TEST_APPROVAL})
        self.assertNotEqual(old["id"], new["id"])
        self.assertEqual(new["revision_number"], 2)
        self.assertEqual(self.lib.get(old["id"]), old)
        for sql in ("UPDATE records SET payload='{}' WHERE id=?", "DELETE FROM records WHERE id=?"):
            with self.assertRaises(sqlite3.IntegrityError), self.lib.db:
                self.lib.db.execute(sql, (old["id"],))

    def test_missing_identity_attributes_unknown_and_shot_fields_rejected(self):
        identity = self.lib.get(self.assoc["identity_revision"])
        self.assertEqual(identity["attributes"]["hair_characteristics"], UNKNOWN)
        with self.assertRaises(MemoryError):
            self.lib.register_character({"name": "Invalid", "identity": {"outfit": "red"}, "approval": TEST_APPROVAL})

    def test_explicit_roles_scope_angles_and_checksum_persist(self):
        ref = reference(self.lib, self.files, self.assoc)
        stored = self.lib.get(ref["id"])
        self.assertEqual(stored["roles"], ["facial_identity", "skin_appearance"])
        self.assertEqual(stored["angle"], "front")
        self.assertEqual(stored["framing"], "close-up")
        self.assertEqual(stored["asset"]["sha256"], sha256_file(self.files["image"]))
        self.assertEqual(len(self.lib.approved("reference", role="facial_identity")), 1)
        with self.assertRaises(MemoryError):
            reference(self.lib, self.files, self.assoc, scope="scene")

    def test_unapproved_reference_excluded_and_not_selectable(self):
        ref = reference(self.lib, self.files, self.assoc, approved=False)
        gen, _ = generation(self.lib, self.files, self.assoc, ref, "APPROVED_RECIPE")
        self.assertEqual(self.lib.approved("reference"), [])
        with self.assertRaisesRegex(MemoryError, "Unapproved"):
            self.lib.prepare_shot(shot_input(self.assoc, ref, gen))

    def test_missing_asset_detected(self):
        ref = reference(self.lib, self.files, self.assoc)
        self.lib.verify_blob(ref["asset"]).unlink()
        with self.assertRaisesRegex(MemoryError, "Missing asset"):
            self.lib.approved("reference")
        self.assertFalse(self.lib.check()["ok"])

    def test_modified_asset_detected_and_cannot_be_approved(self):
        ref = reference(self.lib, self.files, self.assoc, approved=False)
        self.lib.verify_blob(ref["asset"]).write_bytes(b"corrupted")
        with self.assertRaisesRegex(MemoryError, "Modified or corrupted"):
            self.lib.approve_reference({"id": ref["id"], "approval": TEST_APPROVAL})
        self.assertEqual(self.lib.list("approval"), [])
        self.assertFalse(self.lib.check()["ok"])

    def test_approval_requires_explicit_evidence(self):
        ref = reference(self.lib, self.files, self.assoc, approved=False)
        with self.assertRaises(MemoryError):
            self.lib.approve_reference({"id": ref["id"], "approval": {"operator": "human"}})
        self.assertEqual(self.lib.approved("reference"), [])

    def test_scene_manual_import_and_approval_then_reuse(self):
        ref, gen, _ = self.approved_setup()
        scene = self.lib.import_scene({**self.assoc, "file": self.files["image"],
                                       "recipe_id": gen["recipe_id"], "location": "test studio",
                                       "outfit": "test coat", "camera_framing": "wide",
                                       "description": "Synthetic scene"})
        self.assertEqual(self.lib.approved("scene"), [])
        self.lib.approve_scene({"id": scene["id"], "approval": TEST_APPROVAL})
        data = shot_input(self.assoc, ref, gen)
        data["scene_selections"] = [{"id": scene["id"], "roles": ["starting_frame", "scene_composition"]}]
        shot = self.lib.prepare_shot(data)
        selected = next(s for s in shot["selected_references"] if s["id"] == scene["id"])
        self.assertEqual(selected["roles"], ["scene_composition", "starting_frame"])
        self.assertEqual(self.lib.approved("scene")[0]["recipe_id"], gen["recipe_id"])

    def test_original_prompt_settings_and_submission_preserved(self):
        gen, submitted = generation(self.lib, self.files, self.assoc)
        recipe = self.lib.get(gen["recipe_id"])
        self.assertEqual(recipe["source_generation_id"], gen["id"])
        self.assertEqual(recipe["original_submission"], submitted)
        self.assertEqual(recipe["parameters"]["original_prompt"], submitted["recipe"]["original_prompt"])
        self.assertEqual(recipe["parameters"]["settings"]["operator_supplied"], True)
        self.assertEqual(recipe["parameters"]["seed"], 0)
        self.assertEqual(recipe["parameters"]["settings"]["unspecified"], UNKNOWN)
        with self.assertRaises(sqlite3.IntegrityError), self.lib.db:
            self.lib.db.execute("UPDATE records SET payload='{}' WHERE id=?", (recipe["id"],))

    def test_unknown_recipe_fields_stay_explicit(self):
        gen, _ = generation(self.lib, self.files, self.assoc, recipe={"seed": None})
        params = self.lib.get(gen["recipe_id"])["parameters"]
        for key in ("seed", "settings", "model_version", "workflow_configuration", "actual_cost",
                    "original_prompt", "duration_seconds", "frame_rate", "voice_reference_ids"):
            self.assertEqual(params[key], UNKNOWN)

    def test_no_generation_auto_approval(self):
        gen, _ = generation(self.lib, self.files, self.assoc)
        self.assertEqual(self.lib.retrieve_generation(gen["id"])["status"], "UNREVIEWED")
        self.assertEqual(self.lib.approved("recipe"), [])
        self.assertEqual(self.lib.list("review"), [])

    def test_exactly_three_review_decisions_and_no_ratings(self):
        self.assertEqual(set(DECISIONS), {"APPROVED_RECIPE", "REPAIR_CANDIDATE", "REJECTED_RECIPE"})
        gen, _ = generation(self.lib, self.files, self.assoc)
        for decision in ("APPROVED", "PASS", "UNREVIEWED", "5", None):
            with self.assertRaises(MemoryError):
                self.lib.review_generation({"generation_id": gen["id"], "decision": decision, "approval": TEST_APPROVAL})
        with self.assertRaises(MemoryError):
            self.lib.review_generation({"generation_id": gen["id"], "decision": "APPROVED_RECIPE",
                                        "approval": TEST_APPROVAL, "rating": 10})
        for decision in DECISIONS:
            self.lib.review_generation({"generation_id": gen["id"], "decision": decision, "approval": TEST_APPROVAL})
        self.assertEqual(len(self.lib.list("review")), 3)

    def test_review_history_latest_decision_controls_approved_retrieval(self):
        gen, _ = generation(self.lib, self.files, self.assoc, decision="APPROVED_RECIPE")
        self.assertEqual(len(self.lib.approved("recipe")), 1)
        for decision in ("REPAIR_CANDIDATE", "REJECTED_RECIPE"):
            self.lib.review_generation({"generation_id": gen["id"], "decision": decision,
                                        "approval": TEST_APPROVAL, "feedback": "Explicit operator change of decision"})
            self.assertEqual(self.lib.approved("recipe"), [])
        self.assertEqual([r["decision"] for r in self.lib.retrieve_generation(gen["id"])["reviews"]],
                         list(DECISIONS))

    def test_multiple_issues_custom_feedback_timestamps_and_extension(self):
        gen, _ = generation(self.lib, self.files, self.assoc)
        custom = self.lib.register_issue({"code": "CUSTOM.test_issue", "category": "CUSTOM", "label": "Test custom issue"})
        review = self.lib.review_generation({"generation_id": gen["id"], "decision": "REPAIR_CANDIDATE",
                    "approval": TEST_APPROVAL, "feedback": "Written synthetic feedback",
                    "issues": [{"code": "EYES.eye_glitches", "start_seconds": 4.2, "end_seconds": 4.5},
                               {"code": "HANDS.finger_distortion", "start_seconds": 1},
                               {"code": "OTHER.custom", "description": "Example custom description"},
                               {"code": custom["code"]}]})
        self.lib.register_issue({"code": "CUSTOM.later", "category": "CUSTOM", "label": "Later addition"})
        self.assertEqual(self.lib.get(review["id"]), review)
        self.assertEqual(len(review["issues"]), 4)
        self.assertEqual(review["issues"][0]["end_seconds"], 4.5)
        self.assertEqual(review["issues"][2]["description"], "Example custom description")
        self.assertEqual(review["feedback"], "Written synthetic feedback")

    def test_invalid_issue_timestamps_and_unknown_codes_rejected(self):
        gen, _ = generation(self.lib, self.files, self.assoc)
        cases = [{"code": "EYES.eye_glitches", "start_seconds": -1},
                 {"code": "EYES.eye_glitches", "start_seconds": 5, "end_seconds": 4},
                 {"code": "EYES.eye_glitches", "start_seconds": 7},
                 {"code": "EYES.eye_glitches", "end_seconds": 1},
                 {"code": "OTHER.custom"}, {"code": "MISSING.code"}]
        for issue in cases:
            with self.subTest(issue=issue), self.assertRaises(MemoryError):
                self.lib.review_generation({"generation_id": gen["id"], "decision": "REPAIR_CANDIDATE",
                                            "approval": TEST_APPROVAL, "issues": [issue]})

    def test_repaired_output_links_original_without_mutation(self):
        original, _ = generation(self.lib, self.files, self.assoc, decision="REPAIR_CANDIDATE")
        recipe = self.lib.get(original["recipe_id"])
        repaired, _ = generation(self.lib, self.files, self.assoc, repair_of=original["id"])
        self.assertEqual(repaired["repair_of"], original["id"])
        self.assertEqual(self.lib.get(original["recipe_id"]), recipe)
        self.assertEqual(self.lib.generation_status(repaired["id"]), "UNREVIEWED")

    def motion(self, gen, **overrides):
        data = {"generation_id": gen["id"], "start_seconds": 1, "end_seconds": 3,
                "description": "Synthetic turn", "character_context": "test", "camera_context": "static"}
        data.update(overrides)
        return self.lib.import_motion(data)

    def test_motion_approval_independent_from_video_review(self):
        gen, _ = generation(self.lib, self.files, self.assoc, decision="REJECTED_RECIPE")
        motion = self.motion(gen)
        self.assertEqual(self.lib.approved("motion"), [])
        self.lib.approve_motion({"id": motion["id"], "approval": TEST_APPROVAL})
        self.assertEqual(self.lib.approved("motion"), [{**motion, "approval_status": "APPROVED"}])
        self.assertEqual(self.lib.generation_status(gen["id"]), "REJECTED_RECIPE")
        self.assertEqual(self.lib.approved("recipe"), [])

    def test_video_approval_does_not_approve_motion(self):
        ref, gen, _ = self.approved_setup()
        motion = self.motion(gen)
        self.assertEqual(self.lib.approved("motion"), [])
        data = shot_input(self.assoc, ref, gen)
        data["motion_ids"] = [motion["id"]]
        with self.assertRaisesRegex(MemoryError, "Unapproved motion"):
            self.lib.prepare_shot(data)

    def test_invalid_motion_boundaries_and_image_source_rejected(self):
        gen, _ = generation(self.lib, self.files, self.assoc)
        for start, end in ((-1, 2), (3, 3), (4, 2), (1, 7), (float("nan"), 3), (1, None), (True, 2)):
            with self.subTest(start=start, end=end), self.assertRaises(MemoryError):
                self.motion(gen, start_seconds=start, end_seconds=end)
        image, _ = generation(self.lib, self.files, self.assoc, file=self.files["image"], media_type="image")
        with self.assertRaisesRegex(MemoryError, "video"):
            self.motion(image)

    def test_unknown_duration_does_not_invent_boundary(self):
        gen, _ = generation(self.lib, self.files, self.assoc, recipe={})
        self.assertEqual(self.motion(gen, end_seconds=100)["end_seconds"], 100)
        self.assertEqual(self.lib.get(gen["recipe_id"])["parameters"]["duration_seconds"], UNKNOWN)

    def test_multiple_derived_shots_preserve_identity_references_and_original_recipe(self):
        ref, gen, _ = self.approved_setup()
        identity = self.lib.get(self.assoc["identity_revision"])
        recipe = self.lib.get(gen["recipe_id"])
        data = shot_input(self.assoc, ref, gen)
        first = self.lib.prepare_shot(data)
        data["changes"].update({"outfit": "second test outfit", "location": "second place", "dialogue": "second line"})
        second = self.lib.prepare_shot(data)
        for shot in (first, second):
            self.assertEqual(shot["identity_revision"], identity["id"])
            self.assertEqual(shot["identity_attributes"], identity["attributes"])
            self.assertEqual(shot["parent_recipe_id"], recipe["id"])
            self.assertEqual(shot["selected_references"][0]["id"], ref["id"])
            self.assertEqual(shot["selected_references"][0]["asset"]["sha256"], ref["asset"]["sha256"])
            self.assertEqual(shot["effective_instructions"]["original_prompt"], recipe["parameters"]["original_prompt"])
            self.assertEqual(shot["status"], "PREPARED")
            self.assertEqual(shot["model_compatibility"], "UNVERIFIED")
        self.assertEqual(self.lib.get(identity["id"]), identity)
        self.assertEqual(self.lib.get(recipe["id"]), recipe)
        self.assertNotEqual(first["input_fingerprint"], second["input_fingerprint"])

    def test_identical_effective_inputs_have_identical_fingerprints(self):
        ref, gen, _ = self.approved_setup()
        data = shot_input(self.assoc, ref, gen)
        first = self.lib.prepare_shot(data)
        equivalent = copy.deepcopy(data)
        equivalent["reference_selections"][0]["roles"].reverse()
        second = self.lib.prepare_shot(equivalent)
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(first["input_fingerprint"], second["input_fingerprint"])
        self.assertEqual(len(first["input_fingerprint"]), 64)
        equivalent["changes"]["outfit"] = "different"
        self.assertNotEqual(first["input_fingerprint"], self.lib.prepare_shot(equivalent)["input_fingerprint"])

    def test_fingerprint_excludes_timestamps_and_absolute_machine_paths(self):
        one = {"timestamp": "yesterday", "file": "C:\\a\\file", "settings": {"seed": 3, "created_at": "old"}}
        two = {"timestamp": "tomorrow", "file": "/another/machine/file", "settings": {"seed": 3, "created_at": "new"}}
        # Verify historical V1 normalization explicitly. New V2 preserves opaque
        # parameter text; only declared operational metadata/assets are normalized.
        first, warning = fingerprint_view(one, version=1)
        second, _ = fingerprint_view(two, version=1)
        self.assertEqual(canonical(first), canonical(second))
        self.assertTrue(warning)
        self.assertNotEqual(canonical(fingerprint_view(one)[0]), canonical(fingerprint_view(two)[0]))
        declared_one = {"operational_metadata": {"timestamp": "yesterday"}, "external_asset_paths": ["C:\\a\\file"]}
        declared_two = {"operational_metadata": {"timestamp": "tomorrow"}, "external_asset_paths": ["/another/machine/file"]}
        self.assertEqual(canonical(fingerprint_view(declared_one)[0]), canonical(fingerprint_view(declared_two)[0]))
        ref = reference(self.lib, self.files, self.assoc)
        gen, _ = generation(self.lib, self.files, self.assoc, ref, "APPROVED_RECIPE",
                            recipe={"original_prompt": "unchanged", "workflow_configuration": one})
        shot = self.lib.prepare_shot(shot_input(self.assoc, ref, gen))
        self.assertIn("machine-specific path", " ".join(shot["unresolved_requirements"]))
        self.assertEqual(shot["parent_recipe"]["parameters"]["workflow_configuration"], one)

    def test_missing_requirements_explicit_prepared_never_generation_ready(self):
        shot = self.lib.prepare_shot(self.assoc)
        self.assertEqual(shot["status"], "PREPARED")
        self.assertEqual(shot["parent_recipe_id"], UNKNOWN)
        self.assertIn("No approved parent recipe selected", shot["unresolved_requirements"])
        self.assertIn("No approved identity reference selected", shot["unresolved_requirements"])
        self.assertIn("shot.location is UNKNOWN", shot["unresolved_requirements"])
        self.assertNotIn("GENERATION_READY", canonical(shot))

    def test_identity_revision_mismatch_and_silent_role_substitution_rejected(self):
        ref, gen, _ = self.approved_setup()
        other = character(self.lib)
        data = shot_input(other, ref, gen)
        with self.assertRaisesRegex(MemoryError, "identity"):
            self.lib.prepare_shot(data)
        other_ref = reference(self.lib, self.files, other)
        data = shot_input(self.assoc, other_ref, gen)
        with self.assertRaisesRegex(MemoryError, "Identity reference revision mismatch"):
            self.lib.prepare_shot(data)
        data = shot_input(self.assoc, ref, gen)
        data["reference_selections"][0]["roles"] = ["ending_frame"]
        with self.assertRaisesRegex(MemoryError, "role"):
            self.lib.prepare_shot(data)
        data = shot_input(self.assoc, ref, gen)
        data["changes"]["facial_characteristics"] = "forbidden silent edit"
        with self.assertRaisesRegex(MemoryError, "Unsupported"):
            self.lib.prepare_shot(data)

    def test_approved_voice_references_explicitly_selected(self):
        ref, gen, _ = self.approved_setup()
        voice = reference(self.lib, self.files, self.assoc, file=self.files["audio"], media_type="audio", roles=["voice"])
        gen2, _ = generation(self.lib, self.files, self.assoc, recipe={"voice_reference_ids": [voice["id"]],
                                                                  "audio_reference_ids": [voice["id"]]})
        self.assertEqual(self.lib.get(gen2["recipe_id"])["parameters"]["voice_reference_ids"], [voice["id"]])
        data = shot_input(self.assoc, ref, gen)
        data["reference_selections"].append({"id": voice["id"], "roles": ["voice"]})
        shot = self.lib.prepare_shot(data)
        self.assertTrue(any(s["id"] == voice["id"] and s["roles"] == ["voice"] for s in shot["selected_references"]))

    def test_duplicate_binaries_stored_once_sources_unchanged(self):
        before = Path(self.files["image"]).read_bytes()
        one = reference(self.lib, self.files, self.assoc)
        duplicate = self.root / "renamed.png"
        duplicate.write_bytes(before)
        two = reference(self.lib, self.files, self.assoc, file=str(duplicate))
        self.assertNotEqual(one["id"], two["id"])
        self.assertEqual(one["asset"]["sha256"], two["asset"]["sha256"])
        self.assertEqual(len(list(self.lib.blobs.glob("*/*"))), 1)
        self.assertEqual(Path(self.files["image"]).read_bytes(), before)

    def test_transaction_failure_cannot_leave_false_approval(self):
        gen, _ = generation(self.lib, self.files, self.assoc)
        actual = self.lib._new
        def fail_after_insert(*args, **kwargs):
            result = actual(*args, **kwargs)
            raise OSError("Simulated interruption after record insertion")
        with patch.object(self.lib, "_new", side_effect=fail_after_insert), self.assertRaises(OSError):
            self.lib.review_generation({"generation_id": gen["id"], "decision": "APPROVED_RECIPE", "approval": TEST_APPROVAL})
        self.assertEqual(self.lib.generation_status(gen["id"]), "UNREVIEWED")
        self.assertEqual(self.lib.approved("recipe"), [])

    def test_abrupt_process_exit_rolls_back_approval(self):
        gen, _ = generation(self.lib, self.files, self.assoc)
        script = """
import json, os, sys
from production_memory import Library
lib = Library(sys.argv[1])
actual = lib._new
def crash(*args, **kwargs):
    result = actual(*args, **kwargs)
    os._exit(91)
lib._new = crash
lib.review_generation(json.loads(sys.argv[2]))
"""
        data = {"generation_id": gen["id"], "decision": "APPROVED_RECIPE", "approval": TEST_APPROVAL}
        result = subprocess.run([sys.executable, "-c", script, str(self.lib.root), json.dumps(data)], capture_output=True)
        self.assertEqual(result.returncode, 91, result.stderr)
        self.lib.close()
        self.lib = Library(self.root / "library")
        self.assertEqual(self.lib.generation_status(gen["id"]), "UNREVIEWED")
        self.assertEqual(self.lib.list("review"), [])
        self.assertTrue(self.lib.check()["ok"])

    def test_atomic_generation_and_recipe_rollback_together(self):
        actual = self.lib._new
        def fail_generation(kind, *args, **kwargs):
            if kind == "generation":
                raise OSError("Interrupted generation record")
            return actual(kind, *args, **kwargs)
        with patch.object(self.lib, "_new", side_effect=fail_generation), self.assertRaises(OSError):
            generation(self.lib, self.files, self.assoc)
        self.assertEqual(self.lib.list("generation"), [])
        self.assertEqual(self.lib.list("recipe"), [])
        self.assertEqual(self.lib.list("review"), [])

    def test_cli_separate_executions_persist_and_report_errors(self):
        def cli(*args, data=None):
            return subprocess.run([sys.executable, "-m", "production_memory", "--library", str(self.lib.root), *args],
                                  input=json.dumps(data) if data else None, text=True, encoding="utf-8", capture_output=True)
        result = cli("get", self.assoc["identity_revision"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["character_id"], self.assoc["character_id"])
        result = cli("register-character", "--data", "-", data={"name": "Second synthetic", "approval": TEST_APPROVAL})
        self.assertEqual(result.returncode, 0, result.stderr)
        cid = json.loads(result.stdout)["character"]["id"]
        self.assertEqual(cli("get", cid).returncode, 0)
        bad = cli("review-generation", "--data", "-", data={"generation_id": "missing", "decision": "PASS"})
        self.assertEqual(bad.returncode, 2)
        self.assertIn("error", json.loads(bad.stderr))
        self.assertEqual(cli("check").returncode, 0)

    def test_all_reference_roles_preserved_without_model_capability_claims(self):
        identity = reference(self.lib, self.files, self.assoc,
                             roles=["facial_identity", "body_proportions", "skin_appearance", "hair"])
        scene = reference(self.lib, self.files, self.assoc, scope="scene",
                          roles=["outfit", "environment", "scene_composition", "starting_frame", "ending_frame"])
        motion = reference(self.lib, self.files, self.assoc, file=self.files["video"], media_type="video",
                           scope="scene", roles=["motion", "voice"])
        self.assertEqual(len(identity["roles"] + scene["roles"] + motion["roles"]), 11)
        for item in (identity, scene, motion):
            self.assertEqual(self.lib.get(item["id"])["roles"], item["roles"])
            self.assertNotIn("verified_compatibility", item)

    def test_effective_input_equivalence_ignores_redundant_override(self):
        ref, gen, _ = self.approved_setup()
        data = shot_input(self.assoc, ref, gen)
        data["changes"].pop("location")
        first = self.lib.prepare_shot(data)
        data["changes"]["location"] = "test room"  # Same as parent's effective value.
        second = self.lib.prepare_shot(data)
        self.assertEqual(first["input_fingerprint"], second["input_fingerprint"])
        self.assertNotEqual(first["requested_changes"], second["requested_changes"])

    def test_missing_parent_references_and_unknown_recipe_requirements_explicit(self):
        ref, gen, _ = self.approved_setup()
        data = shot_input(self.assoc, ref, gen)
        data["reference_selections"] = []
        shot = self.lib.prepare_shot(data)
        unresolved = " ".join(shot["unresolved_requirements"])
        self.assertIn(ref["id"], unresolved)
        self.assertNotIn("recipe.model_version is UNKNOWN", unresolved)
        self.assertIn("recipe.provider is UNKNOWN", unresolved)
        self.assertIn("identity.hair_characteristics is UNKNOWN", unresolved)

    def test_interrupted_binary_publication_leaves_no_approval_or_record(self):
        with patch("production_memory.store.os.replace", side_effect=OSError("Interrupted rename")):
            with self.assertRaises(OSError):
                reference(self.lib, self.files, self.assoc)
        self.assertEqual(self.lib.list("reference"), [])
        self.assertEqual(self.lib.list("approval"), [])
        self.assertEqual(list(self.lib.root.glob("import-*.tmp")), [])

    def test_cli_duplicate_json_keys_rejected_without_registration(self):
        result = subprocess.run([sys.executable, "-m", "production_memory", "--library", str(self.lib.root),
                                 "register-character", "--data", "-"],
                                input='{"name":"first","name":"second"}', text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("Duplicate JSON key", result.stderr)
        self.assertEqual(len(self.lib.list("character")), 1)


if __name__ == "__main__":
    unittest.main()
