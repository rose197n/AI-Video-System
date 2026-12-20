"""Local Stage 4 contract; importing this module cannot contact Modal."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import os
from pathlib import Path
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[1]
sys.path.insert(0, str(PROJECT/'migration/longcat_stage2_diagnostic'))
from stage2.core import Blocked, require, read, sha, fp, sealed, atomic, IMAGE, RUNTIME

S3 = 'migration/longcat_stage3_models'
KEY = 'ec8756a579b1dfb0e4708e206ca9cdf840975499a76bfbd1ad524f992ab9e8e8'
OUT = S3+'/outputs/'+KEY
S3_FP = 'ecc9ac1a835edfefc096d6ec6a90d4c829e81dc1f53e1b7ab0723a2425fab0d1'
MANIFEST = 'migration/longcat_stage1_revision/preflight/step3c4/models.json'
TERMINATION = S3+'/evidence/stage3-commit-recovery-20261216T0540Z/termination.json'
BILLING = S3+'/evidence/stage3-commit-recovery-billing.json'
PRICING = 'migration/longcat_stage2_diagnostic/evidence/loopfix-account-pricing-verification-20261215T1730Z/pricing-evidence.json'
VOLUME = 'longcat-stage3-original-models-v1'
VOLUME_ID = 'vo-RdH0KJIvOy2hGSOmNMb7hp'
REVIEW_DUE = '2026-12-18T18:10:07.706915Z'
PROFILE = dict(gpu='H200',gpu_count=1,cpu=4,ram_mib=262144,server_s=900,startup_s=120,
               deadline_s=870,child_s=840,cleanup_s=30,status_s=30,billing_s=20,max_gross_usd='2.25')
SCOPE = dict(gpu=True,model_loading=True,generation=False,rebuild=False,download=False,
             volume_write=False,volume_commit=False)


def verify_inputs():
    pins=read(ROOT/'pins.json')
    for rel,h in pins.items():
        p=PROJECT/rel
        require(not Path(rel).is_absolute() and '..' not in Path(rel).parts and
                not p.is_symlink() and p.is_file() and sha(p)==h,'PINNED_INPUT_CHANGED')
    m=read(PROJECT/MANIFEST)
    require(len(m['files'])==40 and sum(f['bytes'] for f in m['files'])==63163395226,'ORIGINAL_MANIFEST_REQUIRED')
    marker=read(PROJECT/OUT/'models-ready.json');remote=read(PROJECT/OUT/'remote-result.json')
    require(marker=={**remote,'stage':'MODEL_FILES_ONLY','production_approval':'UNREVIEWED'},'STAGE3_MARKER_BINDING')
    require(remote['plan_fingerprint']==S3_FP and remote['claim_key']==KEY and remote['image_id']==IMAGE and
            remote['volume_id']==VOLUME_ID and remote['commit_confirmed'] is True and
            remote['manifest_sha256']==sha(PROJECT/MANIFEST),'STAGE3_PREDECESSOR_BINDING')
    v=remote['verification']
    expected=dict(schema='longcat.models.v1',verified=True,files=40,bytes=63163395226,manifest_fingerprint=fp(m))
    require(v['integrity_recheck']==expected and v['entries']==[
        {k:f[k] for k in ['destination','sha256','bytes']} for f in m['files']],'STAGE3_ALL_FILES_REQUIRED')
    t=read(PROJECT/TERMINATION);pub=read(PROJECT/OUT/'publication.json')
    require(t['termination_confirmed'] is True and t['lifecycle_state']=='APP_STATE_STOPPED' and
            t['active_task_count']==t['environment_containers']==t['environment_gpus']==0 and
            t['task_result']=='GENERIC_STATUS_SUCCESS' and t['task_gpu_type']=='CPU' and
            t['task_id']==remote['task_id'],'STAGE3_TERMINATION_REQUIRED')
    require(pub['local_only'] is True and pub['cloud_execution_retries']==0 and
            pub['plan_fingerprint']==S3_FP and pub['claim_key']==KEY and
            pub['models_ready_sha256']==sha(PROJECT/OUT/'models-ready.json') and
            pub['remote_result_sha256']==sha(PROJECT/OUT/'remote-result.json') and
            pub['termination_evidence_sha256']==sha(PROJECT/TERMINATION),'STAGE3_PUBLICATION_REQUIRED')
    b=read(PROJECT/BILLING)
    require(b['query_ok'] is True and b['status']=='PROVIDER_REPORTED_CLOSED_HOUR' and
            b['invoice_settlement']=='UNVERIFIED' and b['app_id']==t['app_id'] and
            b['attempt_rows'] and all(x['object_id']==t['app_id'] for x in b['attempt_rows']) and
            sum(Decimal(x['cost']) for x in b['attempt_rows'])==Decimal(b['provider_reported_attempt_gross_usd']),
            'STAGE3_CLOSED_HOUR_COST_REQUIRED')
    return pins,m


def bundle():
    return fp([[p.name,sha(p)] for p in sorted((ROOT/'stage4').glob('*.py'))])


def make_plan():
    pins,m=verify_inputs()
    rates=read(PROJECT/PRICING)['provider_rates_response']['rates']
    pricing={k:rates[k] for k in ['gpu_hour_cost_h200','cpu_hour_cost','mem_gib_hour_cost','volume_storage_gib_month_cost','egress_gib_cost']}
    hourly=Decimal(pricing['gpu_hour_cost_h200'])+4*Decimal(pricing['cpu_hour_cost'])+256*Decimal(pricing['mem_gib_hour_cost'])
    cost=hourly*Decimal(1050)/3600
    return sealed(dict(schema='longcat.stage4.h200-model-load.v1',phase='model_load',workspace='nitish-70583',
        environment='main',sdk='1.7.0',image_id=IMAGE,runtime_fingerprint=RUNTIME,
        baseline=read(PROJECT/OUT/'plan.json')['baseline'],profile=PROFILE,scope=SCOPE,
        storage=dict(volume=VOLUME,volume_id=VOLUME_ID,version=2,reuse_existing=True,create_if_missing=False,
            delete_allowed=False,mount_path='/models',read_only=True,write_allowed=False,commit_allowed=False,
            storage_review_due_at_utc=REVIEW_DUE),
        manifest_sha256=sha(PROJECT/MANIFEST),manifest_fingerprint=fp(m),files=40,bytes=63163395226,
        predecessor_fingerprint=S3_FP,predecessor_marker_sha256=sha(PROJECT/OUT/'models-ready.json'),
        predecessor_billing_sha256=sha(PROJECT/BILLING),input_fingerprint=fp(pins),adapter_fingerprint=bundle(),
        mounts={n:sha(ROOT/'stage4'/n) for n in ['__init__.py','remote.py','loader.py','process.py','verifier.py']},
        pricing=pricing,pricing_basis='CAPTURED_20261215_RECONFIRM_BEFORE_EXECUTION',
        cost_scenario=dict(seconds=1050,hourly_usd=str(hourly),gross_usd=str(cost),
            headroom_usd=str(Decimal('2.25')-cost),measured=False,includes_new_storage=False),
        replay_dict='longcat-stage1-cpu-replay-v1',create_replay_dict=False))


def template(plan):
    return dict(schema='longcat.stage4.authorization.v1',approved=False,authorization_id='UNRESOLVED',
        attempts=1,fingerprint=plan['fingerprint'],max_gross_usd='2.25',operator_evidence=None,
        expires_at_utc=None,workspace='nitish-70583',environment='main',confirmed_available_credits_usd=None,
        confirmed_paid_spend_limit_usd=None,account_evidence=None,confirmed_pricing=None,pricing_evidence=None,
        acknowledge_read_only_existing_volume=False,acknowledge_storage_until_deleted=False,
        acknowledge_nonabsolute_budget=False,acknowledge_provider_usage_not_invoice=False,
        acknowledge_load_only_no_generation=False,acknowledge_unsigned_wheel=False)


def validate(plan,auth=None,now=None):
    require(plan==make_plan(),'PLAN_OR_LOCKED_INPUT_CHANGED')
    if auth is None:return
    require(auth.get('schema')=='longcat.stage4.authorization.v1' and auth.get('approved') is True and
            type(auth.get('attempts')) is int and auth['attempts']==1,'FRESH_STAGE4_APPROVAL_REQUIRED')
    require(auth.get('fingerprint')==plan['fingerprint'] and auth.get('max_gross_usd')=='2.25','EXACT_PLAN_BUDGET_REQUIRED')
    identity=auth.get('authorization_id','');prefix='longcat-stage4-'
    try:u=uuid.UUID(identity.removeprefix(prefix))
    except (ValueError,AttributeError):raise Blocked('NEW_STAGE4_UUID_REQUIRED') from None
    require(u.version==4 and identity==prefix+str(u),'NEW_STAGE4_UUID_REQUIRED')
    require(auth.get('workspace')=='nitish-70583' and auth.get('environment')=='main','WORKSPACE_CONFIRMATION_REQUIRED')
    require(isinstance(auth.get('operator_evidence'),str) and auth['operator_evidence'].strip(),'OPERATOR_EVIDENCE_REQUIRED')
    for k in template(plan):
        if k.startswith('acknowledge_'):require(auth.get(k) is True,'EXPLICIT_RISK_ACKNOWLEDGEMENTS_REQUIRED')
    try:
        credit=Decimal(auth['confirmed_available_credits_usd'])
        expiry=datetime.fromisoformat(auth['expires_at_utc'].replace('Z','+00:00'))
    except (KeyError,ValueError,TypeError,ArithmeticError,AttributeError):raise Blocked('ACCOUNT_EXPIRY_REQUIRED') from None
    now=now or datetime.now(timezone.utc)
    require(credit.is_finite() and credit>=Decimal('2.25') and auth.get('confirmed_paid_spend_limit_usd')=='0.00' and auth.get('account_evidence'),'ACCOUNT_CONFIRMATION_REQUIRED')
    require(auth.get('confirmed_pricing')==plan['pricing'] and auth.get('pricing_evidence'),'PRICING_CONFIRMATION_REQUIRED')
    require(expiry.tzinfo is not None and now+timedelta(seconds=870)<expiry<=now+timedelta(hours=24) and
            expiry<datetime.fromisoformat(REVIEW_DUE.replace('Z','+00:00')),'APPROVAL_OR_STORAGE_REVIEW_WINDOW_INVALID')


def owned(path):
    path=Path(path).absolute()
    require(not any(p.is_symlink() for p in [path,*path.parents]),'SYMLINK_STATE_REJECTED')
    p=path.resolve();require(any(p==(ROOT/x).resolve() or (ROOT/x).resolve() in p.parents for x in ['state','outputs']),'OWNED_STATE_REQUIRED')
    return p


def claim(plan,auth):
    validate(plan,auth);key=hashlib.sha256(auth['authorization_id'].encode()).hexdigest()
    require(not any(PROJECT.rglob(key+'.claimed')),'AUTHORIZATION_ALREADY_CONSUMED')
    path=owned(ROOT/'state'/(key+'.claimed'));path.parent.mkdir(parents=True,exist_ok=True)
    try:
        with path.open('x') as f:f.write(plan['fingerprint']);f.flush();os.fsync(f.fileno())
    except FileExistsError:raise Blocked('AUTHORIZATION_ALREADY_CONSUMED') from None
    return key,datetime.fromisoformat(auth['expires_at_utc'].replace('Z','+00:00')).timestamp()
