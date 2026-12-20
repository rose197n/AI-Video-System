"""Verify sealed review bundle and every draft, granting no authorization."""
import json
from pathlib import Path
import sys

c=Path(__file__).resolve().parents[1];sys.path.insert(0,str(c))
from preflight.step3c4 import core
from preflight.longcat_cost import config
from preflight.step3c4.runtime.prepare_runtime import runtime_fingerprint

manifest=json.loads((c/'manifests/review-bundle.json').read_text())
assert all(core.sha_file(c/path)==digest for path,digest in manifest['files'])
assert core.fingerprint(manifest['files'])==manifest['fingerprints']['review_bundle']
assert runtime_fingerprint()==manifest['fingerprints']['runtime_fingerprint']
assert core.package_digest()==manifest['fingerprints']['locked_bundle'] and config.digest()==manifest['fingerprints']['cost_bundle']
results={}
for phase in config.PROFILES:
    p=json.loads((c/'plans'/(phase+'.json')).read_text());assert p['fingerprint']==config.fingerprint(p)
    try:config.validate(p);status='STRUCTURAL_PASS_NOT_AUTHORIZED'
    except config.Blocked as error:
        assert phase!='image' and str(error)=='IMAGE_PROBE_REQUIRED'
        status='BLOCKED_IMAGE_RECEIPT_REQUIRED'
    results[phase]=status
for phase in ['kernel_bf16','model_load']:
    p=json.loads((c/'plans'/(phase+'.review.json')).read_text());fp=p.pop('fingerprint')
    assert core.fingerprint(p)==fp and p['execution_adapter']=='NOT_CONNECTED_REVIEW_ONLY'
    results[phase]='REVIEW_ONLY_ADAPTER_NOT_CONNECTED'
for path in (c/'plans').glob('*.authorization.template.json'):
    a=json.loads(path.read_text());assert a['approved'] is False and a['authorization_id']=='UNRESOLVED' and a['operator_evidence'] is None
out=dict(review_bundle_verified=True,runtime_fingerprint=runtime_fingerprint(),plans=results,
    all_five_templates_unapproved=True,execution_authorized=False,promoted=False)
(c/'evidence/review-verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
