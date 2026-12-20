"""Run only new tests in retained Linux Python 3.11.18, with no network/GPU/credentials."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time

p=argparse.ArgumentParser();p.add_argument('--revision',required=True);a=p.parse_args()
r=Path(a.revision).resolve();project=r.parents[1]
prior=Path('/var/tmp/longcat-python311-vpqcyhgf');python=prior/'venv/bin/python'
work=Path(tempfile.mkdtemp(prefix='longcat-stage2-controls-',dir='/var/tmp'));(work/'tmp').mkdir()
env=json.loads((prior/'environment.json').read_text())
env.update(PATH=str(python.parent)+':/usr/bin:/bin',TMPDIR=str(work/'tmp'),PYTHONPATH=str(r),
    LOGNAME='stage2-local-controls',XDG_CACHE_HOME=str(work/'cache'),XDG_CONFIG_HOME=str(work/'config'))
cmd=['bwrap','--die-with-parent','--unshare-net','--unshare-pid','--ro-bind',str(prior/'rootfs'),'/',
     '--tmpfs','/var/tmp','--tmpfs','/mnt','--ro-bind',str(prior),str(prior),'--bind',str(work),str(work),
     '--ro-bind',str(project),str(project),'--dev','/dev','--proc','/proc','--clearenv','--chdir',str(r)]
for k,v in env.items():cmd+=['--setenv',k,v]
cmd += [str(python),'-B','-m','unittest','discover','-s','tests','-v']
started=time.monotonic()
with (r/'evidence/targeted-linux.log').open('w') as log:result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=180)
record=dict(command=cmd,exit_code=result.returncode,elapsed_s=round(time.monotonic()-started,3),
    network_disabled=True,gpu_devices_mounted=False,credentials_mounted=False,project_read_only=True,
    cloud_calls=0,old_118_and_35_test_suites_repeated=False)
(r/'evidence/targeted-linux.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({k:v for k,v in record.items() if k!='command'}));raise SystemExit(result.returncode)
