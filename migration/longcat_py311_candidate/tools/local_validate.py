"""Run candidate-only regression in local Linux, with no network/GPU devices."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

p=argparse.ArgumentParser();p.add_argument('--candidate',required=True);p.add_argument('step',choices=['tests','native','plans','migration-tests']);a=p.parse_args()
c=Path(a.candidate).resolve();e=c/'evidence';prior=Path('/var/tmp/longcat-python311-vpqcyhgf');root=prior/'rootfs';python=prior/'venv/bin/python'
work=Path(tempfile.mkdtemp(prefix='longcat-migration-validation-',dir='/var/tmp'));(work/'tmp').mkdir()
env=json.loads((prior/'environment.json').read_text());env.update(PATH=str(python.parent)+':/usr/local/bin:/usr/bin:/bin',
    TMPDIR=str(work/'tmp'),LOGNAME='longcat-candidate-validation',XDG_CACHE_HOME=str(work/'cache'),XDG_CONFIG_HOME=str(work/'config'),
    TORCHINDUCTOR_CACHE_DIR=str(work/'inductor-cache'),PYTHONPATH='/mnt/candidate')
def run(name,command,timeout=240,probe=False):
    cmd=['bwrap','--die-with-parent','--unshare-net','--unshare-pid','--ro-bind',str(root),'/',
         '--tmpfs','/var/tmp','--tmpfs','/mnt',
         '--ro-bind',str(prior),str(prior),'--bind',str(work),str(work),'--ro-bind',str(c),'/mnt/candidate',
         '--dev','/dev','--proc','/proc','--clearenv','--chdir','/mnt/candidate']
    if probe:cmd+=['--bind',str(work/'probe-runtime'),'/opt/step3c4/runtime','--bind',str(work/'probe-bin'),'/usr/local/bin']
    values={**env}
    if probe:values['PYTHONPATH']='/opt/step3c4/runtime/mdx_only:/opt/LongCat-Video:/opt'
    for k,v in values.items():cmd+=['--setenv',k,v]
    cmd+=list(map(str,command));started=time.monotonic()
    with (e/(name+'.log')).open('w') as log:
        r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=timeout)
    result=dict(exit_code=r.returncode,elapsed_s=round(time.monotonic()-started,3),command=cmd,
                candidate_read_only=True,network_disabled=True,gpu_devices_mounted=False,cloud_operations=0)
    (e/(name+'.json')).write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({name:result['exit_code']}),flush=True)
    return r.returncode
if a.step=='tests':
    code=run('reference-regressions',[python,'-B','-m','unittest','preflight.step3c4.tests.test_runtime','preflight.longcat_cost.test_cost','-v'],300)
    extra=run('migration-regressions',[python,'-B','-m','unittest','discover','-s','tests','-v'],120)
    raise SystemExit(code or extra)
if a.step=='migration-tests':
    raise SystemExit(run('migration-regressions',[python,'-B','-m','unittest','discover','-s','tests','-v'],120))
if a.step=='plans':
    code=run('candidate-image-plan-validation',[python,'-B','-m','preflight.longcat_cost','validate','--plan','plans/image.json'])
    if code:raise SystemExit(code)
    code=run('candidate-offline-audit',[python,'-B','-m','preflight.step3c4','audit'])
    raise SystemExit(code)
script=work/'candidate-cache-check.py'
script.write_text("import json\nfrom preflight.step3c4.runtime.prepare_runtime import verify_local_cache\nprint(json.dumps(verify_local_cache("+repr(str(prior/'jammy-opencv-apt/archives'))+','+repr(str(prior/'official-flash-wheel'))+")))\n")
code=run('cached-artifact-and-version-check',[python,'-B',script])
if code:raise SystemExit(code)
shutil.copytree(c/'preflight/step3c4/runtime',work/'probe-runtime',copy_function=shutil.copy2)
shutil.copytree(root/'usr/local/bin',work/'probe-bin',copy_function=shutil.copy2,symlinks=True)
code=run('candidate-original-cpu-probe',[python,'-B','/opt/step3c4/runtime/probe.py'],180,True)
if code:raise SystemExit(code)
code=run('candidate-image-plan-validation',[python,'-B','-m','preflight.longcat_cost','validate','--plan','plans/image.json'])
if code:raise SystemExit(code)
code=run('candidate-offline-audit',[python,'-B','-m','preflight.step3c4','audit'])
raise SystemExit(code)
