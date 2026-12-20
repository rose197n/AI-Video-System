"""Verify sealed Stage 1 proposal and all pre-existing workspace files."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

p=argparse.ArgumentParser();p.add_argument('--project',required=True);a=p.parse_args();project=Path(a.project).resolve()
revision=project/'migration/longcat_stage1_revision';e=revision/'evidence';sys.path.insert(0,str(revision))
from preflight.longcat_cost import stage1_config as cfg
from preflight.step3c4 import core
from preflight.step3c4.runtime.prepare_runtime import runtime_fingerprint

sealed=json.loads((revision/'manifests/revision.json').read_text())
assert all(core.sha_file(revision/name)==digest for name,digest in sealed['files'])
assert core.fingerprint(sealed['files'])==sealed['fingerprints']['revision_bundle']
plan=json.loads((revision/'plans/image.json').read_text());cfg.validate(plan)
auth=json.loads((revision/'plans/image.authorization.template.json').read_text())
try:cfg.validate(plan,auth)
except cfg.Blocked as error:assert str(error)=='FRESH_STAGE1_APPROVAL_REQUIRED'
else:raise AssertionError('UNAPPROVED_TEMPLATE_ACCEPTED')
before=json.loads((e/'workspace-baseline.json').read_text());changed={}
for name,expected in before.items():
    path=project/name
    if not path.is_file():changed[name]={'missing':True};continue
    stat=path.stat();actual=dict(sha256=core.sha_file(path),size=stat.st_size,mtime_ns=str(stat.st_mtime_ns))
    if actual!=expected:changed[name]=dict(expected=expected,actual=actual)
current={p.relative_to(project).as_posix() for p in project.rglob('*') if p.is_file() and '.git' not in p.relative_to(project).parts}
unexpected=[n for n in current-set(before) if not (n.startswith('migration/longcat_stage1_revision/') or n=='docs/longcat-stage1-execution-preparation.md')]
db=project/'library/memory.sqlite3'
with sqlite3.connect(db.as_uri()+'?mode=ro&immutable=1',uri=True) as conn:records=conn.execute('SELECT count(*) FROM records').fetchone()[0]
value=dict(pass_=not changed and not unexpected,pre_existing_files=len(before),changed_existing_files=changed,unexpected_new_files=unexpected,
    production_records=records,production_db_sha256=core.sha_file(db),runtime_fingerprint=runtime_fingerprint(),
    revision_bundle_verified=True,stage1_plan_valid=True,authorization_template_blocked=True,
    prior_118_tests_repeated=False,cloud_execution_authorized=False,production_promoted=False,
    consumed_authorization_reused=False,cloud_operations=0,gpu_allocations=0,model_downloads=0,spending_operations=0)
(e/'revision-verification.json').write_text(json.dumps(value,indent=2)+'\n')
print(json.dumps(value,indent=2));assert value['pass_']
