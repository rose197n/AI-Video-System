"""Seal only this isolated candidate; always write UNAPPROVED plan templates."""
import hashlib
import json
from pathlib import Path
import sys

CANDIDATE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(CANDIDATE))
from preflight.step3c4 import core
from preflight.longcat_cost import config
from preflight.step3c4.runtime.prepare_runtime import runtime_fingerprint

def seal():
    base=CANDIDATE/'preflight/step3c4';cost=CANDIDATE/'preflight/longcat_cost'
    files=[dict(path=p.relative_to(base).as_posix(),sha256=core.sha_file(p)) for p in sorted(base.rglob('*'),key=lambda p:p.relative_to(base).as_posix())
           if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc' and not set(p.relative_to(base).parts)&{'state','outputs','cache','build'}]
    core.atomic_json(cost/'locked-payload.json',dict(files=files))
    plans=CANDIDATE/'plans';plans.mkdir(exist_ok=True)
    fps={}
    for phase in config.PROFILES:
        plan=config.make_plan(phase)
        core.atomic_json(plans/(phase+'.json'),plan)
        core.atomic_json(plans/(phase+'.authorization.template.json'),config.auth_template(plan))
        fps[phase]=plan['fingerprint']
    stages=json.loads((CANDIDATE/'validation-stages.json').read_text())
    for stage in stages['stages']:
        if stage['stage'] not in {'kernel_bf16','model_load'}:continue
        phase=stage['stage']
        plan=dict(schema='longcat.migration.diagnostic-review.v1',phase=phase,profile=stage,
            baseline=core.BASELINE,runtime_fingerprint=runtime_fingerprint(),locked_bundle=core.package_digest(),cost_bundle=config.digest(),
            models_manifest_sha256=core.sha_file(base/'models.json'),execution_adapter='NOT_CONNECTED_REVIEW_ONLY',
            image_receipt=None,models_receipt=None,prior_stage_receipt=None,promoted=False)
        plan['fingerprint']=core.fingerprint(plan)
        core.atomic_json(plans/(phase+'.review.json'),plan)
        core.atomic_json(plans/(phase+'.authorization.template.json'),dict(approved=False,authorization_id='UNRESOLVED',
            phase=phase,fingerprint=plan['fingerprint'],attempts=1,max_gross_usd=stage['max_gross_usd'],operator_evidence=None))
        fps[phase]=plan['fingerprint']
    all_files=[[p.relative_to(CANDIDATE).as_posix(),core.sha_file(p)] for p in sorted(CANDIDATE.rglob('*'),key=lambda p:p.relative_to(CANDIDATE).as_posix())
        if p.is_file() and not set(p.relative_to(CANDIDATE).parts)&{'evidence','plans','manifests','__pycache__','outputs','state','cache'} and p.suffix!='.pyc']
    new=dict(runtime_fingerprint=runtime_fingerprint(),locked_bundle=core.package_digest(),cost_bundle=config.digest(),
             review_bundle=core.fingerprint(all_files),models_manifest_sha256=core.sha_file(base/'models.json'),plans=fps)
    core.atomic_json(CANDIDATE/'manifests/review-bundle.json',dict(files=all_files,fingerprints=new,promoted=False))
    project=CANDIDATE.parents[1]
    original=json.loads((project/'preflight/longcat_cost/state/image.json').read_text())
    changes=dict(active_image_plan=original['fingerprint'],active_locked_bundle=original['locked_bundle'],active_cost_bundle=original['cost_bundle'],
        active_runtime_fingerprint=None,active_runtime_fingerprint_note='No standalone runtime fingerprint in the original active schema',candidate=new,
        model_manifest_unchanged=new['models_manifest_sha256']==original['manifest_sha256'],active_configuration_modified=False,cloud_execution_authorized=False)
    core.atomic_json(CANDIDATE/'manifests/fingerprint-changes.json',changes)
    print(json.dumps(changes,indent=2))
    return new

if __name__=='__main__':seal()
