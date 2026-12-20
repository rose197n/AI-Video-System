"""Complete isolated CLI workflow; test decisions are not production approvals."""

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile

# Direct script invocation must also work without installation.
PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from tests.support import TEST_APPROVAL, fixtures


def main():
    with tempfile.TemporaryDirectory(prefix="production-memory-demo-") as tmp:
        root = Path(tmp)
        files = fixtures(root / "synthetic-fixtures")
        library = root / "isolated-library"
        def cli(command, data=None, *args):
            invocation = [sys.executable, "-m", "production_memory", "--library", str(library), command]
            invocation += ["--data", "-"] if data is not None else list(args)
            result = subprocess.run(invocation, cwd=PROJECT, input=json.dumps(data) if data is not None else None,
                                    text=True, encoding="utf-8", capture_output=True, check=True)
            return json.loads(result.stdout)
        registration = cli("register-character", {"name": "Synthetic CLI Demonstration",
                           "identity": {"facial_characteristics": "synthetic identity statement"},
                           "approval": TEST_APPROVAL})
        assoc = {"character_id": registration["character"]["id"], "identity_revision": registration["identity"]["id"]}
        identity_before = cli("get", None, assoc["identity_revision"])
        print("PASS: registered character and retrieved immutable identity in a separate process")
        ref = cli("import-reference", {**assoc, "file": files["image"], "media_type": "image",
                  "scope": "identity", "roles": ["facial_identity", "body_proportions"],
                  "description": "Synthetic only", "angle": "front", "framing": "full body"})
        assert cli("approved", None, "reference") == []
        cli("approve-reference", {"id": ref["id"], "approval": TEST_APPROVAL})
        print("PASS: imported explicitly assigned references; approval required before retrieval")
        voice = cli("import-reference", {**assoc, "file": files["audio"], "media_type": "audio",
                    "scope": "identity", "roles": ["voice"], "description": "Synthetic silence only"})
        cli("approve-reference", {"id": voice["id"], "approval": TEST_APPROVAL})
        gen = cli("import-generation", {**assoc, "file": files["video"], "media_type": "video",
                  "recipe": {"original_prompt": "Exact synthetic demonstration prompt.\nPreserve this line.",
                             "duration_seconds": 6, "settings": {"unknown_option": None},
                             "reference_ids": [ref["id"]], "voice_reference_ids": [voice["id"]]},
                  "shot_attributes": {"location": "test room", "outfit": "test coat", "dialogue": "Hello"}})
        assert cli("show-generation", None, gen["id"])["status"] == "UNREVIEWED"
        before = cli("get", None, gen["recipe_id"])
        cli("review-generation", {"generation_id": gen["id"], "decision": "APPROVED_RECIPE", "approval": TEST_APPROVAL})
        assert cli("approved", None, "recipe")[0]["id"] == gen["recipe_id"]
        print("PASS: generation imported unreviewed; explicit human test decision made its exact recipe retrievable")
        scene = cli("import-scene", {**assoc, "file": files["image"], "recipe_id": gen["recipe_id"],
                    "location": "test studio", "outfit": "test coat", "camera_framing": "medium",
                    "description": "Synthetic still"})
        assert cli("approved", None, "scene") == []
        cli("approve-scene", {"id": scene["id"], "approval": TEST_APPROVAL})
        repair = cli("import-generation", {**assoc, "file": files["video"], "media_type": "video",
                     "recipe": {"duration_seconds": 6}})
        cli("review-generation", {"generation_id": repair["id"], "decision": "REPAIR_CANDIDATE", "approval": TEST_APPROVAL,
            "feedback": "Synthetic issue example only", "issues": [
                {"code": "EYES.eye_glitches", "start_seconds": 4.2, "end_seconds": 4.5},
                {"code": "OTHER.custom", "description": "Synthetic custom issue"}]})
        repaired = cli("import-generation", {**assoc, "file": files["video"], "media_type": "video", "repair_of": repair["id"]})
        assert repaired["repair_of"] == repair["id"]
        motion = cli("import-motion", {"generation_id": repair["id"], "start_seconds": 1, "end_seconds": 3,
                     "description": "Synthetic movement segment", "character_context": "synthetic", "camera_context": "static"})
        assert cli("approved", None, "motion") == []
        cli("approve-motion", {"id": motion["id"], "approval": TEST_APPROVAL})
        assert cli("show-generation", None, repair["id"])["status"] == "REPAIR_CANDIDATE"
        print("PASS: structured feedback, repair linkage and independent motion approval preserved")
        shot_data = {**assoc, "recipe_id": gen["recipe_id"], "reference_selections": [
            {"id": ref["id"], "roles": ["facial_identity", "body_proportions"]},
            {"id": voice["id"], "roles": ["voice"]}],
            "scene_selections": [{"id": scene["id"], "roles": ["starting_frame"]}], "motion_ids": [motion["id"]],
            "changes": {"location": "test garden", "outfit": "test jacket", "dialogue": "New line", "action": "turn",
                        "expression": "neutral", "camera_framing": "medium", "duration_seconds": 5, "lighting": "daylight"},
            "required_generation_capabilities": ["image references", "voice references", "motion references"]}
        shot = cli("prepare-shot", shot_data)
        repeat = cli("prepare-shot", shot_data)
        changed = copy.deepcopy(shot_data)
        changed["changes"].update({"location": "test street", "outfit": "test sweater", "dialogue": "Different line"})
        second = cli("prepare-shot", changed)
        assert shot["input_fingerprint"] == repeat["input_fingerprint"]
        assert shot["input_fingerprint"] != second["input_fingerprint"]
        assert cli("get", None, gen["recipe_id"]) == before
        assert cli("get", None, assoc["identity_revision"]) == identity_before
        assert shot["identity_revision"] == second["identity_revision"]
        assert shot["status"] == "PREPARED" and shot["model_compatibility"] == "UNVERIFIED"
        assert cli("check")["ok"]
        print("PASS: prepared multiple shots with explicit scene, identity, voice and motion selections")
        print("PASS: identity and original recipe unchanged; equivalent fingerprints equal; changed inputs differ")
        print("PASS: storage integrity verified; all demo data confined to temporary storage")
    print("PASS: isolated fixtures removed; production library untouched")
    print("Implementation demonstration only. Facial consistency, motion realism and video quality were NOT validated.")


if __name__ == "__main__":
    main()
