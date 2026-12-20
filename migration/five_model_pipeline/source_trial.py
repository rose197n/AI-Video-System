"""Prepare one unapproved source render. Only integrated_video can submit it."""
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path

import pipeline as p


TRIAL = 'fitness-001-portrait-controls'
PARENT = '41355593f6882fa5aa0db9d361d428ea4063980be61b951f6a225ffad10178ca'
ATTENTION = 'b4b27f639f8c3ce880aac24349cec6085316324dfc723d76efca46237856a17f'
DIT = '5c8d9cb700aa9c3447654986cf35df5ce569f26b9316d30b9e3a32cc3c273064'
OPTIONS = {'mask_frame_range': 3, 'ref_img_index': 10, 'mix_steps': 5, 'mix_alpha': 1.0,
           'conditioning': 'isolated_pcm', 'silent_segment_guard_frames': 2}
# Composition metadata for the approved photo only. Never apply this box to another identity.
FRAMING = dict(size=[936, 1664], box=[268, 0, 728, 780],
               sha256='bf8cb83a227c0963c8c8c750f78db6d11b2d8804bd44f640ba7247f18fc5cb83')
GPU_TIMEOUT = 920
CEILING = Decimal('3.40')
FLOOR = Decimal('16.54')  # Proposed exception only. Requires explicit fresh consent.

# Keep the performance direction independent of the subject and the actual words.
PERFORMANCE = (
    'Relaxed eye contact with the phone lens, small spontaneous eye adjustments, '
    'occasional brief soft blinks and a composed expression. Subtle breathing and '
    'slight natural head movement. Steady framing. Consistent skin pores, lip contours, '
    'facial proportions, light direction and soft contact shadows.'
)
SPEECH = ('Quiet, direct speech in sync with the recording. Restrained lip shapes and '
          'small jaw movements. The lips meet gently during pauses.')
REST = ('A quiet listening expression throughout. The lips rest softly together, '
        'jaw relaxed, with subtle breathing and steady attention to the lens.')
SCENE = (
    'One continuous photorealistic head-and-shoulders gym selfie from slightly above. '
    'The woman keeps her natural freckles, brown hair, black headphones and necklace. '
    'The narrow visible background contains stationary gym equipment.'
)


def portrait(image, framing):
    x, y, right, bottom = framing['box']
    if (list(image.size) != framing['size'] or not 0 <= x < right <= image.width
            or not 0 <= y < bottom <= image.height or (right-x)*1248 != (bottom-y)*736):
        raise ValueError('invalid portrait framing for the native bucket')
    return image.crop((x, y, right, bottom))


def clean_speech(path):
    """Use the already isolated voice at the publisher's Whisper sample rate."""
    import numpy as np
    import soundfile
    from scipy.signal import resample_poly
    p.inspect_wave(Path(path), exact=True)
    pcm, rate = soundfile.read(path, dtype='float32')
    voice = resample_poly(pcm, 1, 3)
    if (rate != 48000 or voice.shape != (240000,) or not np.isfinite(voice).all()
            or not 0 < np.max(np.abs(voice)) <= 1):
        raise ValueError('unexpected conditioning waveform')
    return voice, 16000


def directions(path, common):
    """A continuation reuses its first 13 frames. Only newly sampled frames need direction."""
    from longcat15 import JOIN_FRAMES, FRAMES
    voice, rate = clean_speech(path)
    guard = OPTIONS['silent_segment_guard_frames']
    spans = []
    for start, stop in zip((0, *JOIN_FRAMES), (*JOIN_FRAMES, FRAMES)):
        window = voice[max(start-guard, 0)*(rate//25):(stop+guard)*(rate//25)]
        # Only literal digital silence qualifies. Do not gate quiet consonants or breaths.
        quiet = not window.any()
        spans.append(dict(start=start, stop=stop, quiet=quiet,
                          prompt=common + '\n' + (REST if quiet else SPEECH)))
    return spans


def conditioned_sources(runner_bytes, pipeline_bytes):
    """Adapt the existing hash-checked demo in memory. No changes to model layers."""
    from stage5.cp_runner import cp_sources
    runner, pipeline = cp_sources(runner_bytes, pipeline_bytes)
    # Isolated Qwen PCM needs no stem extraction. Keep the original padding, Whisper
    # encoder, temporal slicing, CP audio broadcast and final audio file untouched.
    start = runner.index('    vocal_separator_path = ')
    end = runner.index('    # initialize pipeline', start)
    runner = runner[:start] + '    from source_trial import clean_speech, portrait\n' + runner[end:]
    for before, after in (
        ('speech_array, sr = separate_vocals(vocal_separator, raw_speech_path, duration=audio_process_duration)',
         'speech_array, sr = clean_speech(raw_speech_path)'),
        ('image = load_image(image_path)', "image = portrait(load_image(image_path), input_data['framing'])"),
        ("prompt = input_data['prompt']", "prompt = input_data['segments'][0]['prompt']"),
        ('output_tuple = pipe.generate_avc(', "prompt = input_data['segments'][segment_idx]['prompt']\n        output_tuple = pipe.generate_avc("),
    ):
        if runner.count(before) != 1:
            raise ValueError('unexpected pinned LongCat runner')
        runner = runner.replace(before, after)
    compile(runner, '<portrait controls>', 'exec')
    return runner, pipeline


def trial_command(args):
    out = list(args)
    for flag, expected in [('--mask_frame_range', '0'), ('--ref_img_index', '10'),
                           ('--mix_steps', '4'), ('--mix_alpha', '1.0'),
                           ('--context_parallel_size', '2'), ('--num_segments', '5'),
                           ('--num_inference_steps', '8'), ('--resolution', '720p')]:
        if out.count(flag) != 1 or out[out.index(flag)+1] != expected:
            raise ValueError('unexpected CP2 argument: ' + flag)
    out[out.index('--mask_frame_range')+1] = str(OPTIONS['mask_frame_range'])
    out[out.index('--mix_steps')+1] = str(OPTIONS['mix_steps'])
    return out


def masked_ranks(args, root, seconds):
    import longcat15 as lc
    source = p.read(root/'input.json')
    if p.sha256(source['cond_image']) != FRAMING['sha256']:
        raise ValueError('portrait framing belongs to a different source')
    source.update(framing=FRAMING, segments=directions(source['cond_audio']['person1'], source['prompt']))
    target = root/'conditioned.json'
    with target.open('x', encoding='utf-8') as output:
        json.dump(source, output)
    command = trial_command(args)
    command[command.index('--input_json')+1] = str(target)
    return lc.run_local_ranks(command, root, seconds, portrait_controls=True)


def check_runner(lc, job):
    runner = Path(lc.media.RUNNER)
    module = runner.parent / 'longcat_video/modules/avatar/attention.py'
    if (job['options'] != OPTIONS or p.sha256(module) != ATTENTION
            or p.sha256(module.with_name('longcat_video_dit_avatar.py')) != DIT):
        raise ValueError('unverified reference attention implementation')
    if (job['recipe']['framing'] != FRAMING or
            directions(job['local_paths']['speech'], job['inputs']['prompt']) != job['recipe']['segments']):
        raise ValueError('conditioning changed')
    conditioned_sources(runner.read_bytes(),
                        (runner.parent/'longcat_video/pipeline_longcat_video_avatar.py').read_bytes())
    trial_command(lc.command(Path('/tmp'), 'python'))


def candidate(base):
    import adapters
    job = p.read(base/'video-job.json')
    adapters.verify_job(job)
    voice = p.read(base/'voice-link.json')
    inputs = job['inputs']
    if (job['fingerprint'] != PARENT or voice['dialogue'] != inputs['dialogue']
            or voice['sha256'] != job['fresh_qwen_speech']['raw_sha256']
            or voice['job_fingerprint'] != job['fresh_qwen_speech']['job_fingerprint']
            or any(voice[k] != inputs[k] for k in ('character_id', 'identity_revision'))
            or p.read(base/'timing.json')['sha256'] != inputs['speech']['sha256']):
        raise ValueError('unmatched source video or approved voice')
    for name, path in job['local_paths'].items():
        if p.sha256(path) != inputs[name]['sha256']:
            raise ValueError('changed input: ' + name)
    if inputs['portrait']['sha256'] != FRAMING['sha256']:
        raise ValueError('unbound reference framing')
    inputs.update(shot_id=TRIAL, prompt=SCENE + '\n' + PERFORMANCE)
    job.update(parent_job=PARENT, options=dict(OPTIONS), corrections=[],
               shot_fingerprint=p.fingerprint(inputs), creative_review='UNREVIEWED',
               recipe=dict(performance=PERFORMANCE, scene=SCENE, attention_sha256=ATTENTION, dit_sha256=DIT,
                           adapter_sha256=p.sha256(__file__), cp2_worker_sha256=p.sha256(Path(__file__).with_name('longcat15.py')),
                           framing=FRAMING, segments=directions(job['local_paths']['speech'], inputs['prompt']),
                           native=[736,1248], steps=8, precision='BF16', full_frame_vae=True,
                           conditioning_rate=16000, delivery_audio='original_timed_wav',
                           source='58eb336edc5c8c63389838727e40b8c18434e54e',
                           avatar='acfc628244201fc53fb6fe8a8903c5bac9bdf68f',
                           shared='03b55529b1d1d4045f5fbe14d65c8c6e8116b278',
                           seed=42, parent_profile=p.read(base/'shot.json')['profile_fingerprint']))
    job['fingerprint'] = adapters.shot_fingerprint(job)
    adapters.verify_job(job)
    return job


def admission(directory, job, auth):
    """Require explicit one-job reserve terms and a fresh provider check before submission."""
    from production import ROOT
    if (directory != ROOT/'operator-input'/TRIAL
            or job != candidate(directory.parent/'fitness-001-first-video')
            or (directory/'run.jsonl').exists()):
        raise ValueError('source trial changed or already submitted')
    check = p.read(directory/'preflight.json')
    age = (datetime.now(timezone.utc)-datetime.fromisoformat(check['timestamp'])).total_seconds()
    if (not 0 <= age <= 600 or check['workspace'] != 'nitish-70583' or check['environment'] != 'main'
            or check['tasks'] or check['active_gpu'] or check['image'] != job['runtime']['image_id']
            or check['volume'] != job['runtime']['storage']['volume_id'] or check['read_only'] is not True
            or any(Decimal(check['rates'][k]) > Decimal(v) for k,v in
                   [('gpu_hour_cost_h200','4.99'), ('cpu_hour_cost','0.04730'),
                    ('mem_gib_hour_cost','0.008'), ('egress_gib_cost','0.04'),
                    ('volume_storage_gib_month_cost','0.09')])
            or Decimal(check['paid_spend_limit']) != 0 or Decimal(auth['paid_spend_limit']) != 0
            or Decimal(check['available_credits_usd']) != Decimal(auth['available_credits_usd'])
            or auth['authorization_id'] != TRIAL+'-'+job['fingerprint'][:16]
            or auth.get('explicit_one_job_reserve_usd') != str(FLOOR)
            or Decimal(auth['max_gross_usd']) != CEILING or Decimal(auth['storage_allowance_usd']) < Decimal('.05')
            or auth['deadline_seconds'] != GPU_TIMEOUT):
        raise ValueError('fresh account, cache, price and one-job reserve evidence required')
    return FLOOR


def accounted_reservation(catalog, parent):
    """Count the stopped job once. Usage attribution does not imply invoice settlement."""
    base = parent/'fitness-001-first-video'
    evidence = p.read(base/'provider-222437.json')
    app = 'ap-3PoXk69mDJCL4zbgJInq38'
    status = evidence['app_status'][app]
    prior = catalog.db.execute(
        'SELECT job_sha256, gross_usd FROM worker_claims JOIN qualification_reservations '
        'USING(authorization_id) WHERE authorization_id=?', ('fitness-001-first-video-'+PARENT[:16],)
    ).fetchone()
    if (prior != (PARENT, '2.80') or status['tasks']
            or status['life']['lifecycle']['app_state'] != 'APP_STATE_STOPPED'
            or not any(b['object_id'] == app and b['description'] == 'longcat-15s-'+PARENT[:16]
                       and b['cost'] == '2.45385973' for b in evidence['app_billing'])):
        raise ValueError('unreconciled parent reservation')
    return Decimal(prior[1])


if __name__ == '__main__':
    from production import ROOT
    directory = ROOT/'operator-input'/TRIAL
    job = candidate(directory.parent/'fitness-001-first-video')
    directory.mkdir(exist_ok=True)
    target = directory/'video-job.json'
    if not target.exists():
        with target.open('x', encoding='utf-8') as out:
            json.dump(job, out, indent=2)
    if p.read(target) != job:
        raise ValueError('existing trial differs, preserved unchanged')
    print('Prepared locally, authorization required', job['fingerprint'])
