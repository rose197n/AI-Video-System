"""Append-only records in SQLite; immutable, content-addressed binary storage.

All creative decisions are operator assertions, never results of media analysis.
"""

import copy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import uuid

UNKNOWN = "UNKNOWN"
SCHEMA_VERSION = 1
FINGERPRINT_VERSION = 2
DECISIONS = ("APPROVED_RECIPE", "REPAIR_CANDIDATE", "REJECTED_RECIPE")
IDENTITY_ROLES = {"facial_identity", "body_proportions", "skin_appearance", "hair"}
ROLES = IDENTITY_ROLES | {"outfit", "environment", "scene_composition", "motion",
                          "voice", "starting_frame", "ending_frame"}
IDENTITY_FIELDS = {"facial_characteristics", "skin_characteristics",
                   "body_proportions", "hair_characteristics"}
SHOT_FIELDS = {"location", "outfit", "action", "expression", "camera_framing",
               "dialogue", "duration_seconds", "lighting"}
RECIPE_FIELDS = {"original_prompt", "model_identifier", "model_version", "provider",
                 "seed", "duration_seconds", "resolution", "frame_rate", "settings",
                 "workflow_configuration", "audio_reference_ids", "voice_reference_ids",
                 "reference_ids", "references_used", "actual_cost"}
ISSUES = {
    "FACE": ["identity_drift", "facial_distortion"],
    "EYES": ["eye_glitches", "unnatural_blinking", "gaze_inconsistency"],
    "MOUTH": ["lip_distortion", "unnatural_teeth", "poor_lip_synchronization"],
    "BODY": ["anatomy_distortion", "body_proportion_changes"],
    "MOVEMENT": ["robotic_movement", "jerky_movement", "unnatural_motion"],
    "HANDS": ["finger_distortion", "unnatural_gestures"],
    "HAIR": ["flickering", "unexpected_appearance_changes"],
    "SKIN": ["artificial_texture", "skin_tone_inconsistency", "texture_flickering"],
    "OUTFIT": ["clothing_distortion", "unexpected_clothing_changes"],
    "BACKGROUND": ["warping", "flickering", "unwanted_environmental_changes"],
    "CAMERA": ["unwanted_movement", "framing_inconsistency"],
    "IMAGE_QUALITY": ["blur", "low_detail", "unnatural_lighting"],
    "VOICE": ["voice_inconsistency", "unnatural_delivery", "pronunciation_issues"],
    "DIALOGUE": ["missing_words", "incorrect_speech"],
    "OTHER": ["custom"],
}


class MemoryError(ValueError):
    """Invalid operator input or unavailable/corrupt production record."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def require(condition, message):
    if not condition:
        raise MemoryError(message)


def text(value, label):
    require(isinstance(value, str) and bool(value.strip()) and value != UNKNOWN,
            f"{label} must be a nonempty explicit value")
    return value


def keys(data, allowed):
    require(isinstance(data, dict), "Input must be a JSON object")
    require(not set(data) - set(allowed), f"Unsupported fields: {sorted(set(data) - set(allowed))}")


def strings(value, label):
    require(isinstance(value, list), f"{label} must be a list")
    for item in value:
        text(item, label)
    require(len(value) == len(set(value)), f"{label} contains duplicates")
    return value


def unknowns(value):
    if value is None:
        return UNKNOWN
    if isinstance(value, dict):
        return {k: unknowns(v) for k, v in value.items()}
    if isinstance(value, list):
        return [unknowns(v) for v in value]
    return value


def number(value, label, minimum=0, strict=False):
    require(isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and (value > minimum if strict else value >= minimum),
            f"{label} must be finite and {'>' if strict else '>='} {minimum}")


def approval(data):
    keys(data, {"operator", "evidence"})
    return {"operator": text(data.get("operator"), "operator"),
            "evidence": text(data.get("evidence"), "approval evidence")}


class Library:
    def __init__(self, root="library"):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.blobs = self.root / "blobs" / "sha256"
        self.blobs.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.root / "memory.sqlite3", timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA synchronous=FULL")
        # The rollback journal and transactions provide atomic, durable record publication.
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS records (
                seq INTEGER PRIMARY KEY AUTOINCREMENT,
                id TEXT NOT NULL UNIQUE,
                kind TEXT NOT NULL,
                payload TEXT NOT NULL,
                payload_sha256 TEXT NOT NULL,
                recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
            );
            CREATE TRIGGER IF NOT EXISTS records_no_update BEFORE UPDATE ON records
                BEGIN SELECT RAISE(ABORT, 'Records are immutable'); END;
            CREATE TRIGGER IF NOT EXISTS records_no_delete BEFORE DELETE ON records
                BEGIN SELECT RAISE(ABORT, 'Records are immutable'); END;
        """)

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _new(self, kind, data, identifier=None):
        data = copy.deepcopy(data)
        data["id"] = identifier or f"{kind}_{uuid.uuid4().hex}"
        data["schema_version"] = SCHEMA_VERSION
        payload = canonical(data)
        self.db.execute("INSERT INTO records(id,kind,payload,payload_sha256) VALUES(?,?,?,?)",
                        (data["id"], kind, payload, hashlib.sha256(payload.encode()).hexdigest()))
        return data

    def _decode(self, row):
        require(hashlib.sha256(row["payload"].encode()).hexdigest() == row["payload_sha256"],
                f"Corrupt record {row['id']}")
        return json.loads(row["payload"])

    def get(self, identifier, kind=None):
        row = self.db.execute("SELECT * FROM records WHERE id=?", (identifier,)).fetchone()
        require(row is not None, f"Unknown record: {identifier}")
        require(kind is None or row["kind"] == kind, f"Expected {kind}: {identifier}")
        return self._decode(row)

    def list(self, kind):
        return [self._decode(r) for r in self.db.execute(
            "SELECT * FROM records WHERE kind=? ORDER BY seq", (kind,))]

    def _blob_path(self, digest):
        require(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest),
                "Invalid SHA-256")
        return self.blobs / digest[:2] / digest

    def verify_blob(self, asset):
        path = self._blob_path(asset["sha256"])
        require(path.is_file(), f"Missing asset: {asset['sha256']}")
        require(path.stat().st_size == asset["size_bytes"] and sha256_file(path) == asset["sha256"],
                f"Modified or corrupted asset: {asset['sha256']}")
        return path

    def _import_blob(self, source):
        path = Path(text(source, "file"))
        require(path.is_file(), f"Source file does not exist: {path}")
        # Copy first and hash exactly the copied bytes, leaving the source untouched.
        handle, temp = tempfile.mkstemp(prefix="import-", suffix=".tmp", dir=self.root)
        try:
            digest = hashlib.sha256()
            size = 0
            with os.fdopen(handle, "wb") as output, path.open("rb") as src:
                for chunk in iter(lambda: src.read(1024 * 1024), b""):
                    output.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
                output.flush()
                os.fsync(output.fileno())
            require(size > 0, "Empty files cannot be registered as assets")
            asset = {"sha256": digest.hexdigest(), "size_bytes": size,
                     "original_filename": path.name}
            destination = self._blob_path(asset["sha256"])
            destination.parent.mkdir(parents=True, exist_ok=True)
            # Serialize library writers and atomically publish a complete file.
            # Rename works on ordinary Windows/OneDrive filesystems without
            # hard-link permissions. Existing content is verified, never repaired
            # or replaced silently. The temporary file is on the same filesystem.
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                if not destination.exists():
                    os.replace(temp, destination)
                self.verify_blob(asset)
            return asset
        finally:
            Path(temp).unlink(missing_ok=True)

    def _identity(self, character_id, revision_id):
        self.get(character_id, "character")
        revision = self.get(revision_id, "identity")
        require(revision["character_id"] == character_id, "Identity revision belongs to another character")
        return revision

    def _association(self, data, required=False):
        cid, rev = data.get("character_id", UNKNOWN), data.get("identity_revision", UNKNOWN)
        if cid == UNKNOWN and rev == UNKNOWN and not required:
            return {"character_id": UNKNOWN, "identity_revision": UNKNOWN}
        self._identity(cid, rev)
        return {"character_id": cid, "identity_revision": rev}

    def register_character(self, data):
        keys(data, {"name", "identity", "approval"})
        name = text(data.get("name"), "character name")
        identity = self._identity_fields(data.get("identity", {}))
        evidence = approval(data.get("approval", {}))
        with self.db:
            char = self._new("character", {"name": name})
            revision = self._new("identity", {"character_id": char["id"], "revision_number": 1,
                                "parent_revision": None, "attributes": identity, "approval": evidence})
        return {"character": char, "identity": revision}

    def _identity_fields(self, data):
        keys(data, IDENTITY_FIELDS)
        # Missing identity characteristics stay unknown, never inferred from a reference.
        return {field: unknowns(data.get(field)) for field in sorted(IDENTITY_FIELDS)}

    def revise_identity(self, data):
        keys(data, {"character_id", "parent_revision", "identity", "approval"})
        parent = self._identity(data.get("character_id"), data.get("parent_revision"))
        attrs = self._identity_fields(data.get("identity", {}))
        evidence = approval(data.get("approval", {}))
        with self.db:
            # Serialize concurrent revision allocation within the insertion transaction.
            self.db.execute("BEGIN IMMEDIATE")
            versions = [r["revision_number"] for r in self.list("identity")
                        if r["character_id"] == parent["character_id"]]
            return self._new("identity", {"character_id": parent["character_id"],
                             "revision_number": max(versions) + 1, "parent_revision": parent["id"],
                             "attributes": attrs, "approval": evidence})

    def import_reference(self, data):
        keys(data, {"file", "media_type", "roles", "scope", "character_id", "identity_revision",
                    "description", "angle", "framing"})
        roles = strings(data.get("roles"), "roles")
        require(bool(roles) and set(roles) <= ROLES, "Assign at least one supported reference role")
        scope = data.get("scope")
        require(scope in ("identity", "scene"), "scope must be identity or scene")
        require(not (set(roles) & IDENTITY_ROLES) or scope == "identity",
                "Identity roles require identity scope")
        require(scope != "identity" or set(roles) <= IDENTITY_ROLES | {"voice"},
                "Scene roles must be stored separately from identity references")
        assoc = self._association(data, required=scope == "identity")
        media = data.get("media_type")
        require(media in ("image", "audio", "video"), "media_type must be image, audio or video")
        require(not set(roles) & {"facial_identity", "body_proportions", "skin_appearance", "hair",
                                  "outfit", "environment", "scene_composition", "starting_frame",
                                  "ending_frame"} or media == "image", "Image roles require image media")
        require("motion" not in roles or media == "video", "Motion references require video media")
        require("voice" not in roles or media in ("audio", "video"), "Voice requires audio or video")
        asset = self._import_blob(data.get("file"))
        with self.db:
            return self._new("reference", {**assoc, "asset": asset, "media_type": media,
                             "roles": roles, "scope": scope, "initial_status": "UNREVIEWED",
                             **{k: unknowns(data.get(k)) for k in ("description", "angle", "framing")}})

    def _approve(self, kind, data):
        keys(data, {"id", "approval"})
        record = self.get(data.get("id"), kind)
        self.verify_blob(record["asset"])
        evidence = approval(data.get("approval", {}))
        with self.db:
            return self._new("approval", {"target_id": record["id"], "target_kind": kind,
                                         "approval": evidence})

    def approve_reference(self, data):
        return self._approve("reference", data)

    def approve_voice_transcript(self, data):
        """Append a transcript-specific approval without changing reference history."""
        keys(data, {"reference_id", "reference_sha256", "transcript", "transcript_sha256",
                    "source_evidence", "approval"})
        reference_id = text(data.get("reference_id"), "reference_id")
        reference_sha256 = data.get("reference_sha256")
        require(isinstance(reference_sha256, str) and
                re.fullmatch(r"[0-9a-f]{64}", reference_sha256),
                "reference_sha256 must be a SHA-256 digest")
        reference = self.get(reference_id, "reference")
        require(reference["asset"]["sha256"] == reference_sha256 and
                reference["scope"] == "identity" and "voice" in reference["roles"],
                "Transcript approval must bind to the exact approved identity voice reference")
        require(self._is_approved(reference), "Voice reference must already be approved")

        transcript = text(data.get("transcript"), "transcript")
        transcript_sha256 = hashlib.sha256(transcript.encode("utf-8")).hexdigest()
        require(data.get("transcript_sha256") == transcript_sha256,
                "transcript_sha256 does not match the exact transcript bytes")
        source = data.get("source_evidence")
        keys(source, {"intake_sha256", "source_filename", "source_sha256",
                      "independent_word_for_word_verification", "approval_basis",
                      "replaces", "operator_correction", "recorded_at_utc"})
        for field in ("intake_sha256", "source_sha256"):
            require(isinstance(source.get(field), str) and
                    re.fullmatch(r"[0-9a-f]{64}", source[field]),
                    f"{field} must be a SHA-256 digest")
        source_evidence = {
            "intake_sha256": source["intake_sha256"],
            "source_filename": text(source.get("source_filename"), "source_filename"),
            "source_sha256": source["source_sha256"],
            "independent_word_for_word_verification":
                text(source.get("independent_word_for_word_verification"),
                     "independent_word_for_word_verification"),
            "approval_basis": text(source.get("approval_basis"), "approval_basis"),
            "replaces": text(source.get("replaces"), "replaces"),
            "operator_correction": source.get("operator_correction"),
            "recorded_at_utc": text(source.get("recorded_at_utc"), "recorded_at_utc"),
        }
        evidence = approval(data.get("approval", {}))
        transcript_id = f"voice_transcript_{transcript_sha256}"
        transcript_data = {
            "reference_id": reference_id,
            "reference_sha256": reference_sha256,
            "transcript": transcript,
            "transcript_sha256": transcript_sha256,
            "usage": "VOICE_REFERENCE_ONLY",
            "source_evidence": source_evidence,
        }
        transcript_record = {**transcript_data, "id": transcript_id,
                             "schema_version": SCHEMA_VERSION}
        approval_data = {
            "target_id": transcript_id,
            "target_kind": "voice_transcript",
            "approval": evidence,
        }
        approval_id = "approval_" + hashlib.sha256(
            canonical(approval_data).encode("utf-8")).hexdigest()
        approval_record = {**approval_data, "id": approval_id,
                           "schema_version": SCHEMA_VERSION}

        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT * FROM records WHERE id=?", (transcript_id,)).fetchone()
            if row is None:
                transcript_record = self._new("voice_transcript", transcript_data, transcript_id)
            else:
                require(row["kind"] == "voice_transcript" and
                        self._decode(row) == transcript_record,
                        "Existing transcript record conflicts with this source")

            row = self.db.execute("SELECT * FROM records WHERE id=?", (approval_id,)).fetchone()
            if row is None:
                approval_record = self._new("approval", approval_data, approval_id)
            else:
                require(row["kind"] == "approval" and
                        self._decode(row) == approval_record,
                        "Existing transcript approval conflicts with this request")
        return {"transcript": transcript_record, "approval": approval_record}

    def approve_scene(self, data):
        return self._approve("scene", data)

    def _is_approved(self, record):
        return any(a["target_id"] == record["id"] for a in self.list("approval"))

    def import_scene(self, data):
        keys(data, {"file", "character_id", "identity_revision", "location", "outfit",
                    "camera_framing", "description", "recipe_id"})
        assoc = self._association(data, required=True)
        rid = data.get("recipe_id", UNKNOWN)
        if rid != UNKNOWN:
            recipe = self.get(rid, "recipe")
            require(all(recipe[k] == assoc[k] for k in assoc), "Scene recipe identity mismatch")
        asset = self._import_blob(data.get("file"))
        with self.db:
            return self._new("scene", {**assoc, "asset": asset, "recipe_id": rid,
                             "initial_status": "UNREVIEWED",
                             "roles": ["scene_composition", "starting_frame"],
                             **{k: unknowns(data.get(k)) for k in
                                ("location", "outfit", "camera_framing", "description")}})

    def _shot_attributes(self, data, partial=False):
        keys(data, SHOT_FIELDS)
        result = unknowns(data) if partial else {k: unknowns(data.get(k)) for k in sorted(SHOT_FIELDS)}
        if result.get("duration_seconds", UNKNOWN) != UNKNOWN:
            number(result["duration_seconds"], "duration_seconds", strict=True)
        return result

    def import_generation(self, data):
        keys(data, {"file", "media_type", "character_id", "identity_revision", "recipe",
                    "shot_attributes", "repair_of", "prepared_shot_id", "declared_differences",
                    "operational_metadata", "external_asset_paths"})
        assoc = self._association(data)
        require(data.get("media_type") in ("image", "video"), "Generation media_type must be image or video")
        supplied = data.get("recipe", {})
        require(isinstance(supplied, dict), "recipe must be an object")
        # Open recipe keys accommodate tool-specific settings without claiming support.
        normalized = unknowns(copy.deepcopy(supplied))
        for k in RECIPE_FIELDS:
            normalized.setdefault(k, UNKNOWN)
        if normalized["original_prompt"] != UNKNOWN:
            require(isinstance(normalized["original_prompt"], str), "original_prompt must be text or UNKNOWN")
        for field in ("duration_seconds", "frame_rate"):
            if normalized[field] != UNKNOWN:
                number(normalized[field], field, strict=True)
        dependencies = self._reference_dependencies(normalized, typed=True)
        attrs = self._shot_attributes(data.get("shot_attributes", {}))
        repair = data.get("repair_of", UNKNOWN)
        if repair != UNKNOWN:
            self.get(repair, "generation")
        metadata = data.get("operational_metadata", {})
        require(isinstance(metadata, dict), "operational_metadata must be an object")
        external_paths = strings(data.get("external_asset_paths", []), "external_asset_paths")
        shot_id = data.get("prepared_shot_id", UNKNOWN)
        lineage = UNKNOWN
        if shot_id != UNKNOWN:
            shot = self.get(shot_id, "shot")
            require(all(shot[k] == assoc[k] for k in assoc), "Prepared shot character or identity mismatch")
            self._validate_shot_integrity(shot)
            for dependency in dependencies:
                if dependency["type"] == "reference":
                    ref = self.get(dependency["id"], "reference")
                    if ref["scope"] == "identity":
                        require(all(ref[k] == assoc[k] for k in assoc), "Actual identity reference revision mismatch")
            lineage = {"prepared_shot_id": shot["id"], "prepared_shot_fingerprint": shot["input_fingerprint"],
                       "fingerprint_algorithm": shot.get("fingerprint_algorithm", 1),
                       "planned_inputs": self._planned_inputs(shot),
                       "operator_declared_differences": copy.deepcopy(data.get("declared_differences", UNKNOWN))}
        else:
            require("declared_differences" not in data, "declared_differences requires a prepared_shot_id")
        asset = self._import_blob(data.get("file"))
        with self.db:
            generation_id = f"generation_{uuid.uuid4().hex}"
            recipe = self._new("recipe", {**assoc, "parameters": normalized,
                               "shot_attributes": attrs,
                               "capture_version": 2, "reference_dependencies": dependencies,
                               "external_asset_paths": external_paths, "operational_metadata": metadata,
                               "source_generation_id": generation_id,
                               "original_submission": copy.deepcopy(data)})
            return self._new("generation", {**assoc, "asset": asset, "recipe_id": recipe["id"],
                             "initial_status": "UNREVIEWED",
                             "lineage": lineage,
                             "media_type": data["media_type"], "repair_of": repair}, identifier=generation_id)

    def _reference_input(self, selection, seen=None):
        """Resolve an explicitly typed historical use; approval is never inferred."""
        keys(selection, {"type", "id", "roles", "start_seconds", "end_seconds"})
        kind = selection.get("type")
        require(kind in {"reference", "scene", "motion"}, "Reference type must be reference, scene or motion")
        record = self.get(selection.get("id"), kind)
        assigned = record.get("roles", ["motion"] if kind == "motion" else [])
        roles = strings(selection.get("roles"), "reference roles")
        require(bool(roles) and set(roles) <= set(assigned), "Reference role was not assigned to record")
        self.verify_blob(record["asset"])
        self._association(record)
        result = {"type": kind, "id": record["id"], "roles": sorted(roles),
                  "assigned_roles": sorted(assigned),
                  "asset": {k: record["asset"][k] for k in ("sha256", "size_bytes")},
                  "character_id": record["character_id"], "identity_revision": record["identity_revision"]}
        for field in ("description", "angle", "framing", "location", "outfit", "camera_framing"):
            if field in record:
                result[field] = record[field]
        if kind == "motion":
            gen = self.get(record["generation_id"], "generation")
            require(gen["media_type"] == "video" and gen["recipe_id"] == record["recipe_id"],
                    "Invalid motion source generation/recipe")
            require(all(gen[k] == record[k] for k in ("asset", "character_id", "identity_revision")),
                    "Motion source association or asset mismatch")
            self._range(record["start_seconds"], record["end_seconds"], self._duration(gen), segment=True)
            for field in ("start_seconds", "end_seconds"):
                require(field not in selection or selection[field] == record[field],
                        "Motion boundaries differ from registered segment")
            result.update({k: record[k] for k in ("generation_id", "recipe_id", "start_seconds", "end_seconds",
                                                  "character_context", "camera_context")})
            self._validate_recipe_integrity(self.get(gen["recipe_id"], "recipe"), seen)
        else:
            require(not {"start_seconds", "end_seconds"} & selection.keys(), "Segment times require motion type")
            if kind == "scene" and record["recipe_id"] != UNKNOWN:
                recipe = self.get(record["recipe_id"], "recipe")
                require(all(recipe[k] == record[k] for k in ("character_id", "identity_revision")),
                        "Scene recipe identity mismatch")
                result["recipe_id"] = recipe["id"]
                self._validate_recipe_integrity(recipe, seen)
        return result

    def _reference_dependencies(self, parameters, typed=False, seen=None):
        dependencies = []
        for field in ("reference_ids", "audio_reference_ids", "voice_reference_ids"):
            identifiers = parameters.get(field, UNKNOWN)
            if identifiers == UNKNOWN:
                continue
            for identifier in strings(identifiers, field):
                ref = self.get(identifier, "reference")
                if field == "voice_reference_ids":
                    require("voice" in ref["roles"], "voice_reference_ids must have the voice role")
                if field == "audio_reference_ids":
                    require(ref["media_type"] in ("audio", "video"), "Audio reference must contain audio")
                snapshot = self._reference_input({"type": "reference", "id": identifier,
                                                  "roles": ref["roles"]}, seen)
                # Old ID-only fields did not record selected conditioning roles.
                snapshot["roles"] = ["voice"] if field == "voice_reference_ids" else UNKNOWN
                dependencies.append({**snapshot, "source_field": field})
        selections = parameters.get("references_used", UNKNOWN) if typed else UNKNOWN
        if selections != UNKNOWN:
            require(isinstance(selections, list), "references_used must be a list or UNKNOWN")
            for selection in selections:
                dependencies.append({**self._reference_input(selection, seen), "source_field": "references_used"})
        return dependencies

    @staticmethod
    def _planned_inputs(shot):
        return {k: copy.deepcopy(shot[k]) for k in ("character_id", "identity_revision", "parent_recipe_id",
                "selected_references", "motion_references", "effective_instructions",
                "required_generation_capabilities", "unresolved_requirements")}

    def _validate_recipe_integrity(self, recipe, seen=None):
        """Historical dependencies need integrity, not inherited/current approval."""
        seen = set() if seen is None else seen
        marker = ("recipe", recipe["id"])
        if marker in seen:
            return
        seen.add(marker)
        self._association(recipe)
        gid = recipe.get("source_generation_id")
        if gid is None:  # Historical Step 2 records remain readable without migration.
            source = next((g for g in self.list("generation") if g["recipe_id"] == recipe["id"]), None)
            require(source is not None, "Recipe has no source generation")
        else:
            source = self.get(gid, "generation")
        require(source["recipe_id"] == recipe["id"] and all(source[k] == recipe[k]
                for k in ("character_id", "identity_revision")), "Invalid recipe/source generation link")
        self.verify_blob(source["asset"])
        dependencies = self._reference_dependencies(recipe["parameters"], recipe.get("capture_version", 1) >= 2, seen)
        if "reference_dependencies" in recipe:
            require(recipe["reference_dependencies"] == dependencies, "Recorded reference dependency snapshot mismatch")
        repair = source.get("repair_of", UNKNOWN)
        if repair != UNKNOWN:
            parent = self.get(repair, "generation")
            self._validate_recipe_integrity(self.get(parent["recipe_id"], "recipe"), seen)
        lineage = source.get("lineage", UNKNOWN)
        if lineage != UNKNOWN:
            shot = self.get(lineage["prepared_shot_id"], "shot")
            require(all(shot[k] == source[k] for k in ("character_id", "identity_revision")),
                    "Lineage character or identity mismatch")
            require(lineage["prepared_shot_fingerprint"] == shot["input_fingerprint"]
                    and lineage["fingerprint_algorithm"] == shot.get("fingerprint_algorithm", 1)
                    and lineage["planned_inputs"] == self._planned_inputs(shot), "Prepared-shot lineage snapshot mismatch")
            self._validate_shot_integrity(shot, seen)

    def _validate_shot_integrity(self, shot, seen=None):
        seen = set() if seen is None else seen
        marker = ("shot", shot["id"])
        if marker in seen:
            return
        seen.add(marker)
        require(shot["status"] == "PREPARED", "Lineage source must be a prepared shot")
        identity = self._identity(shot["character_id"], shot["identity_revision"])
        require(identity["attributes"] == shot["identity_attributes"], "Shot identity snapshot mismatch")
        require(shot_fingerprint(shot) == shot["input_fingerprint"], "Prepared-shot fingerprint mismatch")
        for item in shot["selected_references"]:
            current = self._reference_input({"type": item["kind"], "id": item["id"], "roles": item["roles"]}, seen)
            require(all(item[k] == current[k] for k in ("asset", "character_id", "identity_revision")),
                    "Shot reference snapshot mismatch")
        for item in shot["motion_references"]:
            current = self._reference_input({"type": "motion", "id": item["id"], "roles": ["motion"]}, seen)
            require(all(item[k] == current[k] for k in item), "Shot motion snapshot mismatch")
        parent_id = shot["parent_recipe_id"]
        if parent_id != UNKNOWN:
            parent = self.get(parent_id, "recipe")
            require(all(parent[k] == shot[k] for k in ("character_id", "identity_revision")),
                    "Shot parent recipe identity mismatch")
            require(shot["parent_recipe"]["parameters"] == parent["parameters"]
                    and shot["parent_recipe"]["shot_attributes"] == parent["shot_attributes"],
                    "Shot parent recipe snapshot mismatch")
            self._validate_recipe_integrity(parent, seen)

    def issue_catalog(self):
        base = [{"code": f"{cat}.{name}", "category": cat, "label": name.replace("_", " ")}
                for cat, names in ISSUES.items() for name in names]
        return base + self.list("issue_type")

    def register_issue(self, data):
        keys(data, {"code", "category", "label"})
        for k in ("code", "category", "label"):
            text(data.get(k), k)
        require(data["code"] not in {i["code"] for i in self.issue_catalog()}, "Issue code already exists")
        with self.db:
            return self._new("issue_type", data)

    def _duration(self, generation):
        return self.get(generation["recipe_id"], "recipe")["parameters"]["duration_seconds"]

    def _range(self, start, end, duration, segment=False):
        number(start, "start_seconds")
        if end is not None:
            number(end, "end_seconds")
            require(end > start if segment else end >= start, "Invalid time range")
        require(not segment or end is not None, "Motion requires an end time")
        if duration != UNKNOWN:
            require(start <= duration and (end is None or end <= duration), "Time range exceeds source duration")

    def review_generation(self, data):
        keys(data, {"generation_id", "decision", "approval", "issues", "feedback"})
        gen = self.get(data.get("generation_id"), "generation")
        require(data.get("decision") in DECISIONS, f"decision must be one of {DECISIONS}")
        evidence = approval(data.get("approval", {}))
        self.verify_blob(gen["asset"])
        catalog = {i["code"]: i for i in self.issue_catalog()}
        issues = data.get("issues", [])
        require(isinstance(issues, list), "issues must be a list")
        snapshots = []
        for issue in issues:
            keys(issue, {"code", "description", "start_seconds", "end_seconds"})
            code = issue.get("code")
            require(code in catalog, f"Unregistered issue: {code}")
            if "description" in issue:
                require(isinstance(issue["description"], str), "Issue description must be text")
            if code == "OTHER.custom":
                text(issue.get("description"), "custom issue description")
            if "start_seconds" in issue:
                self._range(issue["start_seconds"], issue.get("end_seconds"), self._duration(gen))
            else:
                require("end_seconds" not in issue, "end_seconds needs start_seconds")
            snapshots.append({**{k: catalog[code][k] for k in ("code", "category", "label")}, **issue})
        feedback = data.get("feedback", "")
        require(isinstance(feedback, str), "feedback must be text")
        with self.db:
            return self._new("review", {"generation_id": gen["id"], "recipe_id": gen["recipe_id"],
                             "decision": data["decision"], "approval": evidence,
                             "issues": snapshots, "feedback": feedback})

    def generation_status(self, identifier):
        self.get(identifier, "generation")
        reviews = [r for r in self.list("review") if r["generation_id"] == identifier]
        return reviews[-1]["decision"] if reviews else "UNREVIEWED"

    def retrieve_generation(self, identifier):
        gen = self.get(identifier, "generation")
        path = self.verify_blob(gen["asset"])
        return {"generation": gen, "recipe": self.get(gen["recipe_id"], "recipe"),
                "status": self.generation_status(identifier), "managed_file": str(path),
                "reviews": [r for r in self.list("review") if r["generation_id"] == identifier]}

    def import_motion(self, data):
        keys(data, {"generation_id", "start_seconds", "end_seconds", "description",
                    "character_context", "camera_context"})
        gen = self.get(data.get("generation_id"), "generation")
        require(gen["media_type"] == "video", "Motion source must be video")
        self.verify_blob(gen["asset"])
        self._range(data.get("start_seconds"), data.get("end_seconds"), self._duration(gen), segment=True)
        description = text(data.get("description"), "motion description")
        with self.db:
            return self._new("motion", {"generation_id": gen["id"], "recipe_id": gen["recipe_id"],
                             "initial_status": "UNREVIEWED",
                             "asset": gen["asset"], "character_id": gen["character_id"],
                             "identity_revision": gen["identity_revision"],
                             "start_seconds": data["start_seconds"], "end_seconds": data["end_seconds"],
                             "description": description,
                             "character_context": unknowns(data.get("character_context")),
                             "camera_context": unknowns(data.get("camera_context"))})

    def approve_motion(self, data):
        return self._approve("motion", data)

    def approved(self, kind, character_id=None, identity_revision=None, role=None):
        require(kind in {"reference", "scene", "recipe", "motion"}, "Unsupported approved retrieval kind")
        if role is not None:
            require(role in ROLES, "Unknown role filter")
        results = []
        if kind == "recipe":
            candidates = [(self.get(g["recipe_id"], "recipe"), g["asset"])
                          for g in self.list("generation")
                          if self.generation_status(g["id"]) == "APPROVED_RECIPE"]
        else:
            candidates = [(r, r["asset"]) for r in self.list(kind) if self._is_approved(r)]
        for record, asset in candidates:
            if character_id is not None and record["character_id"] != character_id:
                continue
            if identity_revision is not None and record["identity_revision"] != identity_revision:
                continue
            if role is not None and role not in record.get("roles", ["motion"] if kind == "motion" else []):
                continue
            self._approved_record(kind, record["id"])
            results.append({**record, "approval_status": "APPROVED_RECIPE" if kind == "recipe" else "APPROVED"})
        return results

    def _approved_record(self, kind, identifier):
        record = self.get(identifier, kind)
        if kind == "recipe":
            gen = (self.get(record["source_generation_id"], "generation") if "source_generation_id" in record
                   else next((g for g in self.list("generation") if g["recipe_id"] == identifier), None))
            require(gen is not None and self.generation_status(gen["id"]) == "APPROVED_RECIPE",
                    f"Recipe is not currently approved: {identifier}")
            self._validate_recipe_integrity(record)
        else:
            require(self._is_approved(record), f"Unapproved {kind}: {identifier}")
            self._reference_input({"type": kind, "id": identifier,
                                   "roles": record.get("roles", ["motion"])})
        return record

    def prepare_shot(self, data):
        keys(data, {"character_id", "identity_revision", "reference_selections", "scene_selections",
                    "recipe_id", "motion_ids", "changes", "required_generation_capabilities",
                    "unresolved_requirements", "operational_metadata", "external_asset_paths"})
        assoc = self._association(data, required=True)
        identity = self._identity(assoc["character_id"], assoc["identity_revision"])
        changes = self._shot_attributes(data.get("changes", {}), partial=True)
        metadata = data.get("operational_metadata", {})
        require(isinstance(metadata, dict), "operational_metadata must be an object")
        external_paths = strings(data.get("external_asset_paths", []), "external_asset_paths")
        unresolved = strings(data.get("unresolved_requirements", []), "unresolved_requirements").copy()
        capabilities = data.get("required_generation_capabilities", UNKNOWN)
        if capabilities != UNKNOWN:
            strings(capabilities, "required_generation_capabilities")
        else:
            unresolved.append("Required generation capabilities are UNKNOWN; operator specification is needed")
        parent = data.get("recipe_id", UNKNOWN)
        base = {k: UNKNOWN for k in sorted(SHOT_FIELDS)}
        prompt = UNKNOWN
        if parent != UNKNOWN:
            recipe = self._approved_record("recipe", parent)
            require(all(recipe[k] == assoc[k] for k in assoc), "Parent recipe identity does not match shot")
            base = recipe["shot_attributes"]
            prompt = recipe["parameters"]["original_prompt"]
        else:
            unresolved.append("No approved parent recipe selected")
        selections = []
        for field, kind in (("reference_selections", "reference"), ("scene_selections", "scene")):
            items = data.get(field, [])
            require(isinstance(items, list), f"{field} must be a list")
            seen = set()
            for selection in items:
                keys(selection, {"id", "roles"})
                item = self._approved_record(kind, selection.get("id"))
                require(item["id"] not in seen, "Duplicate reference selection")
                seen.add(item["id"])
                roles = strings(selection.get("roles"), "selected roles")
                require(bool(roles) and set(roles) <= set(item["roles"]), "Selected role was not assigned to asset")
                if kind == "reference" and item["scope"] == "identity":
                    require(all(item[k] == assoc[k] for k in assoc), "Identity reference revision mismatch")
                selections.append({"id": item["id"], "kind": kind, "roles": sorted(roles),
                                   "asset": {k: item["asset"][k] for k in ("sha256", "size_bytes")},
                                   "character_id": item["character_id"],
                                   "identity_revision": item["identity_revision"]})
                selections[-1].update({k: item[k] for k in ("description", "angle", "framing", "location",
                                                           "outfit", "camera_framing") if k in item})
                if item["character_id"] != UNKNOWN and any(item[k] != assoc[k] for k in assoc):
                    unresolved.append(f"Operator must resolve character context mismatch for {item['id']}")
        if not any(set(s["roles"]) & IDENTITY_ROLES for s in selections):
            unresolved.append("No approved identity reference selected")
        motions = []
        for mid in strings(data.get("motion_ids", []), "motion_ids"):
            motion = self._approved_record("motion", mid)
            motions.append({k: motion[k] for k in ("id", "generation_id", "recipe_id", "start_seconds",
                                                  "end_seconds", "character_id", "identity_revision",
                                                  "description", "character_context", "camera_context")})
            motions[-1]["asset"] = {k: motion["asset"][k] for k in ("sha256", "size_bytes")}
            if any(motion[k] != assoc[k] for k in assoc):
                unresolved.append(f"Operator must resolve character context mismatch for {mid}")
        effective = {**base, **changes}
        for field, value in sorted(effective.items()):
            if value == UNKNOWN:
                unresolved.append(f"shot.{field} is UNKNOWN")
        # Semantic content only. No record creation times, source paths, evidence, or new shot ID.
        semantic = {"schema_version": SCHEMA_VERSION, **assoc,
                    "operational_metadata": metadata, "external_asset_paths": external_paths,
                    "identity_attributes": identity["attributes"], "parent_recipe_id": parent,
                    "selected_references": sorted(selections, key=lambda s: (s["kind"], s["id"])),
                    "motion_references": sorted(motions, key=lambda m: m["id"]),
                    "effective_instructions": {"original_prompt": prompt, "shot_attributes": effective},
                    "required_generation_capabilities": sorted(capabilities) if isinstance(capabilities, list) else UNKNOWN,
                    "unresolved_requirements": sorted(set(unresolved))}
        # A parent ID is immutable, but include its full semantic recipe as well for transparent export.
        if parent != UNKNOWN:
            semantic["parent_recipe"] = {"parameters": recipe["parameters"], "shot_attributes": recipe["shot_attributes"],
                                         "external_asset_paths": recipe.get("external_asset_paths", [])}
            unresolved.extend(f"{p} is UNKNOWN" for p in unknown_fields(recipe["parameters"], "recipe"))
            selected_ids = {s["id"] for s in selections} | {m["id"] for m in motions}
            for dependency in self._reference_dependencies(recipe["parameters"], recipe.get("capture_version", 1) >= 2):
                if dependency["id"] not in selected_ids:
                    unresolved.append(f"Parent recipe reference {dependency['id']} was not explicitly selected; resolve intended reuse")
        unresolved.extend(f"{p} is UNKNOWN" for p in unknown_fields(identity["attributes"], "identity"))
        semantic["unresolved_requirements"] = sorted(set(unresolved))
        _, path_requirements = fingerprint_view(semantic, version=FINGERPRINT_VERSION)
        # Only explicitly structured metadata/path declarations are normalized.
        # Opaque prompts, creative text, settings and workflow fields remain exact.
        semantic["unresolved_requirements"] = sorted(set(unresolved + path_requirements))
        fingerprint = shot_fingerprint(semantic, version=FINGERPRINT_VERSION)
        with self.db:
            return self._new("shot", {**semantic, "status": "PREPARED", "model_compatibility": "UNVERIFIED",
                             "fingerprint_algorithm": FINGERPRINT_VERSION,
                             "fingerprint_status": "UNRESOLVED_EXTERNAL_ASSETS" if path_requirements else "RECORDED_INPUTS_ONLY",
                             "requested_changes": changes, "input_fingerprint": fingerprint})

    def check(self):
        problems = []
        try:
            result = self.db.execute("PRAGMA integrity_check").fetchone()[0]
            if result != "ok":
                problems.append(result)
            count = 0
            for row in self.db.execute("SELECT * FROM records ORDER BY seq"):
                count += 1
                try:
                    record = self._decode(row)
                    if "asset" in record:
                        self.verify_blob(record["asset"])
                except (MemoryError, OSError, ValueError) as exc:
                    problems.append(f"{row['id']}: {exc}")
        except sqlite3.DatabaseError as exc:
            problems.append(str(exc))
            count = 0
        return {"ok": not problems, "record_count": count, "problems": problems,
                "note": "Integrity checks do not validate creative quality or identity consistency"}


def unknown_fields(value, trail):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from unknown_fields(item, f"{trail}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from unknown_fields(item, f"{trail}[{index}]")
    elif value == UNKNOWN:
        yield trail


def fingerprint_view(value, trail="inputs", version=FINGERPRINT_VERSION):
    """Versioned hash view. V2 preserves opaque creative/parameter data exactly.

    V1 is retained solely for historical fingerprint verification. V2 excludes
    only root operational_metadata and explicitly declared external asset paths.
    Registered references already use stable IDs/checksums. Unresolved external
    paths cannot establish verified input identity. Path-like opaque parameters
    stay in the hash and are flagged for operator classification, not removed.
    """
    require(version in (1, 2), "Unsupported fingerprint algorithm")
    if version == 2:
        result = copy.deepcopy(value)
        warnings = []
        if isinstance(result, dict):
            result.pop("operational_metadata", None)
            containers = [(result, trail)]
            if isinstance(result.get("parent_recipe"), dict):
                containers.append((result["parent_recipe"], f"{trail}.parent_recipe"))
            for container, location in containers:
                container.pop("operational_metadata", None)
                if "external_asset_paths" in container:
                    paths = strings(container["external_asset_paths"], "external_asset_paths")
                    container["external_asset_paths"] = [{"unresolved_external_asset": UNKNOWN} for _ in paths]
                    warnings.extend(f"{location}.external_asset_paths[{i}] is an unresolved external asset; register it with an ID/checksum"
                                    for i in range(len(paths)))
        def inspect(item, location):
            if isinstance(item, dict):
                for key, child in item.items():
                    # Diagnostics only: never normalize a provider's opaque settings.
                    if (key.lower() in {"file", "path", "filename", "asset_path", "input_path", "input_file"}
                            and isinstance(child, str) and re.match(r"^(?:[A-Za-z]:[\\/]|\\\\|/)", child)):
                        warnings.append(f"{location}.{key} contains an unclassified machine-specific path; register the asset or classify the value as creative text")
                    inspect(child, f"{location}.{key}")
            elif isinstance(item, list):
                for i, child in enumerate(item):
                    inspect(child, f"{location}[{i}]")
        inspect(result, trail)
        return result, warnings
    # Historical V1 implementation, intentionally unchanged. Never used for new shots.
    warnings = []
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if key.lower() in {"timestamp", "timestamps", "created_at", "updated_at", "recorded_at"}:
                continue
            result[key], extra = fingerprint_view(item, f"{trail}.{key}", version=1)
            warnings.extend(extra)
    elif isinstance(value, list):
        result = []
        for index, item in enumerate(value):
            portable, extra = fingerprint_view(item, f"{trail}[{index}]", version=1)
            result.append(portable)
            warnings.extend(extra)
    elif isinstance(value, str) and re.search(
            r"(?:[A-Za-z]:[\\/]|\\\\[^\\]+\\|(?:^|\s)/[^\s]*)", value):
        result = {"unresolved_machine_path": UNKNOWN}
        warnings.append(f"{trail} contains a machine-specific path; resolve it to stable asset identifiers")
    else:
        result = value
    return result, warnings


def shot_fingerprint(shot, version=None):
    version = shot.get("fingerprint_algorithm", 1) if version is None else version
    # Derived/audit fields do not affect the effective generation inputs.
    excluded = {"id", "status", "model_compatibility", "requested_changes", "input_fingerprint",
                "fingerprint_algorithm", "fingerprint_status"}
    semantic = {k: v for k, v in shot.items() if k not in excluded}
    view, _ = fingerprint_view(semantic, version=version)
    payload = view if version == 1 else {"fingerprint_algorithm": version, "inputs": view}
    return hashlib.sha256(canonical(payload).encode("utf-8")).hexdigest()
