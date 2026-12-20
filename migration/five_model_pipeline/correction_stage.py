"""Private intermediate renders. One GPU call per stage, offline local pose extraction in between."""
import json
import os
import sys
import subprocess
from pathlib import Path

import modal
from correction_cache import BASE, HERE, OUT, digest
from correction_run import CACHE, IMAGE, RESULT, ROOT, RUN, STAGES, execute, note, once, volume


def render(name, manifest, inputs, result, seconds, guard):
    import hashlib, json, os, shutil, subprocess, sys, tarfile, time, zipfile
    from pathlib import Path
    start = time.monotonic()
    if not guard.put(name, True, skip_if_exists=True):
        raise RuntimeError('duplicate '+name)
    cache = Path('/cache')/name
    dest = Path('/result')
    scratch = Path('/tmp/eval')
    scratch.mkdir()
    src = scratch/'source'
    def sha(p):
        with p.open('rb') as f:
            return hashlib.file_digest(f,'sha256').hexdigest()
    for k,h in inputs.items():
        p = scratch/k
        if k=='input.mp4' and name!='musetalk':
            shutil.copyfile(dest/('musetalk.mp4' if name=='taomate_fvsr' else 'taomate_fvsr.mp4'),p)
        else:
            shutil.copyfile(Path('/private')/k,p)
        if sha(p)!=h:
            raise RuntimeError('changed input '+k)
    shutil.copyfile(Path('/cache/staged')/(name+'.tgz'),scratch/'runtime.tgz')
    if sha(scratch/'runtime.tgz')!=manifest['sha256']:
        raise ValueError('wrong staged runtime')
    with tarfile.open(scratch/'runtime.tgz') as tf:
        tf.extractall(scratch,filter='data')
    for path,(url,size,h) in manifest['files'].items():
        if url:
            p = src/path
            p.parent.mkdir(parents=True,exist_ok=True)
            p.symlink_to(cache/path)
            if p.stat().st_size!=size:
                raise RuntimeError('incomplete model '+path)
    props = subprocess.check_output(['nvidia-smi','--query-gpu=name','--format=csv,noheader'],text=True).strip()
    if 'L40S' not in props or '\n' in props:
        raise RuntimeError('expected one L40S')
    env = dict(os.environ,PYTHONPATH=str(scratch/'site')+':'+os.getenv('PYTHONPATH',''),
            HF_HUB_OFFLINE='1',NUMBA_CACHE_DIR='/tmp/numba',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1',
            IMAGEIO_FFMPEG_EXE=shutil.which('ffmpeg'),TOKENIZERS_PARALLELISM='false',
            PYTHONUNBUFFERED='1',PYTHONDONTWRITEBYTECODE='1')
    movie = scratch/'input.mp4'
    wav = scratch/'speech.wav'
    target = scratch/'output.mp4'
    if name=='musetalk':
        env.pop('PYTHONHOME',None)
        env['PYTHONPATH']=str(scratch/'site')
        shutil.copyfile(cache/'torch.whl',scratch/'torch.whl')
        with zipfile.ZipFile(scratch/'torch.whl') as wheel:
            wheel.extractall(scratch/'site')
        config = scratch/'muse.json'
        config.write_text(json.dumps(dict(shot=dict(video_path=str(movie),audio_path=str(wav),result_name='output.mp4'))))
        target = scratch/'results/v15/output.mp4'
        # The publisher runs a second FFmpeg pass to add speech. Copy its already encoded
        # CRF 18 video there, instead of applying another lossy encode at the default CRF.
        ff = scratch/'ffmpeg'
        ff.write_text('#!/bin/sh\nif [ "$4" = "-i" ] && [ "$5" = "/tmp/eval/speech.wav" ] && [ "$6" = "-i" ]; then\n'
                      '  exec "$IMAGEIO_FFMPEG_EXE" -nostdin -v error -i "$7" -i "$5" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k "$8"\n'
                      'fi\nexec "$IMAGEIO_FFMPEG_EXE" "$@"\n')
        ff.chmod(0o755)
        env['PATH']=str(scratch)+':'+env['PATH']
        cmd = [scratch/'python/bin/python3.10','-B',scratch/'musetalk_worker.py','--inference_config',config,
               '--result_dir',scratch/'results','--unet_model_path','models/musetalkV15/unet.pth',
               '--unet_config','models/musetalkV15/musetalk.json','--version','v15','--fps','25',
               '--extra_margin','10','--batch_size','8']
    elif name=='taomate_fvsr':
        cmd = [sys.executable,'-B','-c',(scratch/'restore.py').read_text()]
    elif name=='flashvsr_plus':
        env['PYTHONPATH']=str(src/'operators/flashvsr_attn')+':'+env['PYTHONPATH']
        cmd = [sys.executable,'-B','-m','inference.run_stream','--mode','turbo','--input',movie,
               '--output',target,'--height','2048','--width','1152','--temporal-compression','4',
               '--attn-kernel','triton_block_sparse','--max-frames','375','--decode-every','16']
    else:
        raise ValueError(name)
    log = scratch/'process.log'
    ready = time.monotonic()
    print(name,props,'prepared',ready-start,flush=True)
    try:
        with log.open('wb') as output:
            proc = subprocess.run(cmd,env=env,cwd=src,stdout=output,stderr=subprocess.STDOUT,
                                  timeout=max(1,seconds-20-(ready-start)))
        end = time.monotonic()
        if proc.returncode or not target.is_file() or target.stat().st_size==0:
            raise RuntimeError(name+' failed: '+log.read_text(errors='replace')[-1700:])
    finally:
        if log.exists():
            shutil.copyfile(log,dest/('flashvsr_plus-triton.log' if name=='flashvsr_plus' else name+'.log'))
        if target.exists():
            shutil.copyfile(target,dest/(name+'.mp4'))
        result.commit()
    return dict(seconds=time.monotonic()-start,worker_seconds=end-ready,setup=ready-start,
                task=os.getenv('MODAL_TASK_ID'),gpu=props,sha256=sha(target),bytes=target.stat().st_size,
                source_sha256=inputs['input.mp4'],model=name,revision=manifest['revision'])


def stage(name,seconds):
    from adapters import assert_worker_timeline
    prep = json.loads((RUN/'prepare.json').read_text())
    auth = json.loads((RUN/'authorization.json').read_text())
    public = json.loads((OUT/'public.json').read_text())[name]
    manifest = dict(files=public['files'],revision=public['revision'],sha256=prep['packages'][name])
    paths = {}
    hashes = {}
    if name!='flashvsr_plus':
        paths['speech.wav']=ROOT/'speech-15s.wav'
        if digest(paths['speech.wav'])!=auth['wav_sha256']:
            raise ValueError('timed WAV mismatch')
    if name=='musetalk':
        paths['input.mp4']=ROOT/'native.mp4'
        if digest(paths['input.mp4'])!=auth['native_sha256']:
            raise ValueError('original changed')
        paths['musetalk_worker.py']=HERE/'musetalk_worker.py'
    else:
        prev=STAGES[STAGES.index(name)-1]
        h=json.loads((RUN/(prev+'.json')).read_text())['sha256']
        if digest(RUN/(prev+'.mp4'))!=h or not (RUN/(prev+'.validated')).exists():
            raise RuntimeError('previous output not verified')
        hashes['input.mp4']=h
        if name=='taomate_fvsr':
            if (RUN/'pose-source.sha256').read_text()!=h:
                raise RuntimeError('pose mismatch')
            paths.update({'restore.py':HERE/'restore_face.py','face.png':RUN/'face.png','boxes.npy':RUN/'boxes.npy'})
    image = modal.Image.from_id(IMAGE)
    for key,path in paths.items():
        hashes[key]=digest(path)
        image=image.add_local_file(path,'/private/'+key,copy=False)
    cache = volume(CACHE).with_mount_options(read_only=True)
    result = volume(RESULT,create=name=='musetalk')
    if name=='flashvsr_plus' and (RUN/'flashvsr_plus.gpu-claim').exists():
        evidence=json.loads(sorted(RUN.glob('provider-*.json'),key=lambda p:p.stat().st_mtime)[-1].read_text())
        old=evidence['app_status']['ap-S86oYO4wFoKFXh5mzxHok2']
        life=old['life']['lifecycle']
        elapsed=life['stopped_at']-life['created_at']+sum(json.loads((RUN/(s+'.json')).read_text())['seconds'] for s in STAGES[:2])
        prior=sum(float(row['cost']) for row in evidence['app_billing'])
        balance=30+float(evidence['meter']['adjustments']['Credits'])
        bound=(seconds+90)*2.5159/3600+.003
        if (not 0<seconds<=410 or seconds+elapsed>1700 or old['tasks'] or life['app_state']!='APP_STATE_STOPPED'
            or prior+bound>1.50 or bound>.35 or balance-bound<18.93 or float(evidence['meter']['billed_cost'])
            or not (RUN/'flashvsr_plus-unavailable.log').exists() or (RUN/'flashvsr_plus.json').exists()):
            raise ValueError('outside corrected authorization')
        with (RUN/'flashvsr-triton.claim').open('x') as f:
            json.dump(dict(seconds=seconds,prior_seconds_upper=elapsed,upper_usd=bound,
                           approval='Authorize one corrected FlashVSR+ attempt under those limits',
                           previous_call='fc-01MA8BGJB2HRJ976GJRWW85SSB'),f)
        note(phase=name,corrected=True,prior_reported_usd=prior,allocated_seconds=seconds,upper_usd=bound)
    else:
        once(name,seconds)
    receipt = execute(name,image,render,{'/cache':cache,'/result':result},seconds,
                      name,manifest,hashes,result,seconds)
    for ext in ['.log','.mp4']:
        target=RUN/(name+ext)
        with target.open('xb') as f:
            remote='flashvsr_plus-triton.log' if name=='flashvsr_plus' and ext=='.log' else target.name
            for buf in result.read_file(remote):
                f.write(buf)
    if digest(target)!=receipt['sha256']:
        raise RuntimeError('retrieval mismatch: preserve volume')
    assert_worker_timeline(target,(1152,2048) if name=='flashvsr_plus' else (736,1248))
    (RUN/(name+'.validated')).write_text(receipt['sha256'])
    note(verified=target.name,sha256=receipt['sha256'],worker_seconds=receipt['worker_seconds'])


def pose():
    from imageio_ffmpeg import get_ffmpeg_exe
    base=BASE/'taomate_fvsr'
    env=dict(os.environ,PYTHONPATH=str(base/'source'),OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1',
             HF_HUB_OFFLINE='1',CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1')
    with (RUN/'pose.log').open('xb') as log:
        subprocess.run([base/'venv/bin/python','-B',HERE/'restore_face.py','pose',RUN,get_ffmpeg_exe()],
                       cwd=base/'source',env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    note(pose_frames=375,crop=digest(RUN/'face.png'),track=digest(RUN/'dwpose.npy'))


def deliver():
    from imageio_ffmpeg import get_ffmpeg_exe
    from longcat15 import inspect_video
    from stage5.evaluate import audio_fingerprint
    # LongCat delivery's AAC was encoded directly from the timed WAV. Bypass
    # the workers' downsampled conditioning tracks entirely.
    audio=ROOT/'delivery.mp4'
    if digest(audio)!=json.loads((ROOT/'receipt.json').read_text())['delivery']['sha256']:
        raise ValueError('approved audio carrier changed')
    target=RUN/'fitness-001-five-model-1080p.mp4'
    for n in STAGES:
        if digest(RUN/(n+'.mp4'))!=(RUN/(n+'.validated')).read_text():
            raise ValueError('stage changed')
    subprocess.run([get_ffmpeg_exe(),'-nostdin','-v','error','-n','-i',RUN/'flashvsr_plus.mp4',
        '-i',audio,'-map','0:v:0','-map','1:a:0','-vf','scale=1080:1920:flags=lanczos,setsar=1',
        '-c:v','libx264','-crf','16','-preset','medium','-pix_fmt','yuv420p','-threads','5',
        '-c:a','copy','-movflags','+faststart',target],check=True)
    result=inspect_video(target,(1080,1920))
    if audio_fingerprint(target)!=audio_fingerprint(audio):
        raise ValueError('audio packet or timeline change')
    result.update(review='UNREVIEWED',audio_packets_preserved=True)
    (RUN/'delivery.json').write_text(json.dumps(result,indent=2))
    note(delivery=result)


if __name__=='__main__':
    if sys.argv[1:] == ['pose']:
        pose()
    elif sys.argv[1:] == ['deliver']:
        deliver()
    else:
        stage(sys.argv[1],int(sys.argv[2]))
