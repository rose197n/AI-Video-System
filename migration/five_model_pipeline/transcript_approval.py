"""Append a transcript-specific approval without rewriting voice-reference history."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from production_memory.store import Library, MemoryError


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def append_approval(library_root, intake_path):
    intake_path = Path(intake_path).resolve(strict=True)
    intake = json.loads(intake_path.read_text(encoding="utf-8"))
    if intake.get("schema") != "five-model-voice-intake.v1":
        raise MemoryError("Unsupported voice intake schema")
    if intake.get("transcript_status") != "OPERATOR_APPROVED":
        raise MemoryError("The embedded transcript is not marked operator-approved")

    reference = intake.get("qwen_reference", {})
    transcript = intake.get("voice_transcript")
    source = intake.get("transcript_evidence", {})
    transcript_hash = hashlib.sha256(transcript.encode("utf-8")).hexdigest() \
        if isinstance(transcript, str) else None
    if (source.get("approval") != "OPERATOR_APPROVED" or
            source.get("usage") != "VOICE_REFERENCE_ONLY" or
            source.get("transcript_sha256") != transcript_hash or
            source.get("approved_reference_id") != reference.get("id") or
            source.get("approved_reference_sha256") != reference.get("sha256") or
            reference.get("usage") != "VOICE_REFERENCE_ONLY" or
            reference.get("approval") != "APPROVED"):
        raise MemoryError("Transcript evidence does not bind to the approved voice reference")

    with Library(library_root) as library:
        stored_reference = library.get(reference.get("id"), "reference")
        if (stored_reference.get("asset", {}).get("sha256") != reference.get("sha256") or
                stored_reference.get("scope") != "identity" or
                "voice" not in stored_reference.get("roles", [])):
            raise MemoryError("Registered reference differs from the approved voice intake")
        old_approvals = [
            row for row in library.list("approval")
            if row.get("target_id") == reference["id"] and
            row.get("target_kind") == "reference"
        ]
        if not old_approvals or not any(
                "transcript" in row.get("approval", {}).get("evidence", "").lower() and
                "pending" in row.get("approval", {}).get("evidence", "").lower()
                for row in old_approvals):
            raise MemoryError("The expected earlier pending-transcript approval was not found")

        record = library.approve_voice_transcript({
            "reference_id": reference["id"],
            "reference_sha256": reference["sha256"],
            "transcript": transcript,
            "transcript_sha256": transcript_hash,
            "source_evidence": {
                "intake_sha256": sha256_file(intake_path),
                "source_filename": source["source_filename"],
                "source_sha256": source["source_sha256"],
                "independent_word_for_word_verification":
                    source["independent_word_for_word_verification"],
                "approval_basis": source["approval_basis"],
                "replaces": source["replaces"],
                "operator_correction": source.get("operator_correction"),
                "recorded_at_utc": source["recorded_at_utc"],
            },
            "approval": {
                "operator": "Requesting operator (name not supplied)",
                "evidence": (
                    "The user explicitly authorized a transcript-specific approval for this exact "
                    "embedded transcript and registered voice reference for private, non-commercial "
                    "technical evaluation, voice-reference use only. The previous reference approval "
                    "and transcript bytes remain unchanged. The cited source transcript is unavailable "
                    "for independent word-for-word comparison; this record does not claim that "
                    "verification, commercial clearance, or authorization for a paid cloud run."
                ),
            },
        })
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, default=ROOT / "library")
    parser.add_argument(
        "--intake", type=Path,
        default=ROOT / "operator-input" / "fitness-001-voice-reference.local.json",
    )
    args = parser.parse_args()
    print(json.dumps(append_approval(args.library, args.intake), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
