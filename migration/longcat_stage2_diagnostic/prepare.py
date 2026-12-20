"""Offline sealing for this isolated proposal; never authorizes or imports Modal."""
from pathlib import Path
from stage2 import core as c


def main():
    paths = [c.EV+'/'+n for n in ['provider-evidence.json', 'assessment.json', 'preservation-verification.json', 'sdk-method-validation.json', 'ADDENDUM.md']]
    paths += [c.ATTEMPT+'/'+n for n in ['result.json', 'resource.json', 'remote-result.json', 'authorization-evidence.local.json']]
    paths += [c.S1+'/'+n for n in ['plans/image.json', 'plans/image.authorization.local.json', 'preflight/longcat_cost/locked-payload.json', 'manifests/revision.json']]
    paths += [p.relative_to(c.PROJECT).as_posix() for p in (c.PROJECT/c.S1/'preflight/step3c4/runtime').rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    paths += [c.S1+'/preflight/longcat_cost/state/dc0fba0933455c45c9303b2286f3d44f2f01a4147c905e78b915d3d3856b2a8b.claimed',
              'migration/longcat_py311_candidate/validation-stages.json']
    c.atomic(c.ROOT/'pins.json', {rel: c.sha(c.PROJECT/rel) for rel in sorted(set(paths))})
    contract, plan = c.recovery_contract(), c.make_plan()
    c.atomic(c.ROOT/'plans/recovery.json', contract); c.atomic(c.ROOT/'plans/stage2.json', plan)
    for kind, target in [('recovery', contract), ('stage2', plan)]:
        c.atomic(c.ROOT/'plans'/(kind+'.approval.template.json'), c.template(kind, target))
    c.atomic(c.ROOT/'manifests/fingerprints.json', dict(runtime=c.RUNTIME,
        recovery_contract=contract['fingerprint'], stage2_plan=plan['fingerprint'],
        adapter=plan['adapter_fingerprint'], inputs=plan['inputs_sha256'], approvals=False))
    print('Offline plans sealed; both approvals remain false.')


if __name__ == '__main__': main()
