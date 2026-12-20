"""Stage 4 synthetic tests only, isolated retained runtime, no network/GPU."""
import argparse,json,subprocess,tempfile,time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--revision',required=True);p.add_argument('--startup-only',action='store_true')
p.add_argument('--select',nargs='+');p.add_argument('--name')
a=p.parse_args();r=Path(a.revision).resolve();project=r.parents[1]
prior=Path('/var/tmp/longcat-python311-vpqcyhgf');python=prior/'venv/bin/python'
work=Path(tempfile.mkdtemp(prefix='longcat-stage4-tests-',dir='/var/tmp'));(work/'tmp').mkdir()
env=json.loads((prior/'environment.json').read_text());env.update(PATH=str(python.parent)+':/usr/bin:/bin',TMPDIR=str(work/'tmp'),
    PYTHONPATH=str(r)+':'+str(r/'tests')+':'+str(project/'migration/longcat_stage1_revision'),LOGNAME='stage4-tests',XDG_CACHE_HOME=str(work/'cache'),XDG_CONFIG_HOME=str(work/'config'))
cmd=['bwrap','--die-with-parent','--unshare-net','--unshare-pid','--ro-bind',str(prior/'rootfs'),'/',
     '--tmpfs','/var/tmp','--tmpfs','/mnt','--ro-bind',str(prior),str(prior),'--bind',str(work),str(work),
     '--ro-bind',str(project),str(project),'--dev','/dev','--proc','/proc','--clearenv','--chdir',str(r)]
for k,v in env.items():cmd+=['--setenv',k,v]
if a.select:
    tests=a.select+['-v'];name=a.name or 'targeted-selected'
elif a.startup_only:
    tests=['test_stage4.StartupTests','-v'];name=a.name or 'targeted-startup'
else:
    tests=['discover','-s','tests','-v'];name=a.name or 'targeted-tests'
cmd += [str(python),'-B','-m','unittest']+tests;start=time.monotonic()
with (r/'evidence'/(name+'.log')).open('w') as log:result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=180)
record=dict(command=cmd,exit_code=result.returncode,elapsed_s=round(time.monotonic()-start,3),network_disabled=True,
    project_and_runtime_read_only=True,gpu_devices_mounted=False,credentials_mounted=False,model_downloads=0,
    prior_suites_repeated=False,selected_tests=a.select if a.select else None)
(r/'evidence'/(name+'.json')).write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k!='command'}));raise SystemExit(result.returncode)
