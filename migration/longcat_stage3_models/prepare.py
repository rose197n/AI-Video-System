"""Seal Stage 3 only. Read prior stages; never create approvals or cloud resources."""
from stage3 import core as c


def main():
    paths=[c.MANIFEST,'migration/longcat_stage1_revision/preflight/step3c4/models.py',
           'migration/longcat_stage1_revision/preflight/step3c4/core.py',
           'migration/longcat_stage2_diagnostic/evidence/loopfix-account-pricing-verification-20261215T1730Z/pricing-evidence.json',
           'migration/longcat_py311_candidate/preflight/longcat_cost/remote.py']
    paths += [c.S2+'/'+n for n in ['plan.json','result.json','resource.json','remote-result.json','authorization.local.json']]
    paths += [p.relative_to(c.PROJECT).as_posix() for p in (c.STAGE2/'stage2').glob('*.py')]
    c.atomic(c.ROOT/'pins.json',{x:c.sha(c.PROJECT/x) for x in sorted(paths)})
    plan=c.make_plan();c.atomic(c.ROOT/'plans/models.json',plan)
    c.atomic(c.ROOT/'plans/models.approval.template.json',c.template(plan))
    c.atomic(c.ROOT/'manifests/fingerprints.json',dict(plan=plan['fingerprint'],adapter=plan['adapter_fingerprint'],
        runtime=plan['runtime_fingerprint'],model_manifest=plan['manifest_sha256'],inputs=plan['input_fingerprint'],
        stage2_billing=plan['stage2_billing'],stage3_failed_billing=plan['stage3_failed_billing'],
        stage3_corrected_failed_billing=plan['stage3_corrected_failed_billing'],
        stage3_mount_fix_failed_billing=plan['stage3_mount_fix_failed_billing'],
        stage3_readback_failed_billing=plan['stage3_readback_failed_billing'],approved=False))
    print('Stage 3 prepared locally; approval=false; billing='+plan['stage2_billing']['status']+
          '; stage3_failed_billing='+plan['stage3_failed_billing']['status']+
          '; stage3_corrected_failed_billing='+plan['stage3_corrected_failed_billing']['status']+
          '; stage3_mount_fix_failed_billing='+plan['stage3_mount_fix_failed_billing']['status']+
          '; stage3_readback_failed_billing='+plan['stage3_readback_failed_billing']['status'])


if __name__=='__main__':main()
