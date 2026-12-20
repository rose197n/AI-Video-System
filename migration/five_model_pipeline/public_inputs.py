"""Resolve exact publisher files from the existing local locks. No model or environment upload."""
import json
from pathlib import Path
import re
import subprocess
from correction_cache import HERE, OUT, BASE, MODULES, DETECTOR, digest

def worker(name):
    folder=BASE/name
    manifest=json.loads((OUT/(name+'.json')).read_text())
    repo=folder/'source'
    spec=json.loads((HERE/'auxiliary-runtimes.json').read_text())['workers'][name]
    files=manifest['files']
    manifest['repo']='https://codeload.github.com/'+spec['repo']+'/zip/'+spec['commit']
    tracked=subprocess.check_output(['git','ls-files','--',*MODULES[name]],cwd=repo,text=True).splitlines()
    manifest['source']={p:digest(repo/p) for p in tracked if (repo/p).is_file()}
    manifest.pop('size')
    manifest.pop('sha256')
    for group in spec['weights']:
        for f in group['files']:
            files[f['path']][0]='https://huggingface.co/{}/resolve/{}/{}?download=true'.format(
                group['repo'],group['revision'],f['file'])
    if name=='musetalk':
        files['models/face-parse-bisent/resnet18-5c106cde.pth'][0]='https://download.pytorch.org/models/resnet18-5c106cde.pth'
        files['models/face-parse-bisent/79999_iter.pth'][0]='https://huggingface.co/camenduru/MuseTalk/resolve/5cfe77e50e1dc10ac599e5340d610d69a5086af2/face-parse-bisent/79999_iter.pth?download=true'
        files['musetalk/utils/face_detection/detection/sfd/s3fd.pth']=['https://www.adrianbulat.com/downloads/python-fan/s3fd-619a316812.pth',89843225,DETECTOR]
        manifest['python']=json.loads((OUT/'python310-release.json').read_text())[0]
        manifest['python_exe']=json.loads((folder/'runtime-receipt.json').read_text())['python_sha256']
    wheels={}
    lock=(folder/'uv-deps.lock').read_text().replace('\\\n',' ')
    for line in lock.splitlines():
        if not line or line.startswith('#'): continue
        pkg=line.split()[0].split('==')[0]
        if pkg in ('pip','wheel','cmake','lit') or (name=='musetalk' and pkg=='torch'): continue
        if name!='musetalk' and (pkg.startswith('nvidia-') or pkg in ('torch','torchvision','triton')):continue
        allowed=re.findall(r'sha256:([a-f0-9]{64})',line)
        if pkg in ('mmcv','chumpy'):
            receipt=json.loads((folder/(pkg+'-wheel-receipt.json')).read_text())
            wheel=Path(receipt.get('path',receipt.get('wheel')))
            h=receipt.get('digest',receipt.get('wheel_sha256'))
            assert h in allowed
            wheels[wheel.name]=[receipt['source'] if pkg=='mmcv' else None,h]
            continue
        version=line.split()[0].split('==')[1]
        tags='310' if name=='musetalk' else '311'
        for fn in (BASE/'uv-cache').glob(f'wheels-v*/**/{pkg}/{version}-*.http'):
            tag=fn.name.split('-')[1]
            if tag.startswith('cp') and tag!='cp'+tags and 'abi3' not in fn.name:continue
            raw=fn.read_bytes()
            hashes=[h for h in allowed if h.encode() in raw]
            if not hashes:continue
            urls=re.findall(rb'https://(?:files\.pythonhosted\.org/packages|download-r2\.pytorch\.org/whl)/[a-zA-Z0-9./_+-]+\.whl',raw)
            if pkg in ('torchaudio','torchvision'):
                url=f'https://download.pytorch.org/whl/cu118/{pkg}-{version.replace("+","%2B")}-cp310-cp310-linux_x86_64.whl'
            elif urls: url=urls[0].decode()
            else:continue
            if any(v!=tags for v in re.findall(r'-cp(\d+)-cp\d+',url)): continue
            if any(int(v)>int(tags) for v in re.findall(r'-cp(\d+)-abi3-',url)): continue
            wheels[url.split('/')[-1].replace('%2B','+')]=[url,hashes[0]]
            break
        else: raise RuntimeError('missing selected publisher file for '+line.split()[0])
    manifest['wheels']=wheels
    print(name,len(wheels),'wheels',len(manifest['source']),'source files',len(files),'bound inputs')
    return manifest

if __name__=='__main__':
    meta={n:worker(n) for n in MODULES}
    (OUT/'public.json').write_text(json.dumps(meta,indent=2))
