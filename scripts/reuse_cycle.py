"""Verify the complete Step 2.1 reuse cycle via separate CLI executions."""

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from tests.support import TEST_APPROVAL, fixtures


def main():
    with tempfile.TemporaryDirectory(prefix="step21-cli-cycle-") as tmp:
        root = Path(tmp)
        files = fixtures(root / "synthetic")
        new_output = root / "new-synthetic-output.video"
        new_output.write_bytes(Path(files["video"]).read_bytes() + b"-NEW-TEST-OUTPUT")
        def cli(command, data=None, *args):
            invocation = [sys.executable, "-m", "production_memory", "--library", str(root / "library"), command]
            invocation += ["--data", "-"] if data is not None else list(args)
            result = subprocess.run(invocation, cwd=PROJECT, input=json.dumps(data) if data is not None else None,
                                    text=True, encoding="utf-8", capture_output=True)
            if result.returncode:
                raise RuntimeError(f"{command} failed: {result.stderr}")
            return json.loads(result.stdout)
        registration = cli("register-character", {"name": "Synthetic Step 2.1 character",
                           "identity": {"facial_characteristics": "synthetic declared identity"}, "approval": TEST_APPROVAL})
        assoc = {"character_id": registration["character"]["id"], "identity_revision": registration["identity"]["id"]}
        identity = cli("get", None, assoc["identity_revision"])
        face = cli("import-reference", {**assoc, "file": files["image"], "media_type": "image", "scope": "identity",
                                       "roles": ["facial_identity", "body_proportions"]})
        voice = cli("import-reference", {**assoc, "file": files["audio"], "media_type": "audio", "scope": "identity",
                                        "roles": ["voice"]})
        assert not cli("approved", None, "reference")
        for ref in (face, voice):
            cli("approve-reference", {"id": ref["id"], "approval": TEST_APPROVAL})
        scene = cli("import-scene", {**assoc, "file": files["image"], "description": "Synthetic scene only"})
        cli("approve-scene", {"id": scene["id"], "approval": TEST_APPROVAL})
        used = [{"type": "reference", "id": face["id"], "roles": ["facial_identity", "body_proportions"]},
                {"type": "scene", "id": scene["id"], "roles": ["starting_frame"]},
                {"type": "reference", "id": voice["id"], "roles": ["voice"]}]
        first = cli("import-generation", {**assoc, "file": files["video"], "media_type": "video",
                    "recipe": {"original_prompt": "Exact original synthetic prompt.\nUnchanged.", "seed": 17,
                               "duration_seconds": 6, "references_used": used, "settings": {"example": "actual"}}})
        assert cli("show-generation", None, first["id"])["status"] == "UNREVIEWED"
        cli("review-generation", {"generation_id": first["id"], "decision": "APPROVED_RECIPE", "approval": TEST_APPROVAL})
        original_recipe = cli("get", None, first["recipe_id"])
        motion = cli("import-motion", {"generation_id": first["id"], "start_seconds": 1, "end_seconds": 3,
                                      "description": "Synthetic turn", "camera_context": "static"})
        assert not cli("approved", None, "motion")
        cli("approve-motion", {"id": motion["id"], "approval": TEST_APPROVAL})
        shot_data = {**assoc, "recipe_id": first["recipe_id"], "reference_selections": [
                    {"id": face["id"], "roles": face["roles"]}, {"id": voice["id"], "roles": ["voice"]}],
                    "scene_selections": [{"id": scene["id"], "roles": ["starting_frame"]}], "motion_ids": [motion["id"]],
                    "changes": {"location": "new synthetic garden", "outfit": "new synthetic coat", "dialogue": "Say /hello",
                                "action": "turn", "expression": "neutral", "camera_framing": "medium",
                                "duration_seconds": 5, "lighting": "daylight"},
                    "required_generation_capabilities": ["operator-declared image, motion and voice reference requirements"]}
        shot = cli("prepare-shot", shot_data)
        before_shot = cli("get", None, shot["id"])
        actual_used = [used[0], used[1], {"type": "motion", "id": motion["id"], "roles": ["motion"],
                                        "start_seconds": 1, "end_seconds": 3}]
        deviations = {"dialogue": "Changed to /goodbye", "voice": "Planned voice reference was not used"}
        actual = {**assoc, "file": str(new_output), "media_type": "video", "prepared_shot_id": shot["id"],
                  "declared_differences": deviations, "recipe": {
                      "original_prompt": "  Actual manually submitted prompt: Say /goodbye\nKeep exact spacing.  ",
                      "references_used": actual_used, "duration_seconds": 5, "frame_rate": 24,
                      "model_identifier": "synthetic-operator-declaration", "model_version": "UNKNOWN",
                      "settings": {"timestamp": "creative event at 4.2 seconds"},
                      "workflow_configuration": {"instruction": "preserve the 4.2-second cue"}},
                  "shot_attributes": {"location": "actual synthetic garden", "outfit": "actual synthetic coat",
                                      "dialogue": "Say /goodbye"}}
        second = cli("import-generation", actual)
        captured = cli("show-generation", None, second["id"])
        assert captured["status"] == "UNREVIEWED"
        assert second["lineage"]["prepared_shot_id"] == shot["id"]
        assert second["lineage"]["prepared_shot_fingerprint"] == shot["input_fingerprint"]
        assert second["lineage"]["planned_inputs"]["parent_recipe_id"] == first["recipe_id"]
        assert second["lineage"]["operator_declared_differences"] == deviations
        assert any(r["id"] == voice["id"] for r in second["lineage"]["planned_inputs"]["selected_references"])
        recipe = captured["recipe"]
        assert recipe["original_submission"] == actual
        assert recipe["parameters"]["seed"] == "UNKNOWN"  # Never inherited from the planned parent.
        assert recipe["parameters"]["voice_reference_ids"] == "UNKNOWN"
        assert not any(r["id"] == voice["id"] for r in recipe["reference_dependencies"])
        assert next(r for r in recipe["reference_dependencies"] if r["type"] == "motion")["end_seconds"] == 3
        assert next(r for r in recipe["reference_dependencies"] if r["type"] == "scene")["id"] == scene["id"]
        assert second["recipe_id"] not in {r["id"] for r in cli("approved", None, "recipe")}
        cli("review-generation", {"generation_id": second["id"], "decision": "APPROVED_RECIPE", "approval": TEST_APPROVAL})
        assert second["recipe_id"] in {r["id"] for r in cli("approved", None, "recipe")}
        next_data = copy.deepcopy(shot_data)
        next_data["recipe_id"] = second["recipe_id"]
        next_data["changes"].update({"location": "next synthetic room", "outfit": "next synthetic jacket", "dialogue": "Next /line"})
        next_shot = cli("prepare-shot", next_data)
        assert next_shot["parent_recipe_id"] == recipe["id"]
        assert next_shot["parent_recipe"]["parameters"] == recipe["parameters"]
        assert next_shot["effective_instructions"]["original_prompt"] == actual["recipe"]["original_prompt"]
        assert next_shot["identity_revision"] == shot["identity_revision"] == assoc["identity_revision"]
        assert cli("get", None, assoc["identity_revision"]) == identity
        assert cli("get", None, first["recipe_id"]) == original_recipe
        assert cli("get", None, shot["id"]) == before_shot
        assert cli("get", None, second["id"]) == second
        assert cli("check")["ok"]
        print("PASS: full reuse cycle through actual CLI, with a separate process for every transition")
        print("PASS: typed identity, scene, motion and voice references; explicit independent approvals")
        print("PASS: prepared shot -> actual output/recipe -> explicit review -> next prepared shot")
        print("PASS: complete lineage/fingerprint/parent links persisted; planned and actual inputs remain distinct")
        print("PASS: actual prompt/settings/deviations preserved; unknown seed and unused planned voice were not inherited")
        print("PASS: original identity, recipe and shot unchanged; all newly imported outputs began UNREVIEWED")
    print("PASS: isolated synthetic library removed; production library never opened")
    print("Software workflow verification only; no facial consistency, motion realism or media quality assessment.")


if __name__ == "__main__":
    main()
