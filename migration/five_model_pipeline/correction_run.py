"""One private evaluation, starting from an existing LongCat master and timed WAV."""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import modal
from correction_cache import MODULES, OUT, HERE, digest

IMAGE = 'im-w3a4hmYSGme9PCBYHDgFzK'
ROOT = HERE.parents[1]/'operator-input/fitness-001-first-video'
RUN = ROOT/'corrections'
CACHE = 'fitness-corrections-9a96742366c1'
RESULT = 'fitness-001-review-61c813069fd1'
STAGES = tuple(MODULES)


def note(**event):
    line = json.dumps(dict(utc=datetime.now(timezone.utc).isoformat(), **event))
    print(line, flush=True)
    with (RUN/'run.jsonl').open('a') as log:
        log.write(line+'\n')


def once(phase, seconds):
    approval = json.loads((RUN/'authorization.json').read_text())
    check = json.loads((RUN/'preflight.json').read_text())
    rates = check['rates']
    spent = sum(json.loads(row.read_text())['seconds'] for row in RUN.glob('*.gpu-claim'))
    cost = (1970*(float(rates['gpu_hour_cost_l40s'])+3*float(rates['cpu_hour_cost'])+48*float(rates['mem_gib_hour_cost']))
            +990*(2*float(rates['cpu_hour_cost'])+16*float(rates['mem_gib_hour_cost'])))/3600 + .04
    if (approval['max_gross_usd'] != '1.50' or approval['minimum_balance'] != '18.93'
        or check['image']!=IMAGE or check['workspace']!='nitish-70583' or check['environment']!='main'
        or 30+float(check['meter']['adjustments']['Credits']) < 20.43 or float(check['meter']['billed_cost'])
        or cost>1.50 or approval['paid_spend_usd']!='0' or approval['attempts_per_stage']!=1
        or (phase=='prepare' and seconds!=900) or (phase in STAGES and spent+seconds>1700)):
        raise ValueError('outside authorized resources')
    with (RUN/(phase+('.cpu-claim' if phase=='prepare' else '.gpu-claim'))).open('x') as out:
        json.dump(dict(seconds=seconds,phase=phase,upper_usd=cost),out)
    note(phase=phase,allocated_seconds=seconds,combined_bound=cost)


def setup(manifests, volume, chumpy, local_python, claims):
    import hashlib, json, os, shutil, subprocess, sys, tarfile, time, urllib.request, zipfile
    from pathlib import Path
    from concurrent.futures import ThreadPoolExecutor
    start = time.monotonic()
    if not claims.put('prepare', True, skip_if_exists=True):
        raise RuntimeError('duplicate preparation')
    root = Path('/cache')
    # Source and public weights never pass through the operator's uplink.
    import gzip
    def download(url, destination, expected, limit):
        h=hashlib.sha256()
        destination.parent.mkdir(parents=True,exist_ok=True)
        try:
            with urllib.request.urlopen(url, timeout=85) as r, destination.open('xb') as f:
                while data:=r.read(8<<20):
                    f.write(data)
                    h.update(data)
                    if f.tell()>limit:
                        raise ValueError('oversize')
        except Exception as e:
            raise RuntimeError(f'{destination.name}: {type(e).__name__} {getattr(e,"code","")}') from None
        if expected and h.hexdigest() not in expected:
            raise ValueError('hash mismatch '+destination.name)
        return h.hexdigest()

    def fetch(dest,url,size,hashes):
        if dest.is_file():
            if dest.stat().st_size!=size:
                raise ValueError('changed existing file '+dest.name)
            return None
        raise ValueError('missing committed file '+dest.name)

    def source(name,m):
        work=Path('/tmp')/name
        archive=Path('/tmp')/(name+'.zip')
        download(m['repo'],archive,[],250<<20)
        with zipfile.ZipFile(archive) as z:
            top=z.namelist()[0].split('/')[0]+'/'
            for relative,h in m['source'].items():
                b=z.read(top+relative)
                if hashlib.sha256(b).hexdigest()!=h:
                    raise ValueError('changed publisher source '+relative)
                target=work/'source'/relative
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(b)
        if name=='musetalk':
            url,size,h=m['python']
            py=Path('/tmp/python310.tar.gz')
            download(url,py,[h.split(':')[1]],size)
            with tarfile.open(py) as tf:
                tf.extractall(work,filter='data')
            exe=work/'python/bin/python3.10'
            print('Publisher executable',hashlib.sha256(exe.read_bytes()).hexdigest(),flush=True)
            local=gzip.decompress(local_python)
            if hashlib.sha256(local).hexdigest()!=m['python_exe']:
                raise ValueError('local interpreter changed')
            exe.write_bytes(local)
            exe.chmod(0o755)
            if hashlib.sha256(exe.read_bytes()).hexdigest()!=m['python_exe']:
                raise ValueError('interpreter hash mismatch')

    def install(name,m):
        work=Path('/tmp')/name
        site=work/'site'
        wheels=[str(Path('/tmp/wheels')/file) for file in m['wheels']]
        args=['--python-version','3.10'] if name=='musetalk' else []
        subprocess.run([sys.executable,'-m','pip','--isolated','install','--quiet','--no-index',
                        '--retries','0','--disable-pip-version-check','--no-deps','--no-compile',
                        '--no-cache-dir','--target',str(site),*args,*wheels],check=True,timeout=120)
        archive=Path('/tmp')/(name+'.tgz')
        with tarfile.open(archive,'w:gz',compresslevel=1) as tf:
            for label in ['site','source']+(['python'] if name=='musetalk' else []):
                tf.add(work/label,label)
        with archive.open('rb') as f:
            h=hashlib.file_digest(f,'sha256').hexdigest()
        (root/'staged').mkdir(exist_ok=True)
        shutil.copyfile(archive,root/'staged'/archive.name)
        return h

    checks = {}
    def check(name):
        work = Path('/tmp')/name
        cmd = sys.executable
        env = dict(os.environ,PYTHONPATH=str(work/'site')+':'+os.getenv('PYTHONPATH',''),
                   HF_HUB_OFFLINE='1',NUMBA_CACHE_DIR='/tmp/numba',OMP_NUM_THREADS='2',
                   IMAGEIO_FFMPEG_EXE=shutil.which('ffmpeg'))
        if name=='musetalk':
            cmd = str(work/'python/bin/python3.10')
            env.pop('PYTHONHOME',None)
            env['PYTHONPATH']=str(work/'site')
            shutil.copyfile(root/name/'torch.whl',work/'torch.whl')
            with zipfile.ZipFile(work/'torch.whl') as wheel:
                wheel.extractall(work/'site')
            code = """import torch,cv2,mmcv.ops,mmpose.apis,diffusers,librosa
from musetalk.utils.face_parsing import FaceParsing
from musetalk.utils.audio_processor import AudioProcessor
from musetalk.utils.utils import load_all_model
from musetalk.utils.preprocessing import get_landmark_and_bbox
assert torch.__version__=='2.0.1+cu118'"""
        elif name=='taomate_fvsr':
            code = """import cv2, torch, transformers
from livevsr.pipeline import LiveVSR
from livevsr import media, scene
assert torch.__version__=='2.6.0+cu124'"""
        else:
            code = """import torch, triton, flash_attn, cv2, imageio, shutil
import inference.run_stream
assert torch.__version__=='2.6.0+cu124' and shutil.which('gcc')"""
        proc = subprocess.run([cmd,'-B','-c',code],cwd=work/'source',env=env,capture_output=True,
                              text=True,timeout=135)
        if proc.returncode:
            raise RuntimeError(name+' import error '+proc.stderr[-2200:])
        print('Imports ready',name,flush=True)

    downloads=[]
    wheels={}
    with ThreadPoolExecutor(max_workers=5) as pool:
        for name,m in manifests.items():
            downloads.append(pool.submit(source,name,m))
            if name=='musetalk':
                u='https://download.pytorch.org/whl/cu118/torch-2.0.1%2Bcu118-cp310-cp310-linux_x86_64.whl'
                downloads.append(pool.submit(fetch,root/name/'torch.whl',u,2267321259,m['torch_hashes']))
            for path,(url,size,dig) in m['files'].items():
                if url:
                    downloads.append(pool.submit(fetch,root/name/path,url,size,[dig]))
                elif m['source'].get(path)!=dig:
                    raise ValueError('unpinned source '+path)
            for file,(url,h) in m['wheels'].items():
                if file in wheels and wheels[file]!=(url,h):
                    raise ValueError('conflicting wheel '+file)
                wheels[file]=(url,h)
        for file,(url,h) in wheels.items():
            target=Path('/tmp/wheels')/file
            if not url:
                if hashlib.sha256(chumpy).hexdigest()!=h:
                    raise ValueError('chumpy mismatch')
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(chumpy)
            else:
                downloads.append(pool.submit(download,url,target,[h],512<<20))
    # Commit the verified, still uninstalled inputs before pip or import errors
    # can remove them with the CPU-only scratch filesystem.
    incoming = root/'inputs'
    incoming.mkdir(exist_ok=True)
    for file,(_,h) in wheels.items():
        path=Path('/tmp/wheels')/file
        if path.is_file():
            with path.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()==h:
                    shutil.copyfile(path,incoming/file)
    for name in manifests:
        path=Path('/tmp')/(name+'.zip')
        if path.is_file():
            shutil.copyfile(path,incoming/path.name)
    for path in [Path('/tmp/python310.tar.gz')]:
        if path.exists():
            shutil.copyfile(path,incoming/path.name)
    volume.commit()
    failed=[str(f.exception()) for f in downloads if f.exception()]
    if failed:
        raise RuntimeError(str(failed[:8]))
    hashes=[future.result() for future in downloads if future.result()]
    print('All pinned source, wheel and checkpoint hashes match',flush=True)
    for name,m in manifests.items():
        checks[name]=install(name,m)
        volume.commit()
    (root/'staged'/'sha256.json').write_text(json.dumps(checks))
    volume.commit()
    for name,m in manifests.items():
        work=Path('/tmp')/name
        for path,(url,size,dig) in m['files'].items():
            if url:
                dest=work/'source'/path
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.symlink_to(root/name/path)
        check(name)
    return dict(seconds=time.monotonic()-start,packages=checks,transferred=hashes,task=os.getenv('MODAL_TASK_ID'))


def execute(phase, image, function, volumes, seconds, *args):
    cpu = phase=='prepare'
    cores,mb = (2,16384) if cpu else (3,49152)
    app = modal.App(RESULT+'-'+phase)
    fn = app.function(name=phase, image=image, serialized=True,include_source=False,block_network=not cpu,
               retries=0,max_containers=1,single_use_containers=True,timeout=seconds,startup_timeout=60,
               cpu=(cores,cores),memory=(mb,mb),gpu=None if cpu else 'L40S',volumes=volumes)(function)
    with modal.enable_output(), modal.Dict.ephemeral(environment_name='main') as guard, app.run(environment_name='main'):
        note(phase=phase,app=app.app_id)
        if image.object_id!=IMAGE:
            raise RuntimeError('cache mismatch')
        call = fn.spawn(*args,guard)
        try:
            note(phase=phase,call=call.object_id)
            receipt = call.get(timeout=seconds+60)
        except BaseException:
            call.cancel(terminate_containers=True)
            raise
        (RUN/(phase+'.json')).write_text(json.dumps(receipt,indent=2))
        note(phase=phase,seconds=receipt['seconds'],task=receipt['task'])
    return receipt


def volume(name,create=False):
    if create:
        modal.Volume.objects.create(name,version=2,environment_name='main')
    v = modal.Volume.from_name(name,version=2,environment_name='main')
    v.hydrate()
    record=RUN/(name+'.id')
    if create:
        with record.open('x') as out:
            out.write(v.object_id)
        note(volume=name,id=v.object_id)
    elif record.read_text()!=v.object_id:
        raise ValueError('unexpected volume')
    return v


def prepare():
    import gzip
    from correction_cache import BASE
    cache=volume(CACHE)
    rows=[json.loads(line) for line in (RUN/'run.jsonl').read_text().splitlines()]
    if [row['call'] for row in rows if 'call' in row]!=['fc-01MA890V412FMJMEP94TFT7H39','fc-01MA899NG6EGE8P7XN2NATPR6B']:
        raise ValueError('requires exactly the two stopped CPU jobs')
    meta=json.loads((OUT/'public.json').read_text())
    inventory=json.loads((RUN/'committed.json').read_text())
    required={n+'/'+k:f[1] for n,m in meta.items() for k,f in m['files'].items() if f[0]}
    required['musetalk/torch.whl']=2267321259
    if inventory!=required:
        raise ValueError('cache incomplete')
    chumpy=(BASE/'musetalk/reviewed-wheels/chumpy-0.70-py3-none-any.whl').read_bytes()
    exe=BASE/'managed-python/cpython-3.10.19-linux-x86_64-gnu/bin/python3.10'
    if digest(exe)!=meta['musetalk']['python_exe']:
        raise ValueError('wrong local python')
    local_python=gzip.compress(exe.read_bytes(),compresslevel=5)
    with (RUN/'cpu-digest-fix.claim').open('x') as f:
        json.dump(dict(seconds=500,approval='Authorize one corrected CPU job and proceed if it passes',
                       prior_call='fc-01MA899NG6EGE8P7XN2NATPR6B',reused_bytes=sum(inventory.values())),f)
    note(phase='prepare',corrected_digest=True,local_bytes=len(local_python)+len(chumpy),reuse_bytes=sum(inventory.values()))
    execute('prepare',modal.Image.from_id(IMAGE),setup,{'/cache':cache},500,meta,cache,chumpy,local_python)


if __name__=='__main__' and sys.argv[1:]==['prepare']:
    prepare()
