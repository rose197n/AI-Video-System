"""Reproduce the five Step 2 findings using an isolated library and saved code.

Run before changing store.py, or point --baseline at the saved Step 2 package.
This script expects the defects to exist; regression tests verify the fixes.
"""

import argparse
import hashlib
from pathlib import Path
import sys
import tempfile

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--baseline", type=Path)
args = parser.parse_args()
if args.baseline:
    sys.path.insert(0, str(args.baseline.resolve()))

from production_memory import Library, MemoryError
import production_memory.store as implementation
from tests.support import TEST_APPROVAL, character, fixtures, generation, reference, shot_input


def main():
    source = Path(implementation.__file__)
    print("Step 2 source SHA-256:", hashlib.sha256(source.read_bytes()).hexdigest())
    with tempfile.TemporaryDirectory(prefix="step21-before-") as tmp:
        root = Path(tmp)
        files = fixtures(root / "fixtures")
        with Library(root / "library") as lib:
            assoc = character(lib)
            ref = reference(lib, files, assoc)
            gen, _ = generation(lib, files, assoc, ref, "APPROVED_RECIPE")
            scene = lib.import_scene({**assoc, "file": files["image"], "description": "synthetic scene"})
            lib.approve_scene({"id": scene["id"], "approval": TEST_APPROVAL})
            motion = lib.import_motion({"generation_id": gen["id"], "start_seconds": 1,
                                       "end_seconds": 2, "description": "synthetic motion"})
            lib.approve_motion({"id": motion["id"], "approval": TEST_APPROVAL})
            for number, label, identifier in ((1, "registered scene", scene["id"]),
                                              (2, "approved motion segment", motion["id"])):
                try:
                    generation(lib, files, assoc, recipe={"reference_ids": [identifier]})
                except MemoryError as exc:
                    print(f"REPRODUCED {number}: import with {label} rejected: {str(exc).split(':')[0]}")
                else:
                    raise AssertionError(f"Finding {number} did not reproduce")
            shot_data = shot_input(assoc, ref, gen)
            shot = lib.prepare_shot(shot_data)
            try:
                generation(lib, files, assoc, prepared_shot_id=shot["id"])
            except MemoryError as exc:
                print(f"REPRODUCED 3: prepared-shot lineage rejected: {exc}")
            else:
                raise AssertionError("Finding 3 did not reproduce")
            shot_data["changes"]["dialogue"] = "Say /hello"
            first = lib.prepare_shot(shot_data)
            shot_data["changes"]["dialogue"] = "Say /goodbye"
            second = lib.prepare_shot(shot_data)
            assert first["input_fingerprint"] == second["input_fingerprint"]
            print("REPRODUCED 4: distinct dialogue 'Say /hello' and 'Say /goodbye' has identical shot fingerprints")
            before = lib.get(gen["recipe_id"])
            lib.verify_blob(ref["asset"]).unlink()
            assert any(r["id"] == before["id"] for r in lib.approved("recipe"))
            assert lib._approved_record("recipe", before["id"])["id"] == before["id"]
            assert lib.prepare_shot(assoc | {"recipe_id": before["id"]})["status"] == "PREPARED"
            print("REPRODUCED 5: approved(), _approved_record() and prepare_shot() accept recipe after historical reference binary deletion")
    print("5/5 findings reproduced. Synthetic temporary library removed. Production library never opened.")


if __name__ == "__main__":
    main()
