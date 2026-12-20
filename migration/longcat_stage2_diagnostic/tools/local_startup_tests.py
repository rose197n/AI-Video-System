"""Only startup-loop and three affected startup tests; no previous full suites."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time

p=argparse.ArgumentParser();p.add_argument('--revision',required=True);p.add_argument('--affected-only',action='store_true');a=p.parse_args()
r=Path(a.revision).resolve();project=r.parents[1]
prior=Path('/var/tmp/longcat-python311-vpqcyhgf');python=prior/'venv/bin/python'
work=Path(tempfile.mkdtemp(prefix='longcat-startup-fix-',dir='/var/tmp'));(work/'tmp').mkdir()
env=json.loads((prior/'environment.json').read_text())
env.update(PATH=str(python.parent)+':/usr/bin:/bin',TMPDIR=str(work/'tmp'),PYTHONPATH=str(r)+':'+str(r/'tests'),
           LOGNAME='startup-local-test',XDG_CACHE_HOME=str(work/'cache'),XDG_CONFIG_HOME=str(work/'config'))
base=['bwrap','--die-with-parent','--unshare-net','--unshare-pid','--ro-bind',str(prior/'rootfs'),'/',
      '--tmpfs','/var/tmp','--tmpfs','/mnt','--ro-bind',str(prior),str(prior),'--bind',str(work),str(work),
      '--ro-bind',str(project),str(project),'--dev','/dev','--proc','/proc','--clearenv','--chdir',str(r)]
for k,v in env.items():base+=['--setenv',k,v]
out=r/'evidence/stage2-startup-fix-20261215';rows=[]
cases=[('new-startup-loop',['discover','-s','tests','-p','test_startup_loop.py','-v']),
       ('affected-startup-controls',['test_controls.StartupTests','-v'])]
for name,args in cases[1:] if a.affected_only else cases:
    cmd=base+[str(python),'-B','-m','unittest']+args;started=time.monotonic()
    with (out/(name+'.log')).open('w') as log:
        result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=90)
    rows.append(dict(name=name,command=cmd,exit_code=result.returncode,elapsed_s=round(time.monotonic()-started,3)))
record=dict(results=rows,network_disabled=True,gpu_devices_mounted=False,credentials_mounted=False,
            project_read_only=True,cloud_calls=0,completed_full_validation_suites_repeated=False)
(out/('targeted-linux-affected.json' if a.affected_only else 'targeted-linux.json')).write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({**record,'results':[{k:v for k,v in x.items() if k!='command'} for x in rows]}))
raise SystemExit(0 if all(x['exit_code']==0 for x in rows) else 1)
