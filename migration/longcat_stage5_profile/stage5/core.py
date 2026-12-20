"""Build and seal the first video plan locally."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
from pathlib import Path
import sys
import uuid

from .media import ASSETS, DELIVERY, OUTPUT_LIMIT, RUNNER_SHA, decode_reference, sha_file
from .profile_runner import PIPELINE_SHA, TIMING_SCHEMA

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[1]
STAGE4 = ROOT.parent/'longcat_stage4_load'
STAGE1 = ROOT.parent/'longcat_stage1_revision'
ORIGINAL = ROOT.parent/'longcat_stage5_first'
ORIGINAL_CLAIM = '34ffce75fb4cc0fbd832ed8f5d1f840bd2416324c21236f55ce22002556426f5'
ORIGINAL_PLAN = '25d648bdbd8d0eb5e7a9315ed54c0db1e75b96d3ab78e850643eea451e19e80c'
sys.path.insert(0,str(STAGE4))
sys.path.insert(0,str(STAGE1))
from stage4 import core as previous
from stage4.core import atomic, fp, read, require, sealed, sha, Blocked
from stage4.execution import validate_result
from preflight.step3c4.media import check_image, check_speech

NAME = 'longcat.stage5.first.v1'
AUTH = 'longcat.stage5.profile.authorization.v1'
AUTH_PREFIX = 'longcat-stage5-profile-'
CAP = '6.00'
PROFILE = dict(gpu='H200', gpu_count=1, cpu=4, ram_mib=262144, startup_s=120, server_s=2700,
               deadline_s=2670, child_s=2520, cleanup_s=30, status_s=30, billing_s=20)
SCOPE = dict(generate=True, rebuild=False, download=False, volume_write=False, volume_commit=False,
             one_attempt=True, automatic_retries=0, production_approval=False)
ACK = ('read_only_volume', 'ongoing_storage', 'nonabsolute_budget', 'provider_usage_not_invoice',
       'unsigned_wheel', 'input_upload_and_output_transfer', 'first_inference_unverified')
FFMPEG_RECEIPT = Path('preflight/longcat_cost/outputs/dc0fba0933455c45c9303b2286f3d44f2f01a4147c905e78b915d3d3856b2a8b/remote-result.json')


def predecessor():
    assessment = STAGE4/'evidence/attempt2-final-assessment.json'
    final = read(assessment)
    require(final['decision']=='PASS_MODEL_LOAD_ONLY' and final['termination']=='CONFIRMED_POST_RUN'
            and final['quality_settings_preserved'] is True and final['retries']==0 and final['stage5']=='NOT_STARTED',
            'STAGE4_PASS_REQUIRED')
    evidence_files = [assessment]
    for rel, digest in final['sha256'].items():
        p = STAGE4/rel
        require(sha(p)==digest,'STAGE4_EVIDENCE_CHANGED')
        evidence_files.append(p)
    load = read(STAGE4/'evidence/attempt2-load-and-termination.json')
    for rel, digest in load['sha256'].items():
        p = STAGE4/rel
        require(sha(p)==digest,'STAGE4_EVIDENCE_CHANGED')
        evidence_files.append(p)
    out = STAGE4/'outputs'/load['claim_key']
    plan = read(out/'plan.json')
    previous.validate(plan)
    result = read(out/'remote-result.json')
    validate_result(result, plan, load['claim_key'])
    require(plan['fingerprint']==load['plan_fingerprint']==final['plan_fingerprint']
            and final['task_id']==result['task_id'] and final['provider_reported_gross_usd']=='0.32212983',
            'STAGE4_RESULT_BINDING_FAILED')
    return plan, final, evidence_files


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
    for name in ('__init__.py','media.py','remote.py','worker.py','profile_runner.py'):
        mounts['stage5/'+name]=ROOT/'stage5'/name
    for name in ('__init__.py','remote.py','process.py','verifier.py'):
        mounts['stage4/'+name]=STAGE4/'stage4'/name
    return mounts


def make_plan(submission=None):
    old, final, evidence = predecessor()
    original_out = ORIGINAL/'outputs'/ORIGINAL_CLAIM
    original = read(original_out/'plan.json')
    require(sealed({k:v for k,v in original.items() if k!='fingerprint'})==original
            and original['fingerprint']==ORIGINAL_PLAN,'ORIGINAL_STAGE5_PLAN_CHANGED')
    original_receipt = read(original_out/'video/receipt.json')
    require(original_receipt['plan_fingerprint']==ORIGINAL_PLAN
            and original_receipt['metrics']['technical']=='PASS','ORIGINAL_STAGE5_SUCCESS_REQUIRED')
    evidence += [original_out/'plan.json',original_out/'video/receipt.json']
    files = source_mounts()
    ff = STAGE1/FFMPEG_RECEIPT
    receipt = read(ff)
    ffmpeg_sha = receipt['ffmpeg_sha256']
    require(receipt['runtime_fingerprint']==old['runtime_fingerprint'],'RUNTIME_RECEIPT_MISMATCH')
    rates = old['pricing']
    hourly = Decimal(rates['gpu_hour_cost_h200'])+4*Decimal(rates['cpu_hour_cost'])+256*Decimal(rates['mem_gib_hour_cost'])
    cost = hourly*Decimal(2850)/3600
    storage = Decimal(old['bytes'])/1024**3*Decimal(rates['volume_storage_gib_month_cost'])*2850/(30*86400)
    max_egress = Decimal(OUTPUT_LIMIT)/1024**3*Decimal(rates['egress_gib_cost'])
    require(cost+storage+max_egress<Decimal(CAP),'BUDGET_SCENARIO_INSUFFICIENT')
    bound, paths = local_inputs(submission) if submission else (None,{})
    plan = sealed(dict(schema=NAME, image_id=old['image_id'],runtime_fingerprint=old['runtime_fingerprint'],
        workspace=old['workspace'],environment=old['environment'],sdk=old['sdk'], baseline=old['baseline'],
        storage=old['storage'],replay_dict=old['replay_dict'],scope=SCOPE,delivery=DELIVERY,profile=PROFILE,
        manifest_sha256=old['manifest_sha256'],manifest_fingerprint=old['manifest_fingerprint'],
        files=old['files'],bytes=old['bytes'],ffmpeg_sha256=ffmpeg_sha,pricing=rates,max_gross_usd=CAP,
        predecessor_fingerprint=old['fingerprint'],evidence={p.relative_to(PROJECT).as_posix():sha(p) for p in [*evidence,ff]},
        profiling=dict(schema=TIMING_SCHEMA, original_plan_fingerprint=ORIGINAL_PLAN,
                       runner_sha256=RUNNER_SHA,pipeline_sha256=PIPELINE_SHA),
        mounts={name:sha(p) for name,p in files.items()},operator_inputs=bound,
        controller_sha256=fp({p.name:sha(p) for p in sorted((ROOT/'stage5').glob('*.py'))}),
        budget=dict(upper_scenario_seconds=2850,compute_usd=str(cost),existing_storage_usd=str(storage),
                    egress_usd=str(max_egress),total_usd=str(cost+storage+max_egress),hourly_usd=str(hourly),
                    stage4_actual_gross_usd=final['provider_reported_gross_usd'],
                    stage4_gpu_seconds=final['gpu_task_seconds'],
                    inference_runtime='UNMEASURED')))
    allowed = {'fingerprint','controller_sha256','mounts','evidence','profiling','operator_inputs'}
    require({k:v for k,v in plan.items() if k not in allowed}=={k:v for k,v in original.items() if k not in allowed},
            'PROFILE_STAGE5_CONFIGURATION_CHANGED')
    require(bound is None or bound==original['operator_inputs'],'PROFILE_REQUIRES_EXACT_STAGE5_INPUTS')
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
