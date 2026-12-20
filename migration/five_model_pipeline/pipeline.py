"""Local, offline preparation and operator-driven correction routing."""

import argparse
from decimal import Decimal, InvalidOperation, ROUND_DOWN
import hashlib
import json
from pathlib import Path
import re
import struct
import wave


DURATION = 15
FPS = 25
MODEL_MANIFEST = Path(__file__).with_name('models.json')
DELIVERY = (702, 1248)
ROUTES = {
    'LIP_SYNC': 'musetalk',
    'FACE_TEXTURE': 'taomate_fvsr',
    'RESOLUTION': 'flashvsr_plus',
}
STRUCTURAL = {'IDENTITY_DRIFT', 'BODY_INCONSISTENCY', 'UNNATURAL_MOVEMENT',
              'WRONG_DIALOGUE', 'VOICE_MISMATCH', 'SCENE_INSTABILITY'}
DECISIONS = {'APPROVED_RECIPE', 'REPAIR_CANDIDATE', 'REJECTED_RECIPE'}


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def text(record, field):
    value = record.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{field} is required')
    return value


def manifest():
    return read(MODEL_MANIFEST)['models']


def fingerprint(value):
    canonical = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


def inspect_png(path):
    with path.open('rb') as stream:
        header = stream.read(24)
    if len(header) != 24 or header[:16] != b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR':
        raise ValueError('portrait reference must be a PNG')
    w, h = struct.unpack('>II', header[16:24])
    if w < 736 or h < 1248 or w * 16 != h * 9:
        raise ValueError('portrait reference must be 9:16 and at least 736×1248')
    return {'width': w, 'height': h}


def inspect_wave(path, *, exact):
    try:
        with wave.open(str(path), 'rb') as stream:
            rate, frames = stream.getframerate(), stream.getnframes()
            width, channels = stream.getsampwidth(), stream.getnchannels()
            if (stream.getcomptype() != 'NONE' or width not in (2, 3) or channels != 1
                    or rate <= 0 or frames < 3 * rate):
                raise ValueError('mono 16- or 24-bit PCM WAV of at least three seconds required')
            if exact and (rate != 48000 or frames != DURATION * rate):
                raise ValueError('approved speech must have 720000 samples at 48 kHz')
            remaining = frames
            while remaining:
                block = min(remaining, 65536)
                if len(stream.readframes(block)) != block * width:
                    raise ValueError('WAV data is truncated')
                remaining -= block
    except (wave.Error, EOFError) as exc:
        raise ValueError('invalid PCM WAV') from exc
    return {'sample_rate': rate, 'samples': frames, 'sample_width_bytes': width}


def asset(record, inspect):
    if not isinstance(record, dict):
        raise ValueError('asset must be an object')
    path = Path(text(record, 'path'))
    approval = text(record, 'approval_id')
    expected = text(record, 'sha256')
    if not path.is_file() or not re.fullmatch('[a-f0-9]{64}', expected):
        raise ValueError('an existing asset and its SHA-256 are required')
    media = inspect(path)
    if sha256(path) != expected:
        raise ValueError('asset SHA-256 mismatch')
    return {'sha256': expected, 'approval_id': approval, 'media': media}


def prepare(submission):
    values = {k: text(submission, k) for k in ('shot_id', 'character_id', 'identity_revision', 'prompt', 'dialogue')}
    values['timeline'] = {'seconds': DURATION, 'fps': FPS, 'frames': DURATION * FPS}
    values['delivery'] = {'width': DELIVERY[0], 'height': DELIVERY[1]}
    blockers = ['LONGCAT_15S_ADAPTER_AND_RUNTIME_UNVERIFIED']
    paths = {}
    if submission.get('portrait') is None:
        blockers.append('APPROVED_PORTRAIT_REQUIRED')
    else:
        values['portrait'] = asset(submission['portrait'], inspect_png)
        paths['portrait'] = submission['portrait']['path']
    if submission.get('speech') is not None:
        values['speech'] = asset(submission['speech'], lambda p: inspect_wave(p, exact=True))
        paths['speech'] = submission['speech']['path']
        voice_stage = 'USE_APPROVED_SPEECH'
    else:
        voice_stage = 'qwen3_tts'
        blockers.extend(['QWEN_RUNTIME_UNVERIFIED', 'OPERATOR_APPROVAL_OF_RESULTING_SPEECH_REQUIRED'])
        if submission.get('voice_reference') is None:
            blockers.append('APPROVED_VOICE_REFERENCE_AND_TRANSCRIPT_REQUIRED')
        else:
            reference = submission['voice_reference']
            values['voice_reference'] = asset(reference, lambda p: inspect_wave(p, exact=False))
            values['voice_reference']['transcript'] = text(reference, 'transcript')
            paths['voice_reference'] = reference['path']
    selected = manifest()
    request = {'schema': 'five-model-shot.v1', 'inputs': values, 'voice_stage': voice_stage,
               'generator': selected['longcat'], 'voice_model': selected.get(voice_stage),
               'blockers': blockers}
    return {**request, 'fingerprint': fingerprint(request), 'local_paths': paths,
            'status': 'PREPARED_OFFLINE', 'execution_authorized': False}


def route(video, review):
    if not video.is_file() or sha256(video) != text(review, 'source_sha256'):
        raise ValueError('review must identify the exact candidate bytes')
    evidence = text(review, 'review_id')
    decision = text(review, 'decision')
    if decision not in DECISIONS:
        raise ValueError('review decision is unsupported')
    issues = review.get('issues', [])
    if (not isinstance(issues, list) or any(not isinstance(issue, str) for issue in issues)
            or set(issues) - (ROUTES.keys() | STRUCTURAL | {'OTHER'})):
        raise ValueError('review has an unsupported issue')
    use = review.get('previous_corrections', [])
    if not isinstance(use, list) or any(item not in ROUTES.values() for item in use):
        raise ValueError('invalid correction lineage')
    selection = review.get('correction_issue')
    if selection is not None and (not isinstance(selection, str) or selection not in ROUTES or selection not in issues):
        raise ValueError('correction_issue must be a supported issue present in the review')
    target = review.get('delivery_target') if selection == 'RESOLUTION' else None
    if selection == 'RESOLUTION':
        if not isinstance(target, dict):
            raise ValueError('a larger portrait delivery_target is required for upscaling')
        w, h = target.get('width'), target.get('height')
        if type(w) is not int or type(h) is not int or w <= DELIVERY[0] or w * 16 != h * 9:
            raise ValueError('upscaling target must be larger than native delivery with exact 9:16 geometry')
        target = {'width': w, 'height': h}
    worker = None
    if decision == 'APPROVED_RECIPE' and not issues:
        action = 'KEEP_ORIGINAL'
    elif decision == 'REJECTED_RECIPE' or set(issues) & STRUCTURAL:
        action = 'STOP_FOR_OPERATOR'
    elif decision != 'REPAIR_CANDIDATE' or selection is None:
        action = 'HOLD_FOR_OPERATOR_SELECTION'
    elif ROUTES[selection] in use:
        action = 'STOP_ALREADY_TRIED'
    else:
        worker = ROUTES[selection]
        action = 'PREPARE_SINGLE_CORRECTION'
    value = {'schema': 'five-model-route.v1', 'review_id': evidence, 'decision': decision,
             'source_sha256': review['source_sha256'], 'issues': issues, 'action': action,
             'correction_issue': selection, 'previous_corrections': use, 'model_id': worker,
             'delivery_target': target,
             'model': manifest().get(worker), 'preserve_original': True,
             'preserve_audio_packets_and_timing': True, 'preserve_frame_count_and_fps': True,
             'operator_review_required_after_correction': worker is not None,
             'execution_authorized': False}
    return {**value, 'fingerprint': fingerprint(value)}


def budget(credits, stage_cost, reserve):
    try:
        credits, stage_cost, reserve = map(Decimal, (credits, stage_cost, reserve))
    except InvalidOperation as exc:
        raise ValueError('budget must use decimal amounts') from exc
    if (not all(x.is_finite() for x in (credits, stage_cost, reserve)) or stage_cost <= 0
            or not 0 <= reserve <= credits):
        raise ValueError('credits and reserve must be nonnegative and stage cost positive')
    spendable = credits - reserve
    return {'credits_usd': str(credits), 'reserve_usd': str(reserve),
            'comparable_attempt_cost_usd': str(stage_cost),
            'maximum_same_cost_attempts': int(spendable // stage_cost),
            'approved_video_ceiling_usd': {str(n): str((spendable / n).quantize(Decimal('0.000001'), rounding=ROUND_DOWN))
                                           for n in (20, 30, 40)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    actions.add_parser('models')
    prepare_cmd = actions.add_parser('prepare')
    prepare_cmd.add_argument('submission', type=Path)
    route_cmd = actions.add_parser('route')
    route_cmd.add_argument('candidate', type=Path)
    route_cmd.add_argument('review', type=Path)
    budget_cmd = actions.add_parser('budget')
    budget_cmd.add_argument('--credits', required=True)
    budget_cmd.add_argument('--attempt-cost', required=True)
    budget_cmd.add_argument('--reserve', default='0')
    args = parser.parse_args()
    try:
        if args.action == 'models':
            result = manifest()
        elif args.action == 'prepare':
            result = prepare(read(args.submission))
        elif args.action == 'route':
            result = route(args.candidate, read(args.review))
        else:
            result = budget(args.credits, args.attempt_cost, args.reserve)
    except (ValueError, TypeError, AttributeError, OSError) as exc:
        parser.exit(2, f'BLOCKED: {exc}\n')
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True))


if __name__ == '__main__':
    main()
