"""Isolated fixtures only. These bytes are not production references or quality evidence."""

from pathlib import Path
import struct
import wave
import zlib

from production_memory import Library

TEST_APPROVAL = {"operator": "synthetic-test-operator",
                 "evidence": "Explicit test decision on synthetic fixture; no production quality claim"}


def fixtures(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    image = root / "synthetic.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
                      + chunk(b"IDAT", zlib.compress(b"\x00\x30\x60\x90")) + chunk(b"IEND", b""))
    video = root / "synthetic.video"
    video.write_bytes(b"SYNTHETIC-TEST-CONTAINER-NOT-REAL-VIDEO\x00\x01")
    audio = root / "synthetic.wav"
    with wave.open(str(audio), "wb") as output:
        output.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        output.writeframes(b"\x00\x00" * 80)
    return {"image": str(image), "video": str(video), "audio": str(audio)}


def character(lib):
    result = lib.register_character({"name": "Synthetic Test Character",
                                    "identity": {"facial_characteristics": "test identity statement",
                                                 "skin_characteristics": "test skin statement",
                                                 "body_proportions": "test proportions"},
                                    "approval": TEST_APPROVAL})
    return {"character_id": result["character"]["id"], "identity_revision": result["identity"]["id"]}


def reference(lib, files, assoc, approved=True, **overrides):
    data = {**assoc, "file": files["image"], "media_type": "image", "scope": "identity",
            "roles": ["facial_identity", "skin_appearance"], "angle": "front", "framing": "close-up",
            "description": "Synthetic fixture"}
    data.update(overrides)
    ref = lib.import_reference(data)
    if approved:
        lib.approve_reference({"id": ref["id"], "approval": TEST_APPROVAL})
    return ref


def generation(lib, files, assoc, ref=None, decision=None, **overrides):
    data = {**assoc, "file": files["video"], "media_type": "video",
            "recipe": {"original_prompt": "  EXACT synthetic prompt\nSecond line.  ",
                       "model_identifier": "synthetic-external-tool", "model_version": "test-only",
                       "seed": 0, "duration_seconds": 6, "resolution": {"width": 16, "height": 16},
                       "frame_rate": 24, "reference_ids": [ref["id"]] if ref else [],
                       "settings": {"operator_supplied": True, "unspecified": None}},
            "shot_attributes": {"location": "test room", "outfit": "test coat", "dialogue": "test line"}}
    data.update(overrides)
    gen = lib.import_generation(data)
    if decision:
        lib.review_generation({"generation_id": gen["id"], "decision": decision,
                               "approval": TEST_APPROVAL})
    return gen, data


def shot_input(assoc, ref, gen):
    return {**assoc, "recipe_id": gen["recipe_id"],
            "reference_selections": [{"id": ref["id"], "roles": ref["roles"]}],
            "changes": {"location": "new test park", "outfit": "new test jacket",
                        "dialogue": "new test line", "action": "walk", "expression": "neutral",
                        "camera_framing": "medium", "duration_seconds": 5, "lighting": "daylight"},
            "required_generation_capabilities": ["operator-requested image reference use"]}
