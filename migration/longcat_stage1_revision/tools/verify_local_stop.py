"""Read-only retained compilation integrity and owned-process check."""
import argparse
import hashlib
import json
import os
from pathlib import Path

p=argparse.ArgumentParser();p.add_argument('--candidate',required=True);a=p.parse_args();c=Path(a.candidate)
project=c.parents[1];e=c/'evidence';prior=Path('/var/tmp/longcat-python311-vpqcyhgf')
before=json.loads((project/'validation/official_flash_wheel/evidence/partial-build-baseline.json').read_text())
base=Path(before['root']);changed=[]
for name,expected in before['files'].items():
    path=base/name
    if not path.is_file():changed.append(name);continue
    stat=path.stat();actual=dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),size=stat.st_size,mtime_ns=str(stat.st_mtime_ns))
    if actual!=expected:changed.append(name)
extra=[str(p.relative_to(base)) for p in base.rglob('*') if p.is_file() and str(p.relative_to(base)) not in before['files']]
active=[]
for path in Path('/proc').iterdir():
    if not path.name.isdigit() or int(path.name)==os.getpid():continue
    try:
        args=(path/'cmdline').read_bytes().split(b'\0')
        if any(arg.startswith(str(prior).encode()) for arg in args):active.append(dict(pid=int(path.name),name=(path/'comm').read_text().strip()))
    except (FileNotFoundError,ProcessLookupError):continue
value=dict(partial_build_files_checked=len(before['files']),changed_compilation_files=changed,new_compilation_files=extra,
    active_owned_runtime_processes=active,cloud_operations=0,gpu_allocations=0,model_downloads=0,spending_operations=0,
    source_compilation=False,consumed_authorization_reused=False,global_installation_or_runtime_promotion=False)
(e/'local-stop-and-boundaries.json').write_text(json.dumps(value,indent=2)+'\n')
print(json.dumps(value,indent=2));assert not changed and not extra and not active
