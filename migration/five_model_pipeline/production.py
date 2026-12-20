"""Repeatable shot preparation using approved Production Memory references."""

import argparse
from contextlib import closing
from decimal import Decimal
import json
from pathlib import Path
import sqlite3
import sys

import pipeline as p

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from production_memory.store import Library, approval, canonical

VERIFIED_CREDIT_LIMIT = Decimal('23.24')
PRODUCTION_RESERVE = Decimal('20.00')

DIRECTIONS = ('background', 'expressions', 'body_movement', 'articulation', 'lighting_and_texture')
CHECKS = ('identity', 'voice', 'eyes_and_expression', 'body_and_anatomy', 'background',
          'lip_sync', 'texture_and_lighting', 'continuations', 'artifacts_and_detail')
MODEL_OPTIONS = {
    'musetalk': {'extra_margin': range(0, 33), 'batch_size': range(1, 17)},
    'taomate_fvsr': {'scale': (1, 2)},
    'flashvsr_plus': {'temporal_compression': (1, 2, 4)},
}


class ApprovedReferences(Library):
    """Reuse existing integrity and approval checks through a read-only database."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.blobs = self.root / 'blobs/sha256'
        self.db = sqlite3.connect((self.root / 'memory.sqlite3').as_uri() + '?mode=ro', uri=True)
        self.db.row_factory = sqlite3.Row

    def selected(self, character, revision, identifier, role):
        self._identity(character, revision)
        value = self._approved_record('reference', identifier)
        if (value['character_id'], value['identity_revision'], value['scope']) != (character, revision, 'identity'):
            raise ValueError('approved reference belongs to a different identity revision')
        if role not in value['roles']:
            raise ValueError(f'approved reference must carry the {role} role')
        evidence = next(x for x in self.list('approval') if x['target_id'] == identifier)
        return dict(path=str(self.verify_blob(value['asset'])), sha256=value['asset']['sha256'],
                    approval_id=evidence['id'], reference_id=identifier)


class Catalog:
    """Local immutable configuration revisions. Production Memory stays read-only."""

    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.executescript('''
          CREATE TABLE IF NOT EXISTS revisions (
            digest TEXT PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL,
            version INTEGER NOT NULL, payload TEXT NOT NULL, UNIQUE(kind,name,version));
          CREATE TRIGGER IF NOT EXISTS immutable_update BEFORE UPDATE ON revisions
            BEGIN SELECT RAISE(ABORT,'immutable revision'); END;
          CREATE TRIGGER IF NOT EXISTS immutable_delete BEFORE DELETE ON revisions
            BEGIN SELECT RAISE(ABORT,'immutable revision'); END;
          CREATE TABLE IF NOT EXISTS worker_claims (
            authorization_id TEXT PRIMARY KEY, job_sha256 TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS qualification_reservations (
            authorization_id TEXT PRIMARY KEY, gross_usd TEXT NOT NULL);
        ''')

    def record(self, kind, name, body):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            prior, = self.db.execute('SELECT MAX(version) FROM revisions WHERE kind=? AND name=?', (kind, name)).fetchone()
            payload = dict(body, kind=kind, name=name, version=(prior or 0) + 1)
            key = p.fingerprint(payload)
            self.db.execute('INSERT INTO revisions VALUES (?, ?, ?, ?, ?)',
                            (key, kind, name, payload['version'], canonical(payload)))
        return {'fingerprint': key, **payload}

    def require(self, kind, digest):
        row = self.db.execute('SELECT payload FROM revisions WHERE kind=? AND digest=?', (kind, digest)).fetchone()
        if row is None:
            raise ValueError(f'unknown {kind} revision')
        value = json.loads(row[0])
        if p.fingerprint(value) != digest:
            raise ValueError('configuration integrity check failed')
        return value

    def claim_worker(self, authorization_id, job_fingerprint, *, max_gross, qualification_limit):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                self.db.execute('INSERT INTO worker_claims VALUES (?, ?)', (authorization_id, job_fingerprint))
            except sqlite3.IntegrityError as exc:
                raise ValueError('worker authorization already consumed') from exc
            committed = sum((Decimal(value) for value, in self.db.execute(
                'SELECT gross_usd FROM qualification_reservations')), Decimal(0))
            if committed + max_gross > qualification_limit:
                raise ValueError('combined qualification reservations would expose the production reserve')
            self.db.execute('INSERT INTO qualification_reservations VALUES (?, ?)', (authorization_id, str(max_gross)))

    def settings(self, record):
        directions = record['directions']
        if not isinstance(directions, dict) or set(directions) != set(DIRECTIONS):
            raise ValueError('explicit generation directions required for every supported field')
        return self.record('settings', p.text(record, 'name'), {
            'directions': {field: p.text(directions, field) for field in DIRECTIONS},
            'voice_language': p.text(record, 'voice_language'), 'approval': approval(record['approval']),
            'longcat_recipe': p.manifest()['longcat']['benchmark_fingerprint']})

    def correction(self, record):
        model = p.text(record, 'model')
        options = record['options']
        accepted = MODEL_OPTIONS.get(model)
        if (accepted is None or not isinstance(options, dict) or set(options) != set(accepted)
                or any(type(value) is not int or value not in accepted[key] for key, value in options.items())):
            raise ValueError('unsupported correction configuration')
        return self.record('correction', p.text(record, 'name'), {
            'model': model, 'options': options, 'approval': approval(record['approval'])})

    def profile(self, record, library):
        character, revision = (p.text(record, field) for field in ('character_id', 'identity_revision'))
        settings = p.text(record, 'settings_fingerprint')
        self.require('settings', settings)
        bindings = [library.selected(character, revision, p.text(record, field), role)
                    for field, role in (('portrait_reference_id', 'facial_identity'), ('voice_reference_id', 'voice'))]
        # The approved model inputs are identified by bytes and Production Memory records, not absolute paths.
        portrait, voice = ({k: v for k, v in value.items() if k != 'path'} for value in bindings)
        p.asset(bindings[0], p.inspect_png)
        p.asset(bindings[1], lambda path: p.inspect_wave(path, exact=False))
        configurations = record.get('corrections', {})
        if (not isinstance(configurations, dict) or any(
                self.require('correction', key)['model'] != model for model, key in configurations.items())):
            raise ValueError('correction configuration does not match model')
        return self.record('profile', p.text(record, 'name'), dict(
            character_id=character, identity_revision=revision, settings_fingerprint=settings,
            portrait=portrait, voice=voice, voice_transcript=p.text(record, 'voice_transcript'),
            corrections=configurations, approval=approval(record['approval'])))

    def shot(self, key, record, library):
        allowed = {'shot_id', 'dialogue', 'scene', 'speech'}
        if set(record) - allowed:
            raise ValueError('shot cannot override its approved profile or generation settings')
        profile = self.require('profile', key)
        settings_key = profile['settings_fingerprint']
        settings = self.require('settings', settings_key)
        character, revision = profile['character_id'], profile['identity_revision']
        portrait, voice = (library.selected(character, revision, approved['reference_id'], role)
                           for approved, role in ((profile['portrait'], 'facial_identity'), (profile['voice'], 'voice')))
        for staged, bound in ((portrait, profile['portrait']), (voice, profile['voice'])):
            if any(staged[k] != value for k, value in bound.items()):
                raise ValueError('approved identity or voice reference changed')
        directions = settings['directions']
        prompt = '\n'.join([p.text(record, 'scene'), *(directions[k] for k in DIRECTIONS)])
        exact_dialogue = p.text(record, 'dialogue')
        speech = record.get('speech')
        if speech is not None:
            approval(speech['approval'])
            if (speech.get('voice_sha256'), speech.get('dialogue')) != (voice['sha256'], exact_dialogue):
                raise ValueError('speech approval does not bind the selected voice and dialogue')
        request = p.prepare(dict(shot_id=p.text(record, 'shot_id'), character_id=character,
                                 identity_revision=revision, portrait=portrait, speech=speech,
                                 voice_reference={**voice, 'transcript': profile['voice_transcript']},
                                 prompt=prompt, dialogue=exact_dialogue))
        request.pop('fingerprint')
        paths = request.pop('local_paths')
        request.update(profile_fingerprint=key, settings_fingerprint=settings_key,
                       voice_sha256=voice['sha256'], voice_language=settings['voice_language'],
                       correction_configuration_fingerprints=profile['corrections'],
                       speech_approval=speech['approval'] if speech else None)
        return {**request, 'fingerprint': p.fingerprint(request), 'local_paths': paths}


def repeatability_matrix(catalog, library, cases, repeats):
    if type(repeats) is not int or repeats < 2 or len(cases) < 2:
        raise ValueError('use multiple profiles and at least two repeats')
    result = []
    characters = set()
    for case in cases:
        scripts = case['scripts']
        if len({p.text(x, 'dialogue') for x in scripts}) < 2:
            raise ValueError('each profile needs at least two different dialogues')
        key = p.text(case, 'profile_fingerprint')
        for script in scripts:
            shot = catalog.shot(key, script, library)
            characters.add(shot['inputs']['character_id'])
            result.extend(dict(fingerprint=shot['fingerprint'], profile_fingerprint=key,
                               repetition=n, shot=shot, creative_checks=CHECKS, status='GPU_VALIDATION_DEFERRED')
                          for n in range(1, repeats + 1))
    if len(characters) < 2:
        raise ValueError('repeatability matrix requires two distinct characters')
    return result


def production_budget(attempt_cost, rejection_rate, accepted_only_cost, storage_and_delivery):
    vals = [Decimal(str(val)) for val in (attempt_cost, rejection_rate, accepted_only_cost, storage_and_delivery)]
    cost, rejection, accepted, shared = vals
    if any(not val.is_finite() or val < 0 for val in vals) or rejection >= 1:
        raise ValueError('invalid cost or rejection rate')
    per_approval = cost / (1 - rejection) + accepted + shared
    return dict(cost_per_approval_usd=str(per_approval), target_usd='0.50',
                cost_gate_pass=per_approval <= Decimal('.50'), time_target_seconds=300,
                development_authorized_usd='0.00', production_reserve_usd='20.00',
                development_before_storage_usd='3.24')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', type=Path, required=True)
    parser.add_argument('--library', type=Path, default=ROOT / 'library')
    parser.add_argument('operation', choices=('settings', 'correction', 'profile', 'shot', 'matrix'))
    parser.add_argument('input', type=Path)
    args = parser.parse_args()
    data = p.read(args.input)
    catalog = Catalog(args.catalog)
    with closing(catalog.db):
        if args.operation in ('settings', 'correction'):
            result = catalog.settings(data) if args.operation == 'settings' else catalog.correction(data)
        else:
            with ApprovedReferences(args.library) as library:
                if args.operation == 'profile':
                    result = catalog.profile(data, library)
                elif args.operation == 'shot':
                    result = catalog.shot(data['profile_fingerprint'], data['shot'], library)
                else:
                    result = repeatability_matrix(catalog, library, data['cases'], data['repeats'])
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
