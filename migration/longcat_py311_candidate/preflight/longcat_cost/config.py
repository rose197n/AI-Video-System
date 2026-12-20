"""Unchanged quality baseline; distinct execution contracts and exact arithmetic."""
from copy import deepcopy
from decimal import Decimal as D
from pathlib import Path
import re

from preflight.step3c4 import core as reference
from preflight.step3c4.media import check_image, check_speech

ROOT = Path(__file__).parent
Blocked = reference.Blocked
FUNCTION_CPU = D('0.0000131')
FUNCTION_RAM = D('0.00000222')
GPU = {'H200': D('.001386'), 'H100': D('.001192'), 'A100-80GB': D('.000747'),
       'L40S': D('.000553'), 'RTX-PRO-6000': D('.000942')}
PROFILES = {
    'image': dict(budget='1.00', timeout=1800, deadline=1770, command=1650, gpu=None, cpu=2, ram=8),
    'models': dict(budget='0.25', timeout=2700, deadline=2670, command=2520, gpu=None, cpu=2, ram=4),
    'first': dict(budget='6.00', timeout=2700, deadline=2670, command=2520, gpu='H200', cpu=4, ram=256),
}


def digest():
    files = [[p.relative_to(ROOT).as_posix(), reference.sha_file(p)] for p in sorted(ROOT.rglob('*'),key=lambda p:p.relative_to(ROOT).as_posix())
             if p.is_file() and not set(p.relative_to(ROOT).parts) & {'state', 'outputs', '__pycache__'}
             and not p.name.endswith(('.local.json', '.pyc'))]
    return reference.fingerprint(files)


def rate(gpu='H200', cpu=4, ram=256, kind='function'):
    if cpu < 0 or ram < 0 or kind not in {'function', 'sandbox'}:
        raise Blocked('INVALID_RESOURCE_SCENARIO')
    if kind == 'function':
        return (GPU[gpu] if gpu else D(0)) + D(str(cpu))*FUNCTION_CPU + D(str(ram))*FUNCTION_RAM
    return (GPU[gpu] if gpu else D(0)) + D(str(cpu))*D('.00003942') + D(str(ram))*D('.00000667')


def economics():
    rows = []
    for gpu, cpu, ram, kind in [('H200',4,256,'sandbox'),('H200',4,256,'function'),
                                ('H200',2,128,'function'),('H100',2,128,'function'),
                                ('A100-80GB',2,128,'function'),('L40S',2,128,'function'),
                                ('RTX-PRO-6000',2,128,'function')]:
        r = rate(gpu,cpu,ram,kind)
        rows.append(dict(gpu=gpu,cpu=cpu,ram_gib=ram,kind=kind,hour_usd=str(r*3600),
                         thresholds_s={str(b):str(D(b)/r) for b in ['0.05','0.50','1.00']},
                         costs_usd={str(s):str(r*s) for s in [120,240,300,600,900,1800,2700]},
                         runtime='UNMEASURED', quality='UNVERIFIED'))
    return {'basis':'calculated full-request compute only; no measured runtime or approvals', 'scenarios':rows}


def fingerprint(plan):
    copy = deepcopy(plan)
    copy.pop('fingerprint',None)
    for a in copy.get('assets',[]):
        a.pop('path',None)
    return reference.fingerprint(copy)


def make_plan(phase='image'):
    from preflight.step3c4.runtime.prepare_runtime import runtime_fingerprint
    p = {'schema':'longcat.cost.migration.v1','runtime_fingerprint':runtime_fingerprint(),'phase':phase,'profile':deepcopy(PROFILES[phase]),
         'baseline':deepcopy(reference.BASELINE),'locked_bundle':reference.package_digest(),
         'cost_bundle':digest(),'manifest_sha256':reference.sha_file(reference.ROOT/'models.json'),
         'image_receipt':None,'models_receipt':None,'assets':[],
         'operator':dict(character_id=None,identity_revision=None,prompt=None,dialogue=None),
         'delivery':dict(crop_approved=False,width=702,height=1248,frames=300),
         'storage':dict(models='longcat-migration-models-v1',outputs='longcat-migration-outputs-v1',
                        claims='longcat-migration-claims-v1',create=False),
         'acknowledge_platform_rescheduling':False}
    p['fingerprint'] = fingerprint(p)
    return p


def auth_template(plan):
    return dict(approved=False,authorization_id='UNRESOLVED',attempts=1,
                phase=plan['phase'],fingerprint=fingerprint(plan),
                max_gross_usd=plan['profile']['budget'],operator_evidence=None)


def validate(p, auth=None):
    phase = p.get('phase')
    if phase not in PROFILES or p.get('schema') != 'longcat.cost.migration.v1':
        raise Blocked('INVALID_COST_PLAN')
    from preflight.step3c4.runtime.prepare_runtime import runtime_fingerprint
    if p.get('runtime_fingerprint')!=runtime_fingerprint():raise Blocked('RUNTIME_CHANGED')
    if p.get('baseline') != reference.BASELINE or p.get('profile') != PROFILES[phase]:
        raise Blocked('QUALITY_OR_RESOURCE_PROFILE_CHANGED')
    if p.get('fingerprint') != fingerprint(p):
        raise Blocked('PLAN_CHANGED')
    if p.get('locked_bundle') != reference.package_digest() or p.get('cost_bundle') != digest():
        raise Blocked('IMPLEMENTATION_CHANGED')
    if p.get('manifest_sha256') != reference.sha_file(reference.ROOT/'models.json'):
        raise Blocked('MANIFEST_CHANGED')
    storage = p.get('storage',{})
    if any(not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}',storage.get(k,'')) for k in ['models','outputs','claims']):
        raise Blocked('INVALID_STORAGE_NAMES')
    prof = p['profile']
    if rate(prof['gpu'],prof['cpu'],prof['ram'])*D(str(prof['timeout'])) + D('.10') > D(prof['budget']):
        raise Blocked('BUDGET_INFEASIBLE')
    if phase != 'image':
        r = p.get('image_receipt') or {}
        if any(r.get(k) is not True for k in ['imports_passed','commercial_mdx_only','no_gpu_build']):
            raise Blocked('IMAGE_PROBE_REQUIRED')
        if not re.fullmatch('im-[A-Za-z0-9]+',r.get('modal_image_id','')):
            raise Blocked('PREPARED_IMAGE_REQUIRED')
        if any(r.get(k) != p[k] for k in ['locked_bundle','cost_bundle','manifest_sha256','runtime_fingerprint']):
            raise Blocked('IMAGE_RECEIPT_MISMATCH')
    if phase == 'first':
        m = p.get('models_receipt') or {}
        if m.get('verified') is not True or m.get('manifest_sha256') != p['manifest_sha256'] or m.get('volume') != storage['models']:
            raise Blocked('PREPARED_MODELS_REQUIRED')
        if p.get('acknowledge_platform_rescheduling') is not True:
            raise Blocked('PLATFORM_RESCHEDULING_ACK_REQUIRED')
        if p.get('delivery') != dict(crop_approved=True,width=702,height=1248,frames=300):
            raise Blocked('CROP_APPROVAL_REQUIRED')
        if not all(isinstance(p['operator'].get(k),str) and p['operator'][k].strip()
                   for k in ['character_id','identity_revision','prompt','dialogue']):
            raise Blocked('OPERATOR_INPUTS_REQUIRED')
        if sorted(a.get('role','') for a in p.get('assets',[])) != ['image','speech']:
            raise Blocked('APPROVED_IMAGE_AND_SPEECH_REQUIRED')
        for a in p['assets']:
            if not a.get('asset_id') or not a.get('approval_evidence'):
                raise Blocked('ASSET_APPROVAL_REQUIRED')
            try:
                if reference.sha_file(Path(a['path'])) != a['sha256']:
                    raise Blocked('ASSET_MODIFIED')
            except (OSError,KeyError):
                raise Blocked('ASSET_MISSING') from None
            (check_image if a['role']=='image' else check_speech)(Path(a['path']))
    if auth is not None:
        if auth.get('approved') is not True or auth.get('attempts') != 1 or not auth.get('operator_evidence'):
            raise Blocked('EXPLICIT_AUTHORIZATION_REQUIRED')
        if not auth.get('authorization_id') or auth['authorization_id']=='UNRESOLVED':
            raise Blocked('AUTHORIZATION_ID_REQUIRED')
        if auth.get('fingerprint') != fingerprint(p) or auth.get('phase') != phase:
            raise Blocked('AUTHORIZATION_MISMATCH')
        if reference.amount(auth.get('max_gross_usd')) < D(prof['budget']):
            raise Blocked('BUDGET_NOT_AUTHORIZED')
