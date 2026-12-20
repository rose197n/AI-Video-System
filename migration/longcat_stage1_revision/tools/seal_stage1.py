"""Seal Stage 1 sources and create exactly one unapproved image plan."""
import json
from pathlib import Path
import sys

REVISION=Path(__file__).resolve().parents[1];sys.path.insert(0,str(REVISION))
from preflight.longcat_cost import stage1_config as config
from preflight.step3c4 import core
from preflight.step3c4.runtime.prepare_runtime import runtime_fingerprint

def seal():
    accepted=REVISION.parent/'longcat_py311_candidate'
    prior=json.loads((accepted/'manifests/fingerprint-changes.json').read_text())['candidate']
    assert runtime_fingerprint()==prior['runtime_fingerprint']
    assert core.package_digest()==prior['locked_bundle']
    plan=config.make_plan();config.validate(plan)
    core.atomic_json(REVISION/'plans/image.json',plan)
    core.atomic_json(REVISION/'plans/image.authorization.template.json',config.auth_template(plan))
    files=[[p.relative_to(REVISION).as_posix(),core.sha_file(p)] for p in sorted(REVISION.rglob('*'),key=lambda p:p.relative_to(REVISION).as_posix())
        if p.is_file() and not set(p.relative_to(REVISION).parts)&{'evidence','plans','manifests','state','outputs','__pycache__'} and p.suffix!='.pyc']
    value=dict(runtime_fingerprint=runtime_fingerprint(),locked_bundle=core.package_digest(),adapter_bundle=config.digest(),
        revision_bundle=core.fingerprint(files),image_plan_fingerprint=plan['fingerprint'],scope='CPU_IMAGE_STAGE1_ONLY',approved=False,
        accepted_image_plan_fingerprint=prior['plans']['image'],accepted_adapter_bundle=prior['cost_bundle'])
    core.atomic_json(REVISION/'manifests/revision.json',dict(files=files,fingerprints=value))
    print(json.dumps(value,indent=2))

if __name__=='__main__':seal()
