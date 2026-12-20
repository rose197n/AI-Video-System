"""Review-candidate bounded CPU installer; never invoked by local tests."""
def install_runtime():
    import os
    import subprocess
    os.environ['CUDA_VISIBLE_DEVICES']=''
    subprocess.run(['python3','-B','/opt/step3c4/runtime/prepare_runtime.py','--install'],check=True,timeout=1600)
