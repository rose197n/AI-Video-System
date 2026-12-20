"""Seal local files only; never create an authorization or contact a provider."""
from stage4 import core as c


def main():
    paths=[c.MANIFEST,c.TERMINATION,c.BILLING,c.PRICING]
    paths += [c.OUT+'/'+n for n in ['models-ready.json','remote-result.json','publication.json','plan.json','result.json','resource.json']]
    for folder in ['migration/longcat_stage1_revision/preflight/step3c4/runtime',
                   'migration/longcat_stage2_diagnostic/stage2']:
        paths += [p.relative_to(c.PROJECT).as_posix() for p in (c.PROJECT/folder).rglob('*')
                  if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc']
    paths += ['migration/longcat_stage1_revision/preflight/step3c4/'+n for n in ['core.py','models.py']]
    paths += [c.S3+'/stage3/'+n for n in ['verifier.py','process.py']]
    paths += ['migration/longcat_py311_candidate/validation-stages.json',
              'migration/longcat_py311_candidate/plans/model_load.review.json']
    c.atomic(c.ROOT/'pins.json',{p:c.sha(c.PROJECT/p) for p in sorted(set(paths))})
    plan=c.make_plan()
    c.atomic(c.ROOT/'plans/load.json',plan)
    c.atomic(c.ROOT/'plans/load.approval.template.json',c.template(plan))
    c.atomic(c.ROOT/'manifests/fingerprints.json',dict(plan=plan['fingerprint'],adapter=plan['adapter_fingerprint'],
        inputs=plan['input_fingerprint'],runtime=plan['runtime_fingerprint'],model_manifest=plan['manifest_sha256'],
        predecessor=plan['predecessor_fingerprint'],approved=False,execution='NOT_RUN'))
    print('Stage 4 sealed locally; approval=false; execution=NOT_RUN')


if __name__=='__main__':main()
