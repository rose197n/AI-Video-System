"""Pack just the corrections missing from the existing CUDA image. No cloud calls."""
import hashlib
import json
from pathlib import Path
import subprocess
import re
import tarfile

BASE = Path('/var/tmp/five-model-workers')
OUT = BASE/'correction-payload'
HERE = Path(__file__).resolve().parent
DETECTOR = '619a31681264d3f7f7fc7a16a42cbbe8b23f31a256f75a366e5a1bcd59b33543'
MODULES = {'musetalk': ['musetalk', 'scripts', 'configs'],
           'taomate_fvsr': ['livevsr', 'infer.py'],
           'flashvsr_plus': ['flashvsr_plus', 'inference', 'operators', 'models', 'model_io', 'prompt_tensor']}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def pack(name):
    folder = BASE/name
    src = folder/'source'
    lock = HERE/'auxiliary-runtimes.json'
    spec = json.loads(lock.read_text())['workers'][name]
    receipt = json.loads((folder/'runtime-receipt.json').read_text())
    if (receipt['lock_sha256'] != digest(lock) or receipt['source_commit'] != spec['commit']
        or subprocess.check_output(['git','rev-parse','HEAD'],cwd=src,text=True).strip() != spec['commit']):
        raise ValueError(name+' receipt changed')
    data = dict(files={}, revision=spec['commit'])
    parts = OUT/name
    parts.mkdir(parents=True,exist_ok=True)
    archive = OUT/(name+'.tgz')
    muse = name == 'musetalk'
    def clean(member):
        if '__pycache__' not in member.name and not member.name.endswith(('.pyc','.pyo')):
            return member
    with tarfile.open(archive,'w:gz',compresslevel=1) as tar:
        for sub in MODULES[name]:
            tar.add(src/sub, 'source/'+sub, filter=clean)
        if muse:
            tar.add(BASE/'managed-python/cpython-3.10.19-linux-x86_64-gnu', 'python',filter=clean)
            for asset in (src/'models/face-parse-bisent').glob('*.pth'):
                tar.add(asset,'source/'+str(asset.relative_to(src)))
            det = folder/'inbox/s3fd-619a316812.pth'
            if digest(det)!=DETECTOR:
                raise ValueError('detector changed')
            tar.add(det, 'source/musetalk/utils/face_detection/detection/sfd/s3fd.pth')
            data['torch_hashes'] = re.findall(r'sha256:([a-f0-9]{64})', (folder/'uv-deps.lock').read_text().split('torch==2.0.1+cu118 ',1)[1].replace('\\\n',' ').splitlines()[0])
            if not data['torch_hashes']:
                raise ValueError('pinned PyTorch wheel hashes missing')
        site = Path(receipt['python']).parents[1]/'lib'/('python3.10' if muse else 'python3.11')/'site-packages'
        for lib in sorted(site.iterdir()):
            # Reuse the image's identical torch, CUDA, Triton and FlashAttention for 3.11.
            if lib.name.startswith(('.', 'pip-', 'pip/', 'cmake-', 'imageio_ffmpeg-')) or lib.name in {'pip','cmake','torch','__pycache__'}:
                continue
            if not muse and (lib.name in ('nvidia','triton','cusparselt','torchgen','functorch','flash_attn','torchvision','torchvision.libs')
                   or lib.name.startswith(('nvidia_', 'torch-', 'triton-', 'torchvision-', 'flash_attn'))):
                continue
            if lib.name == 'imageio_ffmpeg':
                tar.add(lib,'site/'+lib.name, filter=lambda m: None if '/binaries/ffmpeg-' in m.name else clean(m))
            else:
                tar.add(lib,'site/'+lib.name,filter=clean)
        for item in spec['weights']:
            for f in item['files']:
                path = f['path']
                url = 'https://huggingface.co/{}/resolve/{}/{}?download=true'.format(item['repo'],item['revision'],f['file'])
                if f['bytes'] < 1<<20:
                    tar.add(src/path,'source/'+path)
                    url = None
                data['files'][path] = [url,f['bytes'],receipt['files'][path]]
        for path,h in receipt['files'].items():
            if not path.startswith('models/dwpose/') or muse:
                data['files'].setdefault(path,[None,(src/path).stat().st_size,h])
    data.update(size=archive.stat().st_size,sha256=digest(archive))
    with archive.open('rb') as stream:
        k = 0
        while block:=stream.read(3<<20):
            (parts/f'{k:05d}').write_bytes(block)
            k+=1
    (OUT/(name+'.json')).write_text(json.dumps(data))
    print(name, k, data['size'], data['sha256'],flush=True)


if __name__=='__main__':
    for model in MODULES:
        pack(model)
