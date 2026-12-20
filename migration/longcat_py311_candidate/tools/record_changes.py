"""Exact active-vs-candidate source changes for review; never modifies active."""
import difflib
import hashlib
import json
from pathlib import Path

c=Path(__file__).resolve().parents[1];project=c.parents[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
rows=[];patch=[]
for path in sorted((c/'preflight').rglob('*'),key=lambda p:p.relative_to(c).as_posix()):
    if not path.is_file() or '__pycache__' in path.parts:continue
    rel=path.relative_to(c);old=project/rel
    status='ADDED' if not old.is_file() else 'UNCHANGED' if sha(old)==sha(path) else 'MODIFIED'
    rows.append(dict(path=rel.as_posix(),status=status,active_sha256=sha(old) if old.is_file() else None,candidate_sha256=sha(path)))
    if status=='MODIFIED':patch.extend(difflib.unified_diff(old.read_text().splitlines(True),path.read_text().splitlines(True),fromfile='active/'+rel.as_posix(),tofile='candidate/'+rel.as_posix()))
manifest=c/'manifests';manifest.mkdir(exist_ok=True)
(manifest/'proposed-file-changes.json').write_text(json.dumps(rows,indent=2)+'\n')
(manifest/'proposed-existing-file-changes.diff').write_text(''.join(patch))
print(json.dumps({status:sum(r['status']==status for r in rows) for status in ['MODIFIED','ADDED','UNCHANGED']}))
