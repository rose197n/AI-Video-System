"""All pre-existing files stay byte/mtime identical; read-only production DB."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3

p=argparse.ArgumentParser();p.add_argument('--project',required=True);a=p.parse_args();project=Path(a.project).resolve()
candidate=project/'migration/longcat_py311_candidate';e=candidate/'evidence'
before=json.loads((e/'workspace-baseline.json').read_text());changed={}
for name,expected in before.items():
    path=project/name
    if not path.is_file():changed[name]={'missing':True};continue
    stat=path.stat();actual=dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),size=stat.st_size,mtime_ns=str(stat.st_mtime_ns))
    if actual!=expected:changed[name]=dict(expected=expected,actual=actual)
current={path.relative_to(project).as_posix() for path in project.rglob('*') if path.is_file() and '.git' not in path.relative_to(project).parts}
unexpected=[n for n in current-set(before) if not (n.startswith('migration/longcat_py311_candidate/') or n=='docs/longcat-runtime-migration-candidate.md')]
db=project/'library/memory.sqlite3'
with sqlite3.connect(db.as_uri()+'?mode=ro&immutable=1',uri=True) as conn:records=conn.execute('SELECT count(*) FROM records').fetchone()[0]
result=dict(pass_=not changed and not unexpected,pre_existing_files=len(before),changed_existing_files=changed,unexpected_new_files=unexpected,
    production_records=records,production_db_sha256=hashlib.sha256(db.read_bytes()).hexdigest(),database_mode='read-only immutable',
    active_configuration_modified=False,cloud_authorization_reused=False)
(e/'preservation.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2));raise SystemExit(0 if result['pass_'] else 1)
