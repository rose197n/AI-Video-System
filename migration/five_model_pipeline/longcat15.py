"""15-second worker candidate for the existing LongCat CP2 runtime image."""

from fractions import Fraction
from contextlib import ExitStack
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from pipeline import inspect_wave, sha256

# Stage 5 uses the same package at /opt inside its runtime. This path is for local validation.
LOCAL_CP2 = Path(__file__).resolve().parents[1] / 'longcat_stage5_cp2'
if LOCAL_CP2.is_dir():
    sys.path.insert(0, str(LOCAL_CP2))
    sys.path.append(str(LOCAL_CP2.parents[1]))
from stage5 import cp_runner, media, profile_runner, ranks

SEGMENTS = 5
FRAMES = 375
NATIVE_MAX = 93 + (SEGMENTS - 1) * (93 - 13)
JOIN_FRAMES = tuple(93 + i * 80 for i in range(SEGMENTS - 1))
CROP = 'crop=702:1248:16:0:exact=1,trim=end_frame=375,setpts=PTS-STARTPTS'


class FiveSegmentTimer(profile_runner.PhaseTimer):
    """Reuse Stage 5 timing events and validate the additional continuation."""

    def start_segment(self, segment):
        if segment < SEGMENTS:
            return super().start_segment(segment)
        if segment != SEGMENTS or self.segment != SEGMENTS - 1 or self.open_key is not None:
            raise ValueError('PROFILE_SEGMENT_ORDER')
        self.segment = segment
        self.steps[segment] = 0
        self.begin('conditioning')

    def finish(self):
        if self.segment != SEGMENTS or self.steps.get(SEGMENTS) != 8:
            raise ValueError('MISSING_FIFTH_SEGMENT')
        last = {name: self.spans.pop((SEGMENTS, name)) for name in profile_runner.PER_SEGMENT}
        self.steps.pop(SEGMENTS)
        try:
            receipt = super().finish()  # The original CUDA barrier also resolves segment five's events.
        finally:
            self.steps[SEGMENTS] = 8
            self.spans.update({(SEGMENTS, name): span for name, span in last.items()})
        entry = dict(index=SEGMENTS, denoising_steps=8)
        for name, span in last.items():
            wall = (span.stop_ns - span.start_ns) / 1e9
            cuda = span.start_event.elapsed_time(span.stop_event) / 1000
            if not all(math.isfinite(v) and v >= 0 for v in (wall, cuda)):
                raise ValueError('INVALID_FIFTH_SEGMENT_TIMING')
            entry[name] = dict(wall_seconds=wall, cuda_seconds=cuda)
        receipt['segments'].append(entry)
        return receipt


def command(job, executable):
    args = ranks.cp_command(media.runner_command(job, executable))
    index = args.index('--num_segments') + 1
    if args[index] != '4':
        raise ValueError('LONGCAT_BASE_COMMAND_CHANGED')
    args[index] = str(SEGMENTS)
    return args


def run_rank():
    import torch

    rank = int(os.environ['RANK'])
    if rank not in (0, 1) or os.environ.get('LOCAL_RANK') != str(rank) or os.environ.get('WORLD_SIZE') != '2':
        raise ValueError('CP_RANK_CONTRACT_INVALID')
    cp = cp_runner.ContextParallel(torch, rank, Path(os.environ['LONGCAT_CP_RENDEZVOUS']))
    shared = profile_runner.SHARED if rank == 0 else ('model_load',)
    try:
        sources = cp_runner.cp_sources
        if os.environ.get('LONGCAT_PORTRAIT_CONTROLS') == '1':
            from source_trial import conditioned_sources
            sources = conditioned_sources
        profile_runner.run(Path(sys.argv[1]), sources=sources,
                           timing=FiveSegmentTimer(shared=shared), bindings={'_stage5_cp': cp},
                           receipt_extra={'rank': rank, 'full_frame_decodes': cp.decodes})
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()


def run_local_ranks(args, job, seconds, *, portrait_controls=False):
    rendezvous = job / 'nccl-rendezvous'
    if rendezvous.exists():
        raise ValueError('RENDEZVOUS_ALREADY_EXISTS')
    paths = [job / f'rank{rank}.json' for rank in (0, 1)]
    logs = [job / f'rank{rank}.log' for rank in (0, 1)]
    workers = []
    environment = {k: os.environ[k] for k in ('PATH', 'PYTHONPATH', 'LD_LIBRARY_PATH', 'CUDA_VISIBLE_DEVICES',
        'NVIDIA_VISIBLE_DEVICES', 'NVIDIA_DRIVER_CAPABILITIES') if k in os.environ}
    environment.update(NCCL_SOCKET_IFNAME='=lo', NCCL_IB_DISABLE='1', HF_HUB_OFFLINE='1',
                       TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1',
                       OMP_NUM_THREADS='4', TMPDIR=str(job), HF_HOME=str(job / 'hf'))
    if portrait_controls:
        environment['LONGCAT_PORTRAIT_CONTROLS'] = '1'
    deadline = time.monotonic() + seconds
    with ExitStack() as stack:
        try:
            for rank, (receipt, log) in enumerate(zip(paths, logs)):
                out = stack.enter_context(log.open('xb'))
                env = dict(environment, RANK=str(rank), LOCAL_RANK=str(rank), WORLD_SIZE='2',
                           LONGCAT_CP_RENDEZVOUS=str(rendezvous))
                invocation = [*args[:3], str(Path(__file__).resolve()), str(receipt), *args[4:]]
                workers.append(subprocess.Popen(invocation, cwd=job, env=env, stdout=out, stderr=subprocess.STDOUT))
            while True:
                status = [process.poll() for process in workers]
                for rank, code in enumerate(status):
                    if code not in (0, None):
                        raise ValueError(ranks.failure_code(rank, code, logs[rank]))
                if status == [0, 0]:
                    break
                if time.monotonic() >= deadline:
                    raise ValueError('15S_CP_RANK_DEADLINE_EXCEEDED')
                time.sleep(.1)
        finally:
            ranks.stop_ranks(workers)
    values = []
    for rank, path in enumerate(paths):
        if not 0 < path.stat().st_size < 16384:
            raise ValueError('RANK_RECEIPT_SIZE_INVALID')
        value = json.loads(path.read_text())
        if (value['rank'] != rank or value['runner_sha256'] != media.RUNNER_SHA
                or value['pipeline_sha256'] != profile_runner.PIPELINE_SHA
                or [s['index'] for s in value['segments']] != list(range(1, SEGMENTS + 1))
                or any(s['denoising_steps'] != 8 for s in value['segments'])
                or len(value['full_frame_decodes']) != SEGMENTS
                or any(x['shape'] != [1, 3, 93, 1248, 736] or x['decoded_here'] is not (rank == 0)
                       for x in value['full_frame_decodes'])):
            raise ValueError('INCOMPLETE_15S_RANK_RECEIPT')
        values.append(value)
    if any(values[0][k] != values[1][k] for k in ('timed_runner_sha256', 'timed_pipeline_sha256')):
        raise ValueError('RANK_SOURCE_MISMATCH')
    return values


def verify_cached_models(plan):
    from preflight.step3c4.models import manifest
    from stage4.verifier import verify

    config = Path('/opt/step3c4/models.json')
    runtime = plan['runtime']
    if sha256(config) != runtime['manifest_sha256']:
        raise ValueError('MODEL_MANIFEST_CHANGED')
    actual = verify('/models', manifest(config))
    expected = dict(schema='longcat.models.v1', verified=True, files=runtime['files'], bytes=runtime['bytes'],
                    manifest_fingerprint=runtime['manifest_fingerprint'])
    if actual != expected:
        raise ValueError('MODEL_CACHE_VERIFICATION_FAILED')
    return actual


def inspect_video(path, geometry, *, frames=(FRAMES, FRAMES), crop=False):
    import av

    with av.open(str(path), format='mp4') as container:
        if len(container.streams.video) != 1 or len(container.streams.audio) != 1:
            raise ValueError('ONE_VIDEO_AND_AUDIO_REQUIRED')
        video, audio = container.streams.video[0], container.streams.audio[0]
        if crop:
            video.codec_context.flags |= av.codec.context.Flags.UNALIGNED
        if (video.codec_context.name != 'h264' or video.average_rate != Fraction(25)
                or audio.codec_context.sample_rate != 48000 or audio.codec_context.channels != 1
                or video.start_time is None or audio.start_time is None or audio.duration is None):
            raise ValueError('VIDEO_OR_AUDIO_FORMAT_MISMATCH')
        video_start, audio_start = video.start_time * video.time_base, audio.start_time * audio.time_base
        duration = audio.duration * audio.time_base
        delta = audio_start - video_start
        if abs(delta) > Fraction(1, 25) or abs(duration - 15) > Fraction(1, 1000):
            raise ValueError('AV_TIMELINE_MISMATCH')
        count = 0
        for count, frame in enumerate(container.decode(video=0), 1):
            if (frame.width, frame.height) != geometry:
                raise ValueError(f'FRAME_GEOMETRY_INVALID_{frame.width}x{frame.height}')
            if frame.pts is None or abs(frame.pts * frame.time_base - video_start - Fraction(count - 1, 25)) > Fraction(1, 1000):
                raise ValueError(f'FRAME_TIMESTAMPS_INVALID_AT_{count}')
        if not frames[0] <= count <= frames[1]:
            raise ValueError(f'FRAME_COUNT_INVALID_{count}')
    with av.open(str(path), format='mp4') as container:
        if sum(frame.samples for frame in container.decode(audio=0)) < 720000:
            raise ValueError('INCOMPLETE_AUDIO_DECODE')
    return dict(width=geometry[0], height=geometry[1], frames=count, fps=25,
                audio_seconds=float(duration), av_start_delta_seconds=float(delta), sha256=sha256(path))


def delivery_command(ffmpeg, native, speech, delivery):
    # A timestamp-only stream copy can retain a B-frame beyond frame 375.
    # Trim decoded frames and encode losslessly; retain the original native bitstream separately.
    return [ffmpeg, '-nostdin', '-loglevel', 'error', '-n', '-i', str(native), '-i', str(speech),
            '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'libx264', '-preset', 'veryfast',
            '-threads', '4', '-crf', '0', '-vf', CROP, '-c:a', 'aac', '-movflags', '+faststart', str(delivery)]


def generate(plan, job, deadline, *, verify_models=verify_cached_models, run_model=run_local_ranks):
    """Invoke from a separately authorized bounded controller with a read-only /models mount.

    The caller supplies credential-free model verification and bounded rank execution.
    This worker cannot allocate a resource or start a provider session.
    """
    paths = plan['local_paths']
    paths = {k: Path(paths[k]) for k in ('portrait', 'speech')}
    for kind, file, size, target in (
        ('portrait', paths['portrait'], media.ASSETS['reference.png'], job / 'reference.png'),
        ('speech', paths['speech'], 720000 * 3 + 65536, job / 'speech.wav'),
    ):
        if not file.is_file() or file.stat().st_size > size:
            raise ValueError('LONGCAT_INPUT_SIZE_INVALID')
        with file.open('rb') as source, target.open('xb') as output:
            shutil.copyfileobj(source, output)
        if target.stat().st_size > size or sha256(target) != plan['inputs'][kind]['sha256']:
            raise ValueError('LONGCAT_INPUT_HASH_MISMATCH')
    from pipeline import inspect_png

    media.decode_reference(job / 'reference.png', inspect_png(job / 'reference.png'))
    inspect_wave(job / 'speech.wav', exact=True)
    if sha256(media.RUNNER) != media.RUNNER_SHA:
        raise ValueError('LONGCAT_SOURCE_HASH_MISMATCH')
    ffmpeg = media.check_tools(plan['runtime']['ffmpeg_sha256'])
    probe = subprocess.check_output(['ffprobe', '-v', 'quiet', '-print_format', 'json',
                                     '-show_entries', 'format=duration', str(job / 'speech.wav')], timeout=10)
    if Fraction(json.loads(probe)['format']['duration']) != 15:
        raise ValueError('AUDIO_PROBE_MISMATCH')
    verification = verify_models(plan)
    with (job / 'input.json').open('x', encoding='utf-8') as output:
        json.dump(dict(prompt=plan['inputs']['prompt'], cond_image=str(job / 'reference.png'),
                       cond_audio={'person1': str(job / 'speech.wav')}), output)
    remaining = deadline - time.monotonic()
    if remaining <= 30:
        raise ValueError('INSUFFICIENT_TIME_FOR_GENERATION_AND_EXPORT')
    timings = run_model(command(job, sys.executable), job, remaining - 30)
    raw = job / f'native/video_continue_{SEGMENTS}.mp4'
    native = job / 'native.mp4'
    if native.exists():
        raise ValueError('NATIVE_OUTPUT_ALREADY_EXISTS')
    raw.rename(native)
    native_info = inspect_video(native, (736, 1248), frames=(FRAMES, NATIVE_MAX))
    delivery = job / 'delivery.mp4'
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ValueError('DELIVERY_DEADLINE_EXCEEDED')
    subprocess.run(delivery_command(ffmpeg, native, job / 'speech.wav', delivery), check=True, timeout=remaining)
    receipt = dict(native=native_info, delivery=inspect_video(delivery, (702, 1248), crop=True),
                   joins=JOIN_FRAMES, timings=timings, verification=verification, creative_review='UNREVIEWED')
    if native.stat().st_size + delivery.stat().st_size > media.OUTPUT_LIMIT:
        raise ValueError('15S_OUTPUT_TRANSFER_CAP_EXCEEDED')
    if time.monotonic() >= deadline:
        raise ValueError('DELIVERY_DEADLINE_EXCEEDED')
    return receipt


if __name__ == '__main__':
    run_rank()
