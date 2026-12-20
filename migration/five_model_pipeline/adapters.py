"""File-based handoffs and isolated workers for the five selected model slots."""

import argparse
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import json
import math
from pathlib import Path
import re
import os
import signal
import struct
import subprocess
import time
import wave

import pipeline as p
from production import CHECKS, Catalog, PRODUCTION_RESERVE, ROOT, VERIFIED_CREDIT_LIMIT, approval


@dataclass(frozen=True)
class Invocation:
    command: tuple
    output: Path
    cwd: Path


def shot_fingerprint(shot):
    return p.fingerprint({k: v for k, v in shot.items() if k not in ('fingerprint', 'local_paths')})


def next_job(shot, *, catalog=None, candidate=None, review=None):
    if shot.get('fingerprint') != shot_fingerprint(shot) or not shot.get('profile_fingerprint'):
        raise ValueError('approved profile-bound shot required')
    if not shot['inputs'].get('portrait'):
        raise ValueError('approved portrait required')
    paths = dict(shot['local_paths'])
    if candidate is None and review is None:
        model = 'longcat' if shot['voice_stage'] == 'USE_APPROVED_SPEECH' else 'qwen3_tts'
        if model == 'qwen3_tts' and not shot['inputs'].get('voice_reference'):
            raise ValueError('approved voice reference required')
        route, options = None, {}
    elif candidate is not None and review is not None and catalog is not None:
        if review.get('shot_fingerprint') != shot['fingerprint'] or not shot['inputs'].get('speech'):
            raise ValueError('correction review must bind the shot and its approved speech')
        route = p.route(candidate, review)
        model = route['model_id']
        if model is None:
            return {'action': route['action'], 'execution_authorized': False}
        if model == 'flashvsr_plus':
            flash_target(route)
        key = shot['correction_configuration_fingerprints'].get(model)
        configuration = catalog.require('correction', key)
        if configuration['model'] != model:
            raise ValueError('correction settings do not match the selected worker')
        parent = catalog.require('review', p.text(review, 'review_fingerprint'))
        if (parent['decision'] != 'REPAIR_CANDIDATE' or parent['name'] != shot['fingerprint']
                or parent['artifact_sha256'] != route['source_sha256'] or parent['issues'] != route['issues']
                or parent['previous_corrections'] != route['previous_corrections']):
            raise ValueError('correction needs the persisted operator repair review and lineage')
        options = {'revision': key, **configuration['options']}
        if model == 'taomate_fvsr':
            reference = review.get('restoration_reference', {})
            approval(reference.get('approval', {}))
            if reference.get('original_portrait_sha256') != shot['inputs']['portrait']['sha256']:
                raise ValueError('TaoMate needs an approved head crop from the bound identity portrait')
            route['restoration_reference'] = p.asset(reference, lambda path: face_crop(path, 512 * options['scale']))
            paths['restoration_reference'] = reference['path']
    else:
        raise ValueError('correction needs one shot-bound review and candidate')
    worker = p.manifest()[model]
    value = dict(schema='five-model-worker-job.v1', model_id=model, model=worker,
                 shot_fingerprint=shot['fingerprint'], inputs=shot['inputs'],
                 voice_language=shot['voice_language'], options=options, route=route,
                 execution_authorized=False, max_production_seconds=300,
                 all_in_approval_budget_usd='0.50', approved=False)
    if model == 'longcat':
        sealed = p.read(ROOT / 'migration/longcat_stage5_cp2/plans/first.local.json')
        if (sealed['fingerprint'] != p.fingerprint({k: v for k, v in sealed.items() if k != 'fingerprint'})
                or sealed['fingerprint'] != worker['benchmark_fingerprint']):
            raise ValueError('sealed LongCat evidence changed')
        value['runtime'] = {k: sealed[k] for k in ('image_id', 'runtime_fingerprint', 'manifest_sha256',
                                                  'manifest_fingerprint', 'files', 'bytes', 'ffmpeg_sha256', 'storage')}
    if route is not None:
        paths['candidate'] = str(candidate)
    return {**value, 'fingerprint': p.fingerprint(value), 'local_paths': paths}


def verify_job(job):
    body = {k: v for k, v in job.items() if k not in ('fingerprint', 'local_paths')}
    if (job.get('schema') != 'five-model-worker-job.v1' or p.fingerprint(body) != job.get('fingerprint')
            or job.get('model') != p.manifest().get(job.get('model_id'))
            or job['model_id'] not in p.manifest() or job['execution_authorized'] is not False):
        raise ValueError('unrecognized or changed worker job')


def stage_input(source, target, digest):
    """Copy just the approved bytes used by this worker, then verify the snapshot."""
    import shutil

    with Path(source).open('rb') as inp, target.open('xb') as out:
        shutil.copyfileobj(inp, out)
    if p.sha256(target) != digest:
        raise ValueError('worker input hash mismatch')


def face_crop(path, size):
    with path.open('rb') as source:
        header = source.read(24)
    if (len(header) != 24 or header[:16] != b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'
            or struct.unpack('>II', header[16:24]) != (size, size)):
        raise ValueError(f'TaoMate needs an approved {size}x{size} PNG head crop')
    return dict(width=size, height=size)


def check_runtime(runtime):
    root = Path(runtime['root']).resolve(strict=True)
    executable = Path(runtime['python']).absolute()
    if not executable.is_file() or not runtime.get('files'):
        raise ValueError('existing isolated runtime and artifact hashes required')
    for name, expected in runtime['files'].items():
        path = root / name
        if (root not in path.resolve().parents or path.is_symlink() or not path.is_file()
                or p.sha256(path) != expected):
            raise ValueError(f'local runtime file failed verification: {name}')
    return root, str(executable)


def flash_geometry(width, height):
    return ((width + 127) // 128 * 128, (height + 127) // 128 * 128)


def flash_target(route):
    value = route['delivery_target']
    width, height = value['width'], value['height']
    if width > 1404 or height > 2496 or width % 2 or height % 2:
        raise ValueError('target outside the proposed 2x crop/scale contract')
    return width, height


def normalize_take(ffmpeg, source, output, *, allow_tail_padding=False):
    """Convert an unapproved take to 48 kHz PCM without cutting or time-stretching speech."""
    metadata = p.inspect_wave(source, exact=False)
    samples, rate = metadata['samples'], metadata['sample_rate']
    if samples > 15 * rate or (samples != 15 * rate and not allow_tail_padding):
        raise ValueError('take duration needs a new reading or explicit quiet-tail padding')
    args = [ffmpeg, '-nostdin', '-loglevel', 'error', '-n', '-i', str(source),
            '-ac', '1', '-ar', '48000', '-c:a', 'pcm_s24le']
    if samples < 15 * rate:
        args += ['-af', 'aresample=48000,apad=whole_len=720000']
    # A raw PCM handoff avoids FFmpeg's WAVE_FORMAT_EXTENSIBLE header, which Python 3.11 cannot read.
    pcm = subprocess.run([*args, '-f', 's24le', 'pipe:1'], check=True, timeout=30, stdout=subprocess.PIPE).stdout
    if len(pcm) != 720000 * 3:
        raise ValueError('normalized audio must contain exactly 720000 samples')
    with output.open('xb') as file, wave.open(file, 'wb') as writer:
        writer.setparams((1, 3, 48000, 0, 'NONE', 'not compressed'))
        writer.writeframes(pcm)
    normalized = p.inspect_wave(output, exact=True)
    return dict(**normalized, sha256=p.sha256(output), original=p.sha256(source),
                tail_padding_seconds=(15 * rate - samples) / rate, creative_review='UNREVIEWED')


def model_command(job, runtime, scratch, *, padded=None):
    """Prepare exact command arguments. Commands use the documented local interfaces."""
    verify_job(job)
    root, python = check_runtime(runtime)
    model = job['model_id']
    options = job['options']
    if model == 'qwen3_tts':
        request = scratch / 'tts.json'
        target = scratch / 'raw-speech.wav'
        checkpoint = root / 'checkpoint'
        if 'checkpoint/config.json' not in runtime['files']:
            raise ValueError('Qwen local checkpoint manifest required')
        with request.open('x', encoding='utf-8') as out:
            json.dump(dict(checkpoint=str(checkpoint), reference=str(scratch / 'voice.wav'),
                           transcript=job['inputs']['voice_reference']['transcript'], text=job['inputs']['dialogue'],
                           language=job['voice_language'], output=str(target)), out)
        return Invocation((python, '-B', str(Path(__file__).with_name('qwen_worker.py')), str(request)), target, root)
    target = scratch / 'corrected.mp4'
    if model == 'musetalk':
        # Upstream uses an internal shell command for frame extraction. Only fixed staged names may reach it.
        if not re.fullmatch(r'/[a-zA-Z0-9_./-]+', str(scratch)):
            raise ValueError('MuseTalk needs a shell-safe private staging directory')
        required = {'scripts/inference.py', 'models/musetalkV15/unet.pth', 'models/musetalkV15/musetalk.json'}
        if not required <= runtime['files'].keys():
            raise ValueError('MuseTalk runtime manifest is incomplete')
        config = scratch / 'musetalk.json'  # JSON is a valid input for OmegaConf's YAML loader.
        with config.open('x', encoding='utf-8') as out:
            json.dump({'shot': dict(video_path=str(scratch / 'source.mp4'), audio_path=str(scratch / 'speech.wav'),
                                   result_name='corrected.mp4')}, out)
        target = scratch / 'results/v15/corrected.mp4'
        command = (python, '-B', str(Path(__file__).with_name('musetalk_worker.py')), '--inference_config', str(config),
                   '--result_dir', str(scratch / 'results'), '--unet_model_path', 'models/musetalkV15/unet.pth',
                   '--unet_config', 'models/musetalkV15/musetalk.json', '--version', 'v15', '--fps', '25',
                   '--extra_margin', str(options['extra_margin']), '--batch_size', str(options['batch_size']))
    elif model == 'taomate_fvsr':
        if not {'infer.py', 'models/TaoMate-FVSR.safetensors'} <= runtime['files'].keys():
            raise ValueError('TaoMate runtime manifest is incomplete')
        command = (python, '-B', 'infer.py', '--input', str(scratch / 'source.mp4'),
                   '--audio', str(scratch / 'speech.wav'), '--output', str(target),
                   '--model-dir', str(root / 'models'), '--offline', '--reference', str(scratch / 'face.png'),
                   '--scale', str(options['scale']))
        if runtime.get('pose_python'):
            command += ('--pose-python', runtime['pose_python'])
    elif model == 'flashvsr_plus':
        if 'inference/run_stream.py' not in runtime['files'] or padded is None:
            raise ValueError('FlashVSR+ needs pinned source and a padded portrait')
        width, height = flash_geometry(702, 1248)
        command = (python, '-B', '-m', 'inference.run_stream', '--mode', 'turbo', '--input', str(padded),
                   '--output', str(target), '--width', str(width * 2), '--height', str(height * 2),
                   '--temporal-compression', str(options['temporal_compression']),
                   '--attn-kernel', 'triton_block_sparse', '--max-frames', '375')
    else:
        raise ValueError('LongCat uses its dedicated existing-image worker')
    return Invocation(command, target, root)


def mux_correction(ffmpeg, job, source, candidate, delivery):
    """Replace only the video stream and preserve the exact source audio packets."""
    from longcat15 import inspect_video
    from stage5.evaluate import audio_fingerprint

    assert_worker_timeline(source, (702, 1248), cropped=True)
    geometry = tuple(x * 2 for x in flash_geometry(702, 1248)) if job['model_id'] == 'flashvsr_plus' else (702, 1248)
    assert_worker_timeline(candidate, geometry)
    args = [ffmpeg, '-nostdin', '-loglevel', 'error', '-n', '-i', str(candidate), '-i', str(source),
            '-map', '0:v:0', '-map', '1:a:0', '-c:a', 'copy']
    if job['model_id'] == 'flashvsr_plus':
        width, height = flash_target(job['route'])
        padded_width, padded_height = flash_geometry(702, 1248)
        # Align input chroma offsets to even pixels, then undo their doubled offsets.
        left = ((padded_width - 702) // 4) * 2
        top = ((padded_height - 1248) // 4) * 2
        args += ['-vf', f'crop=1404:2496:{left * 2}:{top * 2},scale={width}:{height}:flags=lanczos',
                 '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p']
    else:
        width, height = 702, 1248
        args += ['-c:v', 'copy']
    subprocess.run([*args, '-movflags', '+faststart', str(delivery)], check=True, timeout=45)
    value = inspect_video(delivery, (width, height))
    if audio_fingerprint(source) != audio_fingerprint(delivery):
        raise ValueError('CORRECTION_CHANGED_AUDIO_PACKETS_OR_TIMING')
    return value


def assert_worker_timeline(path, geometry, *, cropped=False):
    """Require one decoded 25 FPS frame at each original PTS before accepting a correction."""
    import av

    with av.open(str(path)) as clip:
        if len(clip.streams.video) != 1:
            raise ValueError('correction must return one video stream')
        video = clip.streams.video[0]
        if cropped:
            video.codec_context.flags |= av.codec.context.Flags.UNALIGNED
        index = 0
        for index, frame in enumerate(clip.decode(video=0), 1):
            if ((frame.width, frame.height) != geometry or frame.pts is None or
                    abs(frame.pts * frame.time_base - Fraction(index - 1, 25)) > Fraction(1, 1000)):
                raise ValueError(f'correction media frame geometry or PTS differs at frame {index - 1}')
        if index != 375:
            raise ValueError(f'correction must preserve 375 frames, got {index}')


def admit_review(catalog, job, candidate, technical, review):
    """Persist a human decision on a specific checked artifact, with no auto-approval."""
    verify_job(job)
    evidence = approval(review['approval'])
    digest = p.sha256(candidate)
    if (review.get('job_fingerprint') != job['fingerprint'] or review.get('source_sha256') != digest
            or technical.get('sha256') != digest):
        raise ValueError('review must bind the exact job and checked output')
    if job['route'] is not None and (technical.get('parent_sha256') != job['route']['source_sha256']
                                    or technical.get('parent_audio_preserved') is not True):
        raise ValueError('correction review requires verified parent bytes and original encoded audio')
    decision = review.get('decision')
    if decision not in p.DECISIONS:
        raise ValueError('unsupported creative review decision')
    passed = review.get('checks', {})
    if decision == 'APPROVED_RECIPE' and (set(passed) != set(CHECKS) or any(v is not True for v in passed.values())
            or technical.get('frames') != 375 or technical.get('fps') != 25
            or technical.get('audio_seconds') != 15):
        raise ValueError('explicit creative checks and verified 15-second media are required')
    prior = job['route']['previous_corrections'] + [job['model_id']] if job['route'] else []
    return catalog.record('review', job['shot_fingerprint'], dict(
        job_fingerprint=job['fingerprint'], decision=decision, approval=evidence, checks=passed,
        artifact_sha256=digest, technical=technical, issues=review.get('issues', []), previous_corrections=prior))


def run_offline_command(invocation, seconds, bounded, *, scratch=None, ffmpeg=None):
    """Run one prepared local worker through the caller's isolated bounded process runner."""
    started = time.monotonic()
    env = {key: os.environ[key] for key in ('PATH', 'LD_LIBRARY_PATH', 'CUDA_VISIBLE_DEVICES') if key in os.environ}
    env.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1')
    if ffmpeg is not None:
        tools = scratch / 'bin'
        tools.mkdir()
        (tools / 'ffmpeg').symlink_to(Path(ffmpeg).resolve(strict=True))
        env['PATH'] = str(tools) + os.pathsep + env.get('PATH', os.defpath)
        env['IMAGEIO_FFMPEG_EXE'] = str(Path(ffmpeg).resolve(strict=True))
    bounded(invocation.command, seconds, cwd=invocation.cwd, env=env)
    if not invocation.output.is_file() or invocation.output.stat().st_size == 0:
        raise ValueError('WORKER_DID_NOT_PRODUCE_CANDIDATE')
    return dict(output=str(invocation.output), sha256=p.sha256(invocation.output),
                elapsed_seconds=time.monotonic() - started, creative_review='UNREVIEWED')


def bounded_worker(command, seconds, *, cwd, env):
    """Terminate the whole local process group on success, failure or timeout."""
    if not math.isfinite(seconds) or seconds <= 0 or os.name != 'posix':
        raise ValueError('bounded Linux worker and positive deadline required')
    with subprocess.Popen(command, cwd=cwd, env=env, start_new_session=True,
                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as child:
        try:
            if child.wait(timeout=seconds):
                raise ValueError(f'WORKER_EXIT_{child.returncode}')
        except subprocess.TimeoutExpired as exc:
            raise ValueError('WORKER_DEADLINE_EXCEEDED') from exc
        finally:
            for action in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(child.pid, action)
                except ProcessLookupError:
                    break
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    continue


def authorize_worker(job, runtime, consent, *, now=None, startup_seconds=120, reserve=PRODUCTION_RESERVE):
    """Local admission for a controller. It is not a provider spending guarantee."""
    verify_job(job)
    if reserve != PRODUCTION_RESERVE:
        from source_trial import FLOOR, TRIAL, OPTIONS
        if (reserve != FLOOR or job.get('model_id') != 'longcat'
                or job.get('inputs', {}).get('shot_id') != TRIAL or job.get('options') != OPTIONS
                or consent.get('explicit_one_job_reserve_usd') != str(FLOOR)):
            raise ValueError('no explicit reserve authorization for this source trial')
    approval(consent['approval'])
    p.text(consent, 'authorization_id')
    now = now or datetime.now(timezone.utc)
    expiry = datetime.fromisoformat(consent['expires_at'].replace('Z', '+00:00'))
    try:
        ceiling, projected, credits, storage = [Decimal(consent[k]) for k in
            ('max_gross_usd', 'projected_gross_usd', 'available_credits_usd', 'storage_allowance_usd')]
    except InvalidOperation as exc:
        raise ValueError('invalid qualification budget') from exc
    seconds = consent['deadline_seconds']
    if (consent.get('purpose') != 'QUALIFICATION' or type(consent.get('attempts')) is not int or consent['attempts'] != 1
            or consent.get('job_fingerprint') != job['fingerprint']
            or consent.get('runtime_fingerprint') != p.fingerprint(runtime)
            or consent.get('runtime_and_license_reviewed') is not True
            or type(seconds) is not int or not 0 < seconds <= 1520 or expiry.tzinfo is None
            or (expiry - now).total_seconds() <= seconds
            or any(not value.is_finite() for value in (ceiling, projected, credits, storage))
            or not 0 < projected <= ceiling <= min(credits, VERIFIED_CREDIT_LIMIT) - reserve - storage
            or storage < 0):
        raise ValueError('missing exact qualification authorization or production reserve would be exposed')
    if job['model_id'] == 'longcat':
        # Use the sealed two-H200 all-allocation rate and reserve startup, cleanup and output overhead.
        # Only the launcher can supply its actual Modal startup_timeout. The
        # existing offline worker and callers retain the 120-second reserve.
        if type(startup_seconds) is not int or not 1 <= startup_seconds <= 120:
            raise ValueError('Invalid LongCat startup bound')
        scenario = Decimal('12.21720') * (seconds + startup_seconds + 30) / 3600 + Decimal('0.014')
        if scenario > projected:
            raise ValueError('LongCat budget does not cover the bounded allocation scenario')
    return seconds


def execute_worker(job, runtime, scratch, ffmpeg, consent, *, catalog, bounded=bounded_worker):
    """One local handoff for a qualified, provisioned offline controller. No cloud operations."""
    # The surrounding controller must provide the durable catalog and a network-isolated worker.
    seconds = authorize_worker(job, runtime, consent)
    deadline = time.monotonic() + seconds
    model = job['model_id']
    if model != 'longcat':
        from runtime_gate import require_receipt

        require_receipt(runtime, model)
    scratch = scratch.resolve(strict=True)
    # A newly staged directory is required, so a failed or partial output cannot be reused as another attempt.
    if any(scratch.iterdir()):
        raise ValueError('worker scratch must be empty')
    margin = (min(Decimal(consent['available_credits_usd']), VERIFIED_CREDIT_LIMIT)
              - PRODUCTION_RESERVE - Decimal(consent['storage_allowance_usd']))
    catalog.claim_worker(consent['authorization_id'], job['fingerprint'],
                         max_gross=Decimal(consent['max_gross_usd']), qualification_limit=margin)
    (scratch / 'attempt.claim').open('x').close()
    if model == 'longcat':
        if runtime != job['runtime']:
            raise ValueError('LongCat requires the sealed image and existing read-only Volume')
        from longcat15 import generate

        return generate(job, scratch, deadline)
    paths = job['local_paths']
    if model == 'qwen3_tts':
        stage_input(paths['voice_reference'], scratch / 'voice.wav', job['inputs']['voice_reference']['sha256'])
        invocation = model_command(job, runtime, scratch)
        value = run_offline_command(invocation, max(0, deadline - time.monotonic()), bounded)
        timing = p.inspect_wave(invocation.output, exact=False)
        return dict(**value, provider='qwen3_tts', speech=timing, job_fingerprint=job['fingerprint'],
                    dialogue_sha256=p.fingerprint(job['inputs']['dialogue']),
                    reference_voice_sha256=job['inputs']['voice_reference']['sha256'])
    if (not Path(ffmpeg).is_file() or Path(ffmpeg).resolve() != Path(runtime['ffmpeg']).resolve()
            or p.sha256(ffmpeg) != runtime.get('ffmpeg_sha256')):
        raise ValueError('pinned media tools required')
    from longcat15 import inspect_video

    source = scratch / 'source.mp4'
    stage_input(paths['candidate'], source, job['route']['source_sha256'])
    stage_input(paths['speech'], scratch / 'speech.wav', job['inputs']['speech']['sha256'])
    p.inspect_wave(scratch / 'speech.wav', exact=True)
    inspect_video(source, (702, 1248), crop=True)
    if model == 'taomate_fvsr':
        stage_input(paths['restoration_reference'], scratch / 'face.png', job['route']['restoration_reference']['sha256'])
        face_crop(scratch / 'face.png', 512 * job['options']['scale'])
    padded = None
    if model == 'flashvsr_plus':
        padded = scratch / 'padded.mkv'
        width, height = flash_geometry(702, 1248)
        left, top = ((width - 702) // 4) * 2, ((height - 1248) // 4) * 2
        remaining = deadline - time.monotonic()
        subprocess.run([ffmpeg, '-nostdin', '-loglevel', 'error', '-n', '-flags', '+unaligned', '-i', str(source),
                        '-an', '-vf', f'pad={width}:{height}:{left}:{top}:color=black',
                        '-c:v', 'ffv1', str(padded)], check=True, timeout=min(45, remaining))
    invocation = model_command(job, runtime, scratch, padded=padded)
    interval = deadline - time.monotonic() - 45
    if interval <= 0:
        raise ValueError('insufficient time for correction and validation')
    worker = run_offline_command(invocation, interval, bounded, scratch=scratch, ffmpeg=ffmpeg)
    final = mux_correction(ffmpeg, job, source, invocation.output, scratch / 'delivery.mp4')
    if time.monotonic() >= deadline:
        raise ValueError('correction exceeded its deadline')
    final.update(parent_sha256=job['route']['source_sha256'], parent_audio_preserved=True)
    return {'delivery': final, 'worker': worker, 'creative_review': 'UNREVIEWED'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = parser.add_subparsers(dest='task', required=True)
    plan = tasks.add_parser('next')
    plan.add_argument('shot', type=Path)
    plan.add_argument('--catalog', type=Path)
    plan.add_argument('--candidate', type=Path)
    plan.add_argument('--review', type=Path)
    review = tasks.add_parser('review')
    for key in ('catalog', 'job', 'candidate', 'decision'):
        review.add_argument(key, type=Path)
    review.add_argument('--parent', type=Path)
    audio = tasks.add_parser('normalize-take')
    audio.add_argument('ffmpeg')
    audio.add_argument('source', type=Path)
    audio.add_argument('output', type=Path)
    audio.add_argument('--allow-tail-padding', action='store_true')
    args = parser.parse_args()
    if args.task == 'next':
        shot = p.read(args.shot)
        evidence = p.read(args.review) if args.review else None
        if args.catalog is None:
            result = next_job(shot, candidate=args.candidate, review=evidence)
        else:
            catalog = Catalog(args.catalog)
            with closing(catalog.db):
                result = next_job(shot, catalog=catalog, candidate=args.candidate, review=evidence)
    elif args.task == 'normalize-take':
        result = normalize_take(args.ffmpeg, args.source, args.output, allow_tail_padding=args.allow_tail_padding)
    else:
        from longcat15 import inspect_video

        job = p.read(args.job)
        verify_job(job)
        if job['model_id'] == 'qwen3_tts':
            raise ValueError('approve the listening take via the shot speech binding')
        target = job['route']['delivery_target'] if job['route'] else None
        geometry = (target['width'], target['height']) if target else (702, 1248)
        technical = inspect_video(args.candidate, geometry, crop=job['model_id'] == 'longcat')
        if job['route'] is not None:
            from stage5.evaluate import audio_fingerprint

            expected = job['route']['source_sha256']
            if (args.parent is None or p.sha256(args.parent) != expected
                    or audio_fingerprint(args.parent) != audio_fingerprint(args.candidate)):
                raise ValueError('correction review requires the matching parent video and unchanged audio')
            technical.update(parent_sha256=expected, parent_audio_preserved=True)
        catalog = Catalog(args.catalog)
        with closing(catalog.db):
            result = admit_review(catalog, job, args.candidate, technical, p.read(args.decision))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
