"""Stable CPU installer layer, independent of the frequently edited controller."""
import hashlib
import os
from pathlib import Path
import subprocess
import urllib.request


def install_runtime():
    """CPU-only image step. No model URLs or model loading."""
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    os.environ.update(FLASH_ATTENTION_FORCE_BUILD='TRUE',TORCH_CUDA_ARCH_LIST='9.0',
                      MAX_JOBS='2',NVCC_THREADS='2')
    root = Path('/opt/step3c4/runtime')
    subprocess.run(['python3','-m','pip','install','--no-cache-dir','--only-binary=:all:',
                    '--require-hashes','-r',str(root/'requirements.lock')],check=True,timeout=2400)
    url = 'https://files.pythonhosted.org/packages/11/34/9bf60e736ed7bbe15055ac2dab48ec67d9dbd088d2b4ae318fd77190ab4e/flash_attn-2.7.4.post1.tar.gz'
    data = urllib.request.urlopen(url,timeout=30).read(5986611)
    if len(data)!=5986610 or hashlib.sha256(data).hexdigest()!='f03485c9a49a4d68d0733acdcad80ab0e72afa025a777fdc2966ceccf9d51765':
        raise ValueError('FLASH_SOURCE_INTEGRITY_FAILED')
    source = Path('/tmp/flash-attn.tar.gz')
    source.write_bytes(data)
    subprocess.run(['python3','-m','pip','install','--no-cache-dir','--no-deps','--no-build-isolation',str(source)],check=True,timeout=4200)
    source.unlink()
    subprocess.run(['python3',str(root/'stage_source.py')],check=True,timeout=900)
    subprocess.run(['python3','-m','pip','check'],check=True,timeout=60)
    with (root.parent/'runtime-imports.json').open('w') as output:
        subprocess.run(['python3',str(root/'probe.py')],check=True,stdout=output,timeout=180)
