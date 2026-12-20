"""Run only new Stage 1 controls locally; never call a service or build image."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time

p=argparse.ArgumentParser();p.add_argument('--revision',required=True);a=p.parse_args();r=Path(a.revision).resolve();e=r/'evidence'
prior=Path('/var/tmp/longcat-python311-vpqcyhgf');root=prior/'rootfs';python=prior/'venv/bin/python'
work=Path(tempfile.mkdtemp(prefix='longcat-stage1-controls-',dir='/var/tmp'));(work/'tmp').mkdir()
env=json.loads((prior/'environment.json').read_text());env.update(PATH=str(python.parent)+':/usr/bin:/bin',
    TMPDIR=str(work/'tmp'),PYTHONPATH='/mnt/revision',LOGNAME='stage1-controls',
    XDG_CACHE_HOME=str(work/'cache'),XDG_CONFIG_HOME=str(work/'config'))
cmd=['bwrap','--die-with-parent','--unshare-net','--unshare-pid','--ro-bind',str(root),'/',
    '--tmpfs','/var/tmp','--tmpfs','/mnt','--ro-bind',str(prior),str(prior),'--bind',str(work),str(work),
    '--ro-bind',str(r),'/mnt/revision','--dev','/dev','--proc','/proc','--clearenv','--chdir','/mnt/revision']
for k,v in env.items():cmd+=['--setenv',k,v]
cmd +=[str(python),'-B','-m','unittest','discover','-s','tests','-v']
started=time.monotonic()
with (e/'stage1-control-tests.log').open('w') as log:result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=180)
value=dict(exit_code=result.returncode,elapsed_s=round(time.monotonic()-started,3),command=cmd,
    network_disabled=True,gpu_devices_mounted=False,revision_read_only=True,cloud_operations=0,
    previous_118_tests_repeated=False,source_compilation=False)
(e/'stage1-control-tests.json').write_text(json.dumps(value,indent=2)+'\n')
print(json.dumps({k:v for k,v in value.items() if k!='command'},indent=2));raise SystemExit(result.returncode)
