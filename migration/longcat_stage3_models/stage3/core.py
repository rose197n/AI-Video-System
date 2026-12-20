"""Stage 3 scope, immutable inputs and fresh authorization. All validation is local."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[1]
STAGE2 = PROJECT/'migration/longcat_stage2_diagnostic'
sys.path.insert(0, str(STAGE2))
from stage2 import core as prior
from stage2.core import Blocked, require, read, sha, fp, sealed, atomic

S2 = 'migration/longcat_stage2_diagnostic/outputs/61cdc7beaa773af9880b62c7cf9f4e0a9cdeb9439af00f0d10e3ec5b2eaad8f7'
MANIFEST = 'migration/longcat_stage1_revision/preflight/step3c4/models.json'
VOLUME = 'longcat-stage3-original-models-v1'
VOLUME_ID = 'vo-RdH0KJIvOy2hGSOmNMb7hp'
FAILED_APP = 'ap-zUkSEm9PF3hMnfigfQNOak'
CORRECTED_FAILED_APP = 'ap-LSysHYyDMTnEqFFljPfJKH'
MOUNT_FIX_FAILED_APP = 'ap-Rk7KBs66eKTJkoZwX5OuGr'
READBACK_FAILED_APP = 'ap-oB4Xn9nuJlsaciEtvPnqRD'
READBACK_CLAIM_KEY = '3521427bdf0e668ed5ed9b9a755f366d729b43c9c0e38243750ee02cde070602'
READBACK_PLAN_FINGERPRINT = '577195c00695f1c112c13ab221cd73e524056b71443fdf1d9fb7014159b5324c'
READBACK_RECEIPT_SHA256 = '108650186a38d8093ddc94f5716ddbee13b2a7a81f76cff12356d36da5ea8be2'
READBACK_RECEIPT_BYTES = 7358
PROFILE = dict(gpu=None,cpu=2,ram_mib=4096,server_s=2700,startup_s=120,deadline_s=2670,
               child_s=2520,cleanup_s=30,status_s=30,billing_s=20,max_gross_usd='1.50',
               compute_allowance_usd='0.25',storage_reserve_usd='1.25')


def verify_inputs():
    pins = read(ROOT/'pins.json')
    require(all((PROJECT/rel).is_file() and sha(PROJECT/rel)==h for rel,h in pins.items()),'PINNED_INPUT_CHANGED')
    result=read(PROJECT/S2/'result.json');resource=read(PROJECT/S2/'resource.json')
    require(result['execution']=='COMPLETED' and result['diagnostic']=='PASS' and result['cleanup']=='CONFIRMED','STAGE2_PASS_REQUIRED')
    require(resource['image_id']==prior.IMAGE and resource['observed']['lifecycle']['lifecycle']['app_state']=='APP_STATE_STOPPED' and
            resource['observed']['active_tasks'].get('tasks',[])==[] and
            resource['observed']['environment']==[dict(containers=0,gpus=0)],'STAGE2_TERMINATION_REQUIRED')
    require(bool(resource['observed']['terminal_tasks']),'STAGE2_TASK_RECORD_REQUIRED')
    for tid,task in resource['observed']['terminal_tasks'].items():
        require(task['app_id']==resource['app_id'] and task['info']['finished_at']>0 and task['info']['result']['status']=='GENERIC_STATUS_SUCCESS','STAGE2_TERMINAL_TASK_REQUIRED')
    from stage2.execution import validate_result
    validate_result(read(PROJECT/S2/'remote-result.json'),read(PROJECT/S2/'plan.json'),'61cdc7beaa773af9880b62c7cf9f4e0a9cdeb9439af00f0d10e3ec5b2eaad8f7')
    m=read(PROJECT/MANIFEST)
    require(len(m['files'])==40 and sum(f['bytes'] for f in m['files'])==63163395226 and len({f['sha256'] for f in m['files']})==40,'ORIGINAL_40_FILE_MANIFEST_REQUIRED')
    return pins,m


def billing_evidence():
    path=ROOT/'evidence/stage2-closed-hour-billing.json'
    if not path.exists():return dict(status='PENDING_AFTER_18_UTC',sha256=None)
    data=read(path)
    require(data.get('query_ok') is True and data.get('invoice_settlement')=='UNVERIFIED' and
            data['request']['start_timestamp']=='2026-12-15T17:00:00Z' and data['request']['end_timestamp']=='2026-12-15T18:00:00Z' and
            datetime.fromisoformat(data['observed_at_utc'])>=datetime(2026,12,15,18,tzinfo=timezone.utc),'CLOSED_STAGE2_BILLING_REQUIRED')
    require(data['attempt_rows'] and all(x['object_id']=='ap-R3f84gx8Yju5HS34539bhW' for x in data['attempt_rows']),'STAGE2_USAGE_ATTRIBUTION_REQUIRED')
    require(Decimal(data['provider_reported_attempt_gross_usd'])<=Decimal('.75'),'STAGE2_BUDGET_REVIEW_REQUIRED')
    return dict(status='PROVIDER_REPORTED_CLOSED_HOUR',sha256=sha(path))


def failed_attempt_billing_evidence():
    path=ROOT/'evidence/stage3-closed-hour-billing.json'
    if not path.exists():return dict(status='PENDING_AFTER_19_UTC',sha256=None)
    data=read(path)
    require(data.get('query_ok') is True and data.get('invoice_settlement')=='UNVERIFIED' and
            data.get('app_id')==FAILED_APP and
            data['request']['start_timestamp']=='2026-12-15T18:00:00Z' and
            data['request']['end_timestamp']=='2026-12-15T19:00:00Z' and
            datetime.fromisoformat(data['observed_at_utc'])>=datetime(2026,12,15,19,tzinfo=timezone.utc),
            'CLOSED_STAGE3_FAILED_ATTEMPT_BILLING_REQUIRED')
    require(data['attempt_rows'] and all(x['object_id']==FAILED_APP for x in data['attempt_rows']),
            'STAGE3_FAILED_ATTEMPT_USAGE_ATTRIBUTION_REQUIRED')
    cost=Decimal(data['provider_reported_attempt_gross_usd'])
    require(cost>=0 and cost<=Decimal(PROFILE['compute_allowance_usd']),
            'STAGE3_FAILED_ATTEMPT_BUDGET_REVIEW_REQUIRED')
    return dict(status='PROVIDER_REPORTED_CLOSED_HOUR',sha256=sha(path))


def corrected_attempt_billing_evidence():
    path=ROOT/'evidence/stage3-corrected-attempt-billing.json'
    if not path.exists():return dict(status='PENDING_AFTER_20_UTC',sha256=None)
    data=read(path)
    require(data.get('query_ok') is True and data.get('invoice_settlement')=='UNVERIFIED' and
            data.get('app_id')==CORRECTED_FAILED_APP and
            data['request']['start_timestamp']=='2026-12-15T19:00:00Z' and
            data['request']['end_timestamp']=='2026-12-15T20:00:00Z' and
            datetime.fromisoformat(data['observed_at_utc'])>=datetime(2026,12,15,20,tzinfo=timezone.utc),
            'CLOSED_STAGE3_CORRECTED_ATTEMPT_BILLING_REQUIRED')
    require(data['attempt_rows'] and all(x['object_id']==CORRECTED_FAILED_APP for x in data['attempt_rows']),
            'STAGE3_CORRECTED_ATTEMPT_USAGE_ATTRIBUTION_REQUIRED')
    cost=Decimal(data['provider_reported_attempt_gross_usd'])
    require(cost>=0 and cost<=Decimal(PROFILE['compute_allowance_usd']),
            'STAGE3_CORRECTED_ATTEMPT_BUDGET_REVIEW_REQUIRED')
    return dict(status='PROVIDER_REPORTED_CLOSED_HOUR',sha256=sha(path))


def mount_fix_attempt_billing_evidence():
    path=ROOT/'evidence/stage3-mount-fix-attempt-billing.json'
    if not path.exists():return dict(status='PENDING_AFTER_21_UTC',sha256=None)
    data=read(path)
    require(data.get('query_ok') is True and data.get('invoice_settlement')=='UNVERIFIED' and
            data.get('app_id')==MOUNT_FIX_FAILED_APP and
            data['request']['start_timestamp']=='2026-12-15T20:00:00Z' and
            data['request']['end_timestamp']=='2026-12-15T21:00:00Z' and
            datetime.fromisoformat(data['observed_at_utc'])>=datetime(2026,12,15,21,tzinfo=timezone.utc),
            'CLOSED_STAGE3_MOUNT_FIX_ATTEMPT_BILLING_REQUIRED')
    require(data['attempt_rows'] and all(x['object_id']==MOUNT_FIX_FAILED_APP for x in data['attempt_rows']),
            'STAGE3_MOUNT_FIX_ATTEMPT_USAGE_ATTRIBUTION_REQUIRED')
    cost=Decimal(data['provider_reported_attempt_gross_usd'])
    require(cost>=0 and cost<=Decimal(PROFILE['compute_allowance_usd']),
            'STAGE3_MOUNT_FIX_ATTEMPT_BUDGET_REVIEW_REQUIRED')
    return dict(status='PROVIDER_REPORTED_CLOSED_HOUR',sha256=sha(path))


def readback_attempt_billing_evidence():
    path=ROOT/'evidence/stage3-readback-attempt-billing.json'
    if not path.exists():return dict(status='PENDING_AFTER_22_UTC',sha256=None)
    data=read(path)
    require(data.get('query_ok') is True and data.get('invoice_settlement')=='UNVERIFIED' and
            data.get('app_id')==READBACK_FAILED_APP and
            data['request']['start_timestamp']=='2026-12-15T21:00:00Z' and
            data['request']['end_timestamp']=='2026-12-15T22:00:00Z' and
            datetime.fromisoformat(data['observed_at_utc'])>=datetime(2026,12,15,22,tzinfo=timezone.utc),
            'CLOSED_STAGE3_READBACK_ATTEMPT_BILLING_REQUIRED')
    require(data['attempt_rows'] and all(x['object_id']==READBACK_FAILED_APP for x in data['attempt_rows']),
            'STAGE3_READBACK_ATTEMPT_USAGE_ATTRIBUTION_REQUIRED')
    cost=Decimal(data['provider_reported_attempt_gross_usd'])
    require(cost>=0 and cost<=Decimal(PROFILE['compute_allowance_usd']),
            'STAGE3_READBACK_ATTEMPT_BUDGET_REVIEW_REQUIRED')
    return dict(status='PROVIDER_REPORTED_CLOSED_HOUR',sha256=sha(path))


def bundle():
    return fp([[p.relative_to(ROOT).as_posix(),sha(p)] for p in sorted((ROOT/'stage3').glob('*.py'))])


def make_plan():
    pins,m=verify_inputs();billing=billing_evidence();failed_billing=failed_attempt_billing_evidence()
    corrected_billing=corrected_attempt_billing_evidence();mount_fix_billing=mount_fix_attempt_billing_evidence()
    readback_billing=readback_attempt_billing_evidence()
    rates=read(PROJECT/'migration/longcat_stage2_diagnostic/evidence/loopfix-account-pricing-verification-20261215T1730Z/pricing-evidence.json')['provider_rates_response']['rates']
    pricing={k:rates[k] for k in ['cpu_hour_cost','mem_gib_hour_cost','volume_storage_gib_month_cost','egress_gib_cost']}
    recovery=dict(schema='longcat.stage3.verification-recovery.v1',
        source_claim_key=READBACK_CLAIM_KEY,source_plan_fingerprint=READBACK_PLAN_FINGERPRINT,
        source_app_id=READBACK_FAILED_APP,
        receipt_path='receipts/'+READBACK_CLAIM_KEY+'/verification.json',
        receipt_sha256=READBACK_RECEIPT_SHA256,receipt_bytes=READBACK_RECEIPT_BYTES,
        manifest_fingerprint=fp(m))
    return sealed(dict(schema='longcat.stage3.cpu-models.v1',phase='models',image_id=prior.IMAGE,
        workspace='nitish-70583',environment='main',sdk='1.7.0',runtime_fingerprint=prior.RUNTIME,
        baseline=read(PROJECT/S2/'plan.json')['baseline'],profile=PROFILE,
        files=40,bytes=63163395226,manifest_sha256=sha(PROJECT/MANIFEST),
        input_fingerprint=fp(pins),adapter_fingerprint=bundle(),stage2_billing=billing,
        stage3_failed_billing=failed_billing,
        stage3_corrected_failed_billing=corrected_billing,
        stage3_mount_fix_failed_billing=mount_fix_billing,
        stage3_readback_failed_billing=readback_billing,
        verification_recovery=recovery,
        mounts={name:sha(ROOT/'stage3'/name) for name in ['__init__.py','remote.py','worker.py','streaming.py','verifier.py','process.py']},
        storage=dict(volume=VOLUME,volume_id=VOLUME_ID,version=2,reuse_existing=True,create_if_missing=False,
                     delete_allowed=False,layout='models/<original destination>',
                     one_binary_per_manifest_entry=True,retention_review_hours=72,automatic_deletion=False,
                     possible_deleted_retention_days_scenario=4,free_disk_margin_bytes=5*1024**3,
                     volume_statfs_placeholder=True,volume_free_space_check=False,
                     free_space_policy='PROVIDER_CAPACITY_AND_ENOSPC_ON_VOLUME'),
        pricing=pricing,pricing_basis='CAPTURED_PROVIDER_RATES_20261215T173234Z_RECONFIRM_BEFORE_EXECUTION',
        scope=dict(cpu_download=True,gpu=False,rebuild=False,model_loading=False,generation=False,promotion=False),
        replay_dict='longcat-stage1-cpu-replay-v1',create_replay_dict=False))


def template(plan):
    return dict(schema='longcat.stage3.authorization.v1',approved=False,authorization_id='UNRESOLVED',attempts=1,
        fingerprint=plan['fingerprint'],max_gross_usd='1.50',operator_evidence=None,expires_at_utc=None,
        workspace='nitish-70583',environment='main',storage_review_due_at_utc=None,
        confirmed_available_credits_usd=None,confirmed_paid_spend_limit_usd=None,account_evidence=None,
        confirmed_pricing=None,pricing_evidence=None,acknowledge_existing_volume_reuse=False,
        acknowledge_storage_until_deleted=False,acknowledge_no_automatic_deletion=False,
        acknowledge_nonabsolute_budget=False,acknowledge_provider_usage_not_invoice=False)


def validate(plan,auth=None,now=None):
    require(plan==make_plan(),'PLAN_OR_LOCKED_INPUT_CHANGED')
    if auth is None:return
    require(plan['stage2_billing']['status']=='PROVIDER_REPORTED_CLOSED_HOUR','STAGE2_BILLING_PENDING')
    require(plan['stage3_failed_billing']['status']=='PROVIDER_REPORTED_CLOSED_HOUR','STAGE3_FAILED_BILLING_PENDING')
    require(plan['stage3_corrected_failed_billing']['status']=='PROVIDER_REPORTED_CLOSED_HOUR','STAGE3_CORRECTED_FAILED_BILLING_PENDING')
    require(plan['stage3_mount_fix_failed_billing']['status']=='PROVIDER_REPORTED_CLOSED_HOUR','STAGE3_MOUNT_FIX_FAILED_BILLING_PENDING')
    require(plan['stage3_readback_failed_billing']['status']=='PROVIDER_REPORTED_CLOSED_HOUR','STAGE3_READBACK_FAILED_BILLING_PENDING')
    require(auth.get('schema')=='longcat.stage3.authorization.v1' and auth.get('approved') is True and
            type(auth.get('attempts')) is int and auth['attempts']==1,'FRESH_STAGE3_APPROVAL_REQUIRED')
    require(auth.get('fingerprint')==plan['fingerprint'] and auth.get('max_gross_usd')=='1.50','EXACT_PLAN_BUDGET_REQUIRED')
    identity=auth.get('authorization_id','');prefix='longcat-stage3-'
    try:u=uuid.UUID(identity.removeprefix(prefix))
    except (ValueError,AttributeError):raise Blocked('NEW_STAGE3_UUID_REQUIRED') from None
    require(u.version==4 and identity==prefix+str(u),'NEW_STAGE3_UUID_REQUIRED')
    require(auth.get('workspace')=='nitish-70583' and auth.get('environment')=='main','WORKSPACE_CONFIRMATION_REQUIRED')
    require(isinstance(auth.get('operator_evidence'),str) and auth['operator_evidence'].strip(),'OPERATOR_EVIDENCE_REQUIRED')
    for k in ['acknowledge_existing_volume_reuse','acknowledge_storage_until_deleted','acknowledge_no_automatic_deletion','acknowledge_nonabsolute_budget','acknowledge_provider_usage_not_invoice']:
        require(auth.get(k) is True,'EXPLICIT_RISK_ACKNOWLEDGEMENTS_REQUIRED')
    try:
        credit=Decimal(auth['confirmed_available_credits_usd'])
        expiry=datetime.fromisoformat(auth['expires_at_utc'].replace('Z','+00:00'))
        review=datetime.fromisoformat(auth['storage_review_due_at_utc'].replace('Z','+00:00'))
    except (KeyError,ValueError,TypeError,ArithmeticError,AttributeError):raise Blocked('ACCOUNT_EXPIRY_STORAGE_REVIEW_REQUIRED') from None
    now=now or datetime.now(timezone.utc)
    require(credit.is_finite() and credit>=Decimal('1.50') and auth.get('confirmed_paid_spend_limit_usd')=='0.00' and auth.get('account_evidence'),'ACCOUNT_CONFIRMATION_REQUIRED')
    require(auth.get('confirmed_pricing')==plan['pricing'] and auth.get('pricing_evidence'),'PRICING_CONFIRMATION_REQUIRED')
    require(expiry.tzinfo is not None and now+timedelta(seconds=2670)<expiry<=now+timedelta(hours=24) and
            review.tzinfo is not None and expiry<review<=now+timedelta(hours=72),'APPROVAL_OR_STORAGE_REVIEW_WINDOW_INVALID')


def owned(path):
    path=Path(path).absolute()
    require(not any(p.is_symlink() for p in [path,*path.parents]),'SYMLINK_STATE_REJECTED')
    p=path.resolve();require(any(p==ROOT/x or ROOT/x in p.parents for x in ['state','outputs']),'OWNED_STATE_REQUIRED')
    return p


def claim(plan,auth):
    validate(plan,auth);key=hashlib.sha256(auth['authorization_id'].encode()).hexdigest()
    require(not any(PROJECT.rglob(key+'.claimed')),'AUTHORIZATION_ALREADY_CONSUMED')
    path=owned(ROOT/'state'/(key+'.claimed'));path.parent.mkdir(parents=True,exist_ok=True)
    try:
        with path.open('x') as f:f.write(plan['fingerprint']);f.flush();os.fsync(f.fileno())
    except FileExistsError:raise Blocked('AUTHORIZATION_ALREADY_CONSUMED') from None
    return key,datetime.fromisoformat(auth['expires_at_utc'].replace('Z','+00:00')).timestamp()
