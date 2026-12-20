"""Seal the isolated two-H200 comparison against the completed Stage 5 A run."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
from pathlib import Path
import sys
import uuid

from .media import ASSETS, OUTPUT_LIMIT, decode_reference, sha_file
from .policy import CAP, CRITERIA, PARALLEL, PROFILE, SCHEMA

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[1]
STAGE4 = ROOT.parent/'longcat_stage4_load'
STAGE1 = ROOT.parent/'longcat_stage1_revision'
A_DIR = ROOT.parent/'longcat_stage5_profile/outputs/15fd881cd7109bd4d165d6bdd821311c45ec92f39609d7057c4363987c3868d0'
A_FINGERPRINT = '51c33e56279232b3bf9fd76754b966d46dd6f28b59ff8f45e980dfc386d64a50'
A_PINS = {
    'video/receipt.json': '151b395c7212cecef8a6df1917d4f51d923c334cd3209c20574a3d4bef5565fd',
    'video/delivery.mp4': '9bbe934b82b778e7ace117b5fcf5e02dba83cf31801627823fd32707a0387cca',
    'termination-20261218T122502Z.json': '977a37abf2483f88533e0f89d57902b82ca0b77d8cc239151bb60e45acf15399',
    'local-playback-evidence.json': '6dfbc62aae1400d9743ebc5df20fdc43790f03422a9ad64941c93b4298b092be',
    'billing-from-december-csv.json': '17bfc17c50de06ca42406945031d151b31c4e4d14e48f123297126f75887c43a',
    'benchmark-assessment.json': '17aeab36bdba12ad2aca55797bb81da9c9f8ee82670ed2c9a5f59a40bb7f2b83',
}
sys.path.insert(0,str(STAGE4))
sys.path.insert(0,str(STAGE1))
from stage4.core import atomic, fp, read, require, sealed, sha, Blocked
from preflight.step3c4.media import check_image, check_speech

NAME = SCHEMA
AUTH = 'longcat.stage5.cp2.authorization.v1'
AUTH_PREFIX = 'longcat-stage5-cp2-'
ACK = ('read_only_volume', 'ongoing_storage', 'nonabsolute_budget', 'provider_usage_not_invoice',
       'unsigned_wheel', 'input_upload_and_output_transfer', 'two_gpu_runtime_and_quality_unverified')


def local_inputs(path):
    """Bind the selected bytes and instructions before execution approval."""
    submission = read(path)
    require(isinstance(submission,dict),'OPERATOR_INPUTS_REQUIRED')
    fields = ('character_id','identity_revision','prompt','dialogue','reference_approval','speech_approval')
    operator = {}
    for name in fields:
        val = submission.get(name)
        require(isinstance(val,str) and val.strip() and len(val)<=8000,'OPERATOR_INPUT_MISSING_'+name.upper())
        operator[name] = val
    local, assets = {}, {}
    for name, field, check in [('reference.png','reference_path',check_image),('speech.wav','speech_path',check_speech)]:
        raw = submission.get(field)
        require(isinstance(raw,str) and bool(raw),'OPERATOR_ASSET_PATH_REQUIRED')
        source = Path(raw).expanduser().absolute()
        require(source.is_file() and not source.is_symlink() and source.stat().st_size<=ASSETS[name],'INPUT_FILE_INVALID')
        digest = sha_file(source)
        spec = check(source)
        if name=='reference.png':
            decode_reference(source,spec)
        require(sha_file(source)==digest,'INPUT_CHANGED_DURING_CHECK')
        local[name] = source
        assets[name] = dict(sha256=digest,bytes=source.stat().st_size,format=spec)
    return dict(operator=operator,assets=assets),local


def source_mounts():
    mounts = {}
    for name in ('__init__.py','media.py','remote.py','worker.py','profile_runner.py','cp_runner.py',
                 'policy.py','ranks.py'):
        mounts['stage5/'+name]=ROOT/'stage5'/name
    for name in ('__init__.py','remote.py','process.py','verifier.py'):
        mounts['stage4/'+name]=STAGE4/'stage4'/name
    return mounts


def make_plan(submission=None):
    reference = read(A_DIR/'plan.json')
    require(reference['fingerprint']==A_FINGERPRINT
            and sealed({k:v for k,v in reference.items() if k!='fingerprint'})==reference,
            'PROFILE_A_PLAN_CHANGED')
    evidence = dict(reference['evidence'])
    for path,digest in evidence.items():
        require(sha(PROJECT/path)==digest,'PROFILE_A_PREDECESSOR_CHANGED')
    for name,digest in A_PINS.items():
        path = A_DIR/name
        require(sha(path)==digest,'PROFILE_A_ARTIFACT_CHANGED')
        evidence[path.relative_to(PROJECT).as_posix()] = digest
    evidence[(A_DIR/'plan.json').relative_to(PROJECT).as_posix()] = sha(A_DIR/'plan.json')
    bound, paths = local_inputs(submission) if submission else (None,{})
    require(bound is None or bound==reference['operator_inputs'],'CP2_REQUIRES_EXACT_PROFILE_A_INPUTS')
    rates = {k:Decimal(v) for k,v in reference['pricing'].items()}
    hourly = (2*rates['gpu_hour_cost_h200'] + 4*rates['cpu_hour_cost']
              + 256*rates['mem_gib_hour_cost'])
    window = PROFILE['startup_s'] + PROFILE['server_s'] + PROFILE['cleanup_s']
    cost = hourly*window/3600
    storage = Decimal(reference['bytes'])/1024**3*rates['volume_storage_gib_month_cost']*window/(30*86400)
    egress = Decimal(OUTPUT_LIMIT)/1024**3*rates['egress_gib_cost']
    total = cost + storage + egress
    require(total < Decimal(CAP),'BUDGET_SCENARIO_INSUFFICIENT')
    control = read(A_DIR/'benchmark-assessment.json')
    billing = read(A_DIR/'billing-from-december-csv.json')
    body = {k:v for k,v in reference.items() if k!='fingerprint'}
    body.update(schema=SCHEMA, profile=PROFILE, parallel=PARALLEL, operator_inputs=bound,
        evidence=evidence, mounts={name:sha(p) for name,p in source_mounts().items()},
        controller_sha256=fp({p.name:sha(p) for p in sorted((ROOT/'stage5').glob('*.py'))}),
        benchmark=dict(control_fingerprint=A_FINGERPRINT, metrics=dict(
            denoising_seconds=control['phase_totals']['denoising']['wall_seconds'],
            controller_seconds=control['controller_elapsed_seconds'],
            provider_gross_usd=billing['provider_reported_gross_usd']), criteria=CRITERIA),
        budget=dict(upper_scenario_seconds=window, compute_usd=str(cost), existing_storage_usd=str(storage),
                    egress_usd=str(egress), total_usd=str(total), hourly_usd=str(hourly)))
    require(reference['max_gross_usd']==CAP,'PROFILE_A_GROSS_CEILING_CHANGED')
    plan = sealed(body)
    return plan, paths


def pending(plan):
    return dict(schema=AUTH, approved=False, authorization_id=AUTH_PREFIX+str(uuid.uuid4()),
                attempts=1, fingerprint=plan['fingerprint'], max_gross_usd=CAP,workspace=plan['workspace'],
                environment=plan['environment'],expires_at_utc=None,operator_evidence=None,
                account_evidence=None,pricing_evidence=None,confirmed_available_credits_usd=None,
                confirmed_paid_spend_limit_usd=None,confirmed_pricing=None,
                confirmed_asset_sha256=None,confirmed_delivery=None,
                **{'acknowledge_'+k:False for k in ACK})


def validate_authorization(plan, auth):
    require(plan['operator_inputs'] is not None,'APPROVED_INPUTS_REQUIRED')
    require(auth.get('schema')==AUTH and auth.get('approved') is True and type(auth.get('attempts')) is int
            and auth['attempts']==1 and auth.get('fingerprint')==plan['fingerprint']
            and auth.get('max_gross_usd')==CAP and auth.get('workspace')==plan['workspace']
            and auth.get('environment')==plan['environment'],'EXACT_STAGE5_APPROVAL_REQUIRED')
    assets = {name: asset['sha256'] for name, asset in plan['operator_inputs']['assets'].items()}
    require(auth.get('confirmed_asset_sha256')==assets,'OPERATOR_ASSET_USE_CONFIRMATION_REQUIRED')
    require(auth.get('confirmed_delivery')==plan['delivery'],'OPERATOR_CROP_APPROVAL_REQUIRED')
    require(all(auth.get('acknowledge_'+k) is True for k in ACK),'STAGE5_ACKNOWLEDGEMENTS_REQUIRED')
    require(all(isinstance(auth.get(k),str) and auth[k].strip() for k in
                ('operator_evidence','account_evidence','pricing_evidence')),'APPROVAL_EVIDENCE_REQUIRED')
    require(auth.get('confirmed_pricing')==plan['pricing']
            and auth.get('confirmed_paid_spend_limit_usd')=='0.00','CURRENT_ACCOUNT_AND_RATES_REQUIRED')
    identity = auth.get('authorization_id','')
    try:
        auth_uuid = uuid.UUID(identity.removeprefix(AUTH_PREFIX))
        expiry = datetime.fromisoformat(auth['expires_at_utc'].replace('Z','+00:00'))
        review = datetime.fromisoformat(plan['storage']['storage_review_due_at_utc'].replace('Z','+00:00'))
        credits = Decimal(auth['confirmed_available_credits_usd'])
    except (AttributeError,TypeError,ValueError,KeyError,ArithmeticError):
        raise Blocked('APPROVAL_FIELDS_INVALID') from None
    now = datetime.now(timezone.utc)
    require(identity==AUTH_PREFIX+str(auth_uuid) and auth_uuid.version==4 and expiry.tzinfo is not None
            and now+timedelta(seconds=PROFILE['deadline_s'])<expiry<=now+timedelta(hours=24)
            and expiry<review and credits.is_finite() and credits>=Decimal(CAP),'APPROVAL_WINDOW_OR_CREDITS_INVALID')
    return hashlib.sha256(identity.encode()).hexdigest(),expiry.timestamp()
