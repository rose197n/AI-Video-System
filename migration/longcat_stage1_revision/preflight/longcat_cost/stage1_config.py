"""Stage 1 only. Fresh explicit approval; no GPU/model/generation scope."""
from copy import deepcopy
from datetime import datetime,timezone,timedelta
from decimal import Decimal
import hashlib
from pathlib import Path
import re
import uuid

from preflight.step3c4 import core
from preflight.step3c4.runtime.prepare_runtime import runtime_fingerprint

ROOT=Path(__file__).parent
REVISION=ROOT.parents[1]
PROJECT=REVISION.parents[1]
Blocked=core.Blocked
PROFILE=dict(budget='1.00',timeout=1800,deadline=1770,command=1650,gpu=None,cpu=2,ram=8)
CONTROL=dict(replay_dict='longcat-stage1-cpu-replay-v1',create_replay_dict=True,
             environment='main',image_builder='2026.10',sdk='1.7.0',remote_claim_before_install=True,
             local_claim_before_cloud=True,application_retries=0,installer_timeout_s=1650,
             nested_prepare_max_s=1600,probe_timeout_s=60,probe_startup_s=60,
             cleanup_timeout_s=30,status_timeout_s=20,billing_timeout_s=20,
             app_wide_server_timeout_available=False,profile_timeout_is_planning_envelope=True,
             image_builder_retry_parameter_available=False,provider_reallocation_not_excluded=True)

def digest():
    rows=[[p.relative_to(ROOT).as_posix(),core.sha_file(p)] for p in sorted(ROOT.rglob('*'),key=lambda p:p.relative_to(ROOT).as_posix())
        if p.is_file() and not set(p.relative_to(ROOT).parts)&{'state','outputs','__pycache__'} and p.suffix!='.pyc']
    return core.fingerprint(rows)

def fingerprint(plan):
    data=deepcopy(plan);data.pop('fingerprint',None)
    return core.fingerprint(data)

def make_plan():
    p=dict(schema='longcat.stage1.cpu-image.v1',revision='longcat-stage1-revision-v1',phase='image',
        profile=deepcopy(PROFILE),controls=deepcopy(CONTROL),baseline=deepcopy(core.BASELINE),
        runtime_fingerprint=runtime_fingerprint(),locked_bundle=core.package_digest(),cost_bundle=digest(),
        manifest_sha256=core.sha_file(core.ROOT/'models.json'),
        scope=dict(cpu_image_preparation=True,gpu=False,models=False,generation=False,promotion=False),
        artifact_policy=dict(flash_wheel_sha256='58853b28a5a926cae14402bfd8d4d93a45ebf8f9e79533f37ab09d0d77a99c05',
            publisher_signed_digest_available=False,public_attestation_available=False,no_substitutions=True),
        image_receipt=None,models_receipt=None,assets=[],storage=dict(create=False))
    p['fingerprint']=fingerprint(p);return p

def auth_template(plan):
    return dict(schema='longcat.stage1.authorization.v1',approved=False,authorization_id='UNRESOLVED',
        revision=plan['revision'],phase='image',fingerprint=fingerprint(plan),attempts=1,max_gross_usd='1.00',
        operator_evidence=None,expires_at_utc=None,workspace=None,environment='main',confirmed_image_builder=None,
        acknowledge_unsigned_wheel=False,acknowledge_nonabsolute_budget=False,acknowledge_replay_dict_creation=False)

def validate(plan,auth=None,now=None):
    expected=make_plan()
    if plan.get('phase')!='image':raise Blocked('STAGE1_CPU_IMAGE_ONLY')
    if plan.get('schema')!=expected['schema'] or plan.get('revision')!=expected['revision']:raise Blocked('STAGE1_SCHEMA_REQUIRED')
    if plan.get('fingerprint')!=fingerprint(plan):raise Blocked('PLAN_CHANGED')
    if plan!=expected:raise Blocked('STAGE1_CONFIG_OR_BUNDLE_CHANGED')
    estimate=(Decimal('.0000131')*2+Decimal('.00000222')*8)*1830+Decimal('.10')
    if estimate>Decimal('1.00'):raise Blocked('BUDGET_INFEASIBLE')
    if auth is None:return
    if auth.get('schema')!='longcat.stage1.authorization.v1' or auth.get('approved') is not True:raise Blocked('FRESH_STAGE1_APPROVAL_REQUIRED')
    if type(auth.get('attempts')) is not int or auth['attempts']!=1:raise Blocked('ONE_ATTEMPT_REQUIRED')
    if any(auth.get(k)!=plan[k] for k in ['revision','phase','fingerprint']):raise Blocked('AUTHORIZATION_MISMATCH')
    if auth.get('max_gross_usd')!='1.00':raise Blocked('EXACT_ONE_DOLLAR_APPROVAL_REQUIRED')
    identity=auth.get('authorization_id','')
    if not re.fullmatch(r'stage1-cpu-[0-9a-f-]{36}',identity):raise Blocked('NEW_STAGE1_UUID_REQUIRED')
    try:value=uuid.UUID(identity[len('stage1-cpu-'):])
    except (ValueError,AttributeError):raise Blocked('NEW_STAGE1_UUID_REQUIRED') from None
    if value.version!=4 or str(value)!=identity[len('stage1-cpu-'):]:raise Blocked('NEW_STAGE1_UUID_REQUIRED')
    key=hashlib.sha256(identity.encode()).hexdigest()
    # Read filenames only; never copy old approvals or credentials.
    for area in [PROJECT/'preflight',PROJECT/'migration']:
        if area.exists() and any(area.rglob(key+'.claimed')):raise Blocked('AUTHORIZATION_ALREADY_CONSUMED')
    if not isinstance(auth.get('operator_evidence'),str) or not auth['operator_evidence'].strip():raise Blocked('OPERATOR_EVIDENCE_REQUIRED')
    if not isinstance(auth.get('workspace'),str) or not auth['workspace'].strip():raise Blocked('WORKSPACE_CONFIRMATION_REQUIRED')
    if auth.get('environment')!='main' or auth.get('confirmed_image_builder')!='2026.10':raise Blocked('ENVIRONMENT_BUILDER_CONFIRMATION_REQUIRED')
    for k in ['acknowledge_unsigned_wheel','acknowledge_nonabsolute_budget','acknowledge_replay_dict_creation']:
        if auth.get(k) is not True:raise Blocked('EXPLICIT_SCOPE_ACKNOWLEDGEMENTS_REQUIRED')
    now=now or datetime.now(timezone.utc)
    try:expiry=datetime.fromisoformat(auth['expires_at_utc'].replace('Z','+00:00'))
    except (TypeError,ValueError,KeyError,AttributeError):raise Blocked('APPROVAL_EXPIRY_REQUIRED') from None
    if expiry.tzinfo is None or not now+timedelta(seconds=1770)<expiry<=now+timedelta(hours=24):raise Blocked('APPROVAL_EXPIRY_INVALID')
