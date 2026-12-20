"""Launch the comparison in the retained WSL CPU runtime with a read-only workspace."""

import json
from pathlib import Path
import subprocess
import sys

revision = Path(__file__).resolve().parents[1]
project = revision.parents[1]
runtime = Path('/var/tmp/longcat-python311-vpqcyhgf')
python = runtime/'venv/bin/python'
env = json.loads((runtime/'environment.json').read_text(encoding='utf8'))
cmd = ['bwrap','--die-with-parent','--unshare-net','--unshare-pid',
       '--ro-bind',str(runtime/'rootfs'),'/', '--tmpfs','/var/tmp','--tmpfs','/mnt',
       '--ro-bind',str(runtime),str(runtime),'--ro-bind',str(project),str(project),
       '--dev','/dev','--proc','/proc','--clearenv','--chdir',str(revision),
       '--setenv','PATH',str(python.parent)+':/usr/bin:/bin',
       '--setenv','CUDA_VISIBLE_DEVICES','','--setenv','PYTHONNOUSERSITE','1']
for key in ('LD_LIBRARY_PATH','LANG'):
    if key in env:
        cmd.extend(('--setenv',key,env[key]))
raise SystemExit(subprocess.run([*cmd,str(python),'-B','-m','stage5.evaluate',*sys.argv[1:]],
                               timeout=180).returncode)
