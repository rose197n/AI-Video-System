"""Prepare the first integrated quality test with the original portrait and fresh Qwen speech."""

import argparse
from contextlib import closing
import json
from pathlib import Path

import adapters
import pipeline as p
from production import ApprovedReferences, Catalog, ROOT, approval

ARCHIVE = ROOT / 'migration/longcat_stage5_first/plans/first.local.json'
ARCHIVE_SHA256 = '4d3275a114fa18ad1f6d20c3429961e71cbae9baf5ef9303e1d8db2ea4e4db13'
SHOT_ID = 'fitness-001-integrated-quality-01'


def original():
    if p.sha256(ARCHIVE) != ARCHIVE_SHA256:
        raise ValueError('historical portrait and script evidence changed')
    plan = p.read(ARCHIVE)['operator_inputs']
    return dict(portrait_sha256=plan['assets']['reference.png']['sha256'],
                excluded_speech_sha256=plan['assets']['speech.wav']['sha256'],
                dialogue=plan['operator']['dialogue'], scene=plan['operator']['prompt'])


def prepare_voice(catalog, library, profile):
    source = original()
    shot = catalog.shot(profile, dict(shot_id=SHOT_ID, dialogue=source['dialogue'], scene=source['scene']), library)
    voice = shot['inputs'].get('voice_reference')
    if shot['inputs']['portrait']['sha256'] != source['portrait_sha256']:
        raise ValueError('first integrated test must use the original sealed portrait bytes')
    if voice is None or voice['sha256'] == source['excluded_speech_sha256']:
        raise ValueError('an approved speaker reference recording other than the previous ElevenLabs track is required')
    voice_job = adapters.next_job(shot)
    if voice_job['model_id'] != 'qwen3_tts':
        raise ValueError('first integrated test requires a fresh Qwen job')
    return voice_job


def prepare_video(catalog, library, profile, qwen_receipt, raw_take, approved_take, normalization, evidence):
    """Advance only with a new Qwen receipt and a reviewed, exact-length normalized take."""
    source = original()
    voice_job = prepare_voice(catalog, library, profile)
    voice = voice_job['inputs']['voice_reference']['sha256']
    approved = approval(evidence)
    raw_hash, final_hash = p.sha256(raw_take), p.sha256(approved_take)
    if source['excluded_speech_sha256'] in (raw_hash, final_hash):
        raise ValueError('previous ElevenLabs audio is excluded from this integrated test')
    if (qwen_receipt.get('job_fingerprint') != voice_job['fingerprint'] or qwen_receipt.get('provider') != 'qwen3_tts'
            or qwen_receipt.get('dialogue_sha256') != p.fingerprint(source['dialogue'])
            or qwen_receipt.get('reference_voice_sha256') != voice or qwen_receipt.get('sha256') != raw_hash
            or normalization.get('original') != raw_hash or normalization.get('sha256') != final_hash):
        raise ValueError('fresh Qwen output, exact original dialogue and normalized-take provenance must match')
    p.inspect_wave(approved_take, exact=True)
    speech = dict(path=str(approved_take), sha256=final_hash, approval=approved,
                  approval_id=p.fingerprint(dict(job=voice_job['fingerprint'], audio=final_hash, approval=approved)),
                  dialogue=source['dialogue'], voice_sha256=voice)
    shot = catalog.shot(profile, dict(shot_id=SHOT_ID, dialogue=source['dialogue'], scene=source['scene'], speech=speech), library)
    job = adapters.next_job(shot)
    job['fresh_qwen_speech'] = dict(job_fingerprint=voice_job['fingerprint'], raw_sha256=raw_hash,
                                    normalized_sha256=final_hash, reference_voice_sha256=voice)
    job['fingerprint'] = p.fingerprint({k: v for k, v in job.items() if k not in ('fingerprint', 'local_paths')})
    return {'shot': shot, 'job': job}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', type=Path, required=True)
    parser.add_argument('--library', type=Path, default=ROOT / 'library')
    parser.add_argument('--profile', required=True)
    phases = parser.add_subparsers(dest='phase', required=True)
    phases.add_parser('voice')
    video = phases.add_parser('video')
    for name in ('qwen_receipt', 'raw_take', 'approved_take', 'normalization', 'approval'):
        video.add_argument(name, type=Path)
    args = parser.parse_args()
    catalog = Catalog(args.catalog)
    with closing(catalog.db), ApprovedReferences(args.library) as library:
        if args.phase == 'voice':
            result = prepare_voice(catalog, library, args.profile)
        else:
            result = prepare_video(catalog, library, args.profile, p.read(args.qwen_receipt), args.raw_take,
                                   args.approved_take, p.read(args.normalization), p.read(args.approval))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
