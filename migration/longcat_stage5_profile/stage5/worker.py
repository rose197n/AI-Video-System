"""Generation child in the existing runtime, with an ephemeral working directory."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from .media import (ASSETS, OUTPUTS, OUTPUT_LIMIT, RUNNER, RUNNER_SHA, check_tools,
                    decode_reference, export_delivery, inspect_video, runner_command, sha_file)
from .profile_runner import TIMING_SCHEMA, PIPELINE_SHA


def generate(plan, job):
    from preflight.step3c4.core import BASELINE
    from preflight.step3c4.models import manifest
    from preflight.step3c4.media import check_image, check_speech
    from stage4.verifier import verify

    if plan['baseline'] != BASELINE or sha_file(RUNNER) != RUNNER_SHA:
        raise ValueError('PINNED_GENERATION_BASELINE_REQUIRED')
    dest = Path('/opt/stage5-input')
    for name, cap in ASSETS.items():
        target = job/name
        source = dest/name
        asset = plan['operator_inputs']['assets'][name]
        if not 0 < asset['bytes'] <= cap or source.stat().st_size != asset['bytes']:
            raise ValueError('INPUT_SIZE_MISMATCH')
        shutil.copyfile(source,target)
        if sha_file(target) != asset['sha256']:
            raise ValueError('INPUT_CHECKSUM_MISMATCH')
    decode_reference(job/'reference.png',check_image(job/'reference.png'))
    check_speech(job/'speech.wav')
    ffmpeg = check_tools(plan['ffmpeg_sha256'])
    # Run the same format-duration probe the official helpers expect. The
    # image's ffprobe shim intentionally does not support generic ffprobe.
    probe = subprocess.check_output(['ffprobe','-v','quiet','-print_format','json',
                                     '-show_entries','format=duration',str(job/'speech.wav')])
    if float(json.loads(probe)['format']['duration'])!=12.0:
        raise ValueError('SPEECH_TIMELINE_INVALID')
    m = Path('/opt/step3c4/models.json')
    if sha_file(m)!=plan['manifest_sha256']:
        raise ValueError('MODEL_MANIFEST_CHANGED')
    started=time.monotonic()
    v=verify('/models',manifest(m))
    hash_seconds=time.monotonic()-started
    if v != dict(schema='longcat.models.v1',verified=True,files=plan['files'],bytes=plan['bytes'],
                 manifest_fingerprint=plan['manifest_fingerprint']):
        raise ValueError('MODEL_VERIFICATION_FAILED')
    (job/'input.json').write_text(json.dumps(dict(prompt=plan['operator_inputs']['operator']['prompt'],
        cond_image=str(job/'reference.png'),cond_audio={'person1':str(job/'speech.wav')})),encoding='utf8')
    env = {k:os.environ[k] for k in ('PATH','PYTHONPATH','LD_LIBRARY_PATH','CUDA_VISIBLE_DEVICES',
            'NVIDIA_VISIBLE_DEVICES','NVIDIA_DRIVER_CAPABILITIES') if k in os.environ}
    env.update(MASTER_ADDR='127.0.0.1',MASTER_PORT='29500',RANK='0',WORLD_SIZE='1',LOCAL_RANK='0',
               HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',
               HF_HOME=str(job/'hf'),TMPDIR=str(job),OMP_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1')
    cmd = runner_command(job,sys.executable)
    if plan.get('profiling',{}).get('schema')!=TIMING_SCHEMA:
        raise ValueError('PROFILE_REQUIRED')
    timing_path = job/'runner-timings.json'
    wrapped = cmd[:3]+['-m','stage5.profile_runner',str(timing_path)]+cmd[4:]
    started=time.monotonic()
    log = job/'process.log'
    with log.open('xb') as stream:
        result=subprocess.run(wrapped,env=env,cwd=job,stdout=stream,stderr=subprocess.STDOUT)
    runner_seconds=time.monotonic()-started
    if result.returncode != 0:
        # Preserve safe diagnosis on failure. Never forward the prompt, logs,
        # credentials, or model/data paths from upstream errors.
        with log.open('rb') as stream:
            stream.seek(max(0,log.stat().st_size-65536))
            tail=stream.read().decode('utf8','replace')
        segments=re.findall(r'Generating segment ([1-4])/4',tail)
        kinds=re.findall(r'^([\w.]+(?:Error|Exception)):',tail,re.M)
        raise ValueError('RUNNER_FAILED_EXIT_'+str(result.returncode)+'_SEGMENT_'+(segments[-1] if segments else 'UNKNOWN')
                         +'_ERROR_'+(kinds[-1].split('.')[-1] if kinds else 'UNKNOWN'))
    if not timing_path.is_file() or not 0 < timing_path.stat().st_size < 8192:
        raise ValueError('PROFILE_RECEIPT_MISSING_OR_OVERSIZED')
    profile = json.loads(timing_path.read_text(encoding='utf8'))
    if (profile.get('schema')!=TIMING_SCHEMA or profile.get('runner_sha256')!=RUNNER_SHA
            or profile.get('pipeline_sha256')!=PIPELINE_SHA):
        raise ValueError('PROFILE_RECEIPT_PROVENANCE_MISMATCH')
    spans = list(profile['shared'].values())
    spans.extend(s[k] for s in profile['segments'] for k in ('conditioning','denoising','vae_decode'))
    residual = runner_seconds-sum(s['wall_seconds'] for s in spans)-profile['final_cuda_sync_seconds']
    if residual < 0:
        raise ValueError('PROFILE_WALL_ACCOUNTING_INVALID')
    profile['unattributed_runner_wall_seconds'] = residual
    (job/'native/video_continue_4.mp4').rename(job/'native.mp4')
    started=time.monotonic()
    native=inspect_video(job/'native.mp4')
    profile['native_validation_seconds']=time.monotonic()-started
    t=time.monotonic()
    delivery_cmd=export_delivery(job,ffmpeg)
    profile['delivery_remux_seconds']=time.monotonic()-t
    started=time.monotonic()
    delivery=inspect_video(job/'delivery.mp4',delivery=True)
    files={name:dict(bytes=(job/name).stat().st_size,sha256=sha_file(job/name)) for name in OUTPUTS}
    profile['delivery_validation_and_output_hash_seconds']=time.monotonic()-started
    if not 0 < sum(x['bytes'] for x in files.values()) <= OUTPUT_LIMIT:
        raise ValueError('VIDEO_TRANSFER_SIZE_EXCEEDS_LIMIT')
    return dict(files=files,native=native,delivery=delivery,verification=v,
                hash_verification_seconds=hash_seconds,runner_seconds=runner_seconds,
                delivery_seconds=time.monotonic()-t,runner_command=cmd,delivery_command=delivery_cmd,
                profile=profile,
                technical='PASS',creative_review='UNREVIEWED')


if __name__=='__main__':
    try:
        print(json.dumps(generate(json.loads(Path(sys.argv[1]).read_text()),Path(sys.argv[2])),allow_nan=False))
    except Exception as exc:
        reason=str(exc)
        code=reason if re.fullmatch(r'[A-Z0-9_\-]{1,120}',reason) or reason.startswith('RUNNER_FAILED_EXIT_') else type(exc).__name__
        print('STAGE5_WORKER_FAILED_'+code,file=sys.stderr)
        raise SystemExit(1) from None
