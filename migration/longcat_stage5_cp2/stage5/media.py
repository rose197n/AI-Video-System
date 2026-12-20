"""Pinned runner arguments and stream-copy delivery checks."""
from fractions import Fraction
import hashlib
from pathlib import Path
import shutil
import subprocess

RUNNER = '/opt/LongCat-Video/run_demo_avatar_single_audio_to_video.py'
RUNNER_SHA = '4a8abbf73385af5369399b18046325b8d322ba8a7998df34e92095d2dad21fa8'
ASSETS = {'reference.png': 32 * 1024**2, 'speech.wav': 2 * 1024**2}
OUTPUTS = ('native.mp4', 'delivery.mp4')
CHUNK = 256 * 1024
OUTPUT_LIMIT = 256 * 1024**2
DELIVERY = dict(width=702, height=1248, frames=300, fps=25, crop_left=16, crop_right=18)


def sha_file(path):
    with Path(path).open('rb') as reader:
        return hashlib.file_digest(reader, 'sha256').hexdigest()


def decode_reference(path, dimensions):
    from PIL import Image

    with Image.open(path) as frame:
        if (frame.format!='PNG' or frame.size!=(dimensions['width'],dimensions['height'])
                or frame.getexif().get(274,1)!=1 or getattr(frame,'n_frames',1)!=1):
            raise ValueError('SINGLE_UPRIGHT_PNG_REQUIRED')
        frame.load()


def runner_command(job, executable):
    return [executable, '-B', '-u', RUNNER, '--checkpoint_dir', '/models/models/LongCat-Video-Avatar-1.6',
            '--model_type', 'avatar-v1.6', '--stage_1', 'ai2v', '--input_json', str(job/'input.json'),
            '--output_dir', str(job/'native'), '--resolution', '720p', '--num_segments', '4',
            '--num_inference_steps', '8', '--text_guidance_scale', '7.0', '--audio_guidance_scale', '3.0',
            '--context_parallel_size', '1', '--use_distill', '--lora_path', 'loraB/lora.safetensors',
            '--mix_steps', '4', '--mix_alpha', '1.0', '--ref_img_index', '10', '--mask_frame_range', '0']


def inspect_video(path, delivery=False):
    import av

    with av.open(str(path), format='mp4') as container:
        if len(container.streams.video) != 1 or len(container.streams.audio) != 1:
            raise ValueError('VIDEO_STREAMS_INVALID')
        stream = container.streams.video[0]
        audio = container.streams.audio[0]
        if delivery:
            # Permit the codec to apply the exact SPS left crop even when the
            # decoded image data no longer starts on its preferred alignment.
            stream.codec_context.flags |= av.codec.context.Flags.UNALIGNED
        geometry = (702, 1248) if delivery else (736, 1248)
        if stream.codec_context.name != 'h264' or stream.average_rate != Fraction(25):
            raise ValueError('VIDEO_CODEC_OR_RATE_INVALID')
        starts = [s.start_time * s.time_base if s.start_time is not None else None for s in (stream, audio)]
        if None in starts or audio.duration is None:
            raise ValueError('VIDEO_TIMELINE_UNKNOWN')
        audio_seconds = float(audio.duration * audio.time_base)
        if abs(float(starts[0]-starts[1])) > .05 or abs(audio_seconds-12) > .05:
            raise ValueError('AV_TIMELINE_INVALID')
        frames = 0
        for frame in container.decode(video=0):
            # H.264 SPS crop can leave stream-level coded geometry unchanged.
            if (frame.width, frame.height) != geometry or frame.pts is None:
                raise ValueError(f'DECODED_GEOMETRY_OR_PTS_INVALID_{frame.width}x{frame.height}')
            if abs(frame.pts*frame.time_base-starts[0]-Fraction(frames,25)) > Fraction(1,1000):
                raise ValueError('VIDEO_FRAME_PACING_INVALID')
            frames += 1
        if (delivery and frames != 300) or (not delivery and not 300 <= frames <= 333):
            raise ValueError('VIDEO_FRAME_COUNT_INVALID')
    with av.open(str(path), format='mp4') as container:
        if sum(frame.samples for frame in container.decode(audio=0)) < 11.95*48000:
            raise ValueError('AUDIO_DECODE_TOO_SHORT')
    return dict(width=geometry[0], height=geometry[1], fps=25, frames=frames, audio_seconds=audio_seconds,
                av_start_delta_seconds=float(starts[1]-starts[0]), audio_decoded=True)


def export_delivery(job, ffmpeg):
    # Stage 5 uses a bounded clip of the native H.264 stream. Keep speech as an
    # independent mux input and never transcode the video.
    cmd = [ffmpeg, '-nostdin', '-loglevel', 'error', '-n', '-i', str(job/'native.mp4'),
           '-i', str(job/'speech.wav'), '-map', '0:v:0', '-map', '1:a:0',
           '-c:v', 'copy', '-bsf:v', 'h264_metadata=crop_left=16:crop_right=18:crop_top=0:crop_bottom=0',
           '-t', '12.000', '-c:a', 'aac', '-movflags', '+faststart', str(job/'delivery.mp4')]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return cmd


def check_tools(ffmpeg_sha):
    import imageio_ffmpeg

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    if sha_file(ffmpeg) != ffmpeg_sha or not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        raise ValueError('PINNED_VIDEO_TOOLS_REQUIRED')
    if sha_file(shutil.which('ffmpeg')) != ffmpeg_sha:
        raise ValueError('RUNNER_FFMPEG_MISMATCH')
    return ffmpeg
