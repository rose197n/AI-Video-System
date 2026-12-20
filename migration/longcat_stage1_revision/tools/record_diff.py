"""Show exactly how the Stage 1 adapter differs from the accepted candidate."""
import difflib
import json
from pathlib import Path
import sys
r=Path(__file__).resolve().parents[1];sys.path.insert(0,str(r))
from preflight.step3c4.core import sha_file
old=r.parent/'longcat_py311_candidate';rows=[];text=[]
paths={p.relative_to(r/'preflight').as_posix() for p in (r/'preflight').rglob('*') if p.is_file() and '__pycache__' not in p.parts}
paths|={p.relative_to(old/'preflight').as_posix() for p in (old/'preflight').rglob('*') if p.is_file() and '__pycache__' not in p.parts}
for name in sorted(paths):
    before=old/'preflight'/name;after=r/'preflight'/name
    status='ADDED' if not before.exists() else 'REMOVED' if not after.exists() else 'UNCHANGED' if sha_file(before)==sha_file(after) else 'MODIFIED'
    rows.append(dict(path='preflight/'+name,status=status,before_sha256=sha_file(before) if before.exists() else None,after_sha256=sha_file(after) if after.exists() else None))
    if status!='UNCHANGED':text.extend(difflib.unified_diff(before.read_text().splitlines(True) if before.exists() else [],after.read_text().splitlines(True) if after.exists() else [],fromfile='accepted/preflight/'+name,tofile='stage1/preflight/'+name))
(r/'manifests').mkdir(exist_ok=True)
(r/'manifests/adapter-changes.json').write_text(json.dumps(rows,indent=2)+'\n')
(r/'manifests/adapter-changes.diff').write_text(''.join(text))
print(json.dumps({x:sum(row['status']==x for row in rows) for x in ['UNCHANGED','MODIFIED','ADDED','REMOVED']}))
