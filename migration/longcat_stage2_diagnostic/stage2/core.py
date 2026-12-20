"""Local contracts, evidence validation, fingerprints and durable authorization claims."""
from datetime import datetime, timezone, timedelta
from decimal import Decimal
import hashlib
import json
import os
import re
from pathlib import Path
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[1]
S1 = 'migration/longcat_stage1_revision'
EV = S1 + '/evidence/stage1-readonly-verification-20261215T1500Z'
ATTEMPT = S1 + '/preflight/longcat_cost/outputs/dc0fba0933455c45c9303b2286f3d44f2f01a4147c905e78b915d3d3856b2a8b'
IMAGE = 'im-w3a4hmYSGme9PCBYHDgFzK'
APP = 'ap-ye2NfMtt2pDNhzmBBNPh4B'
RUNTIME = 'acdd3d562bdec267a2041774b5ea5dc414607539b5689651341d29843ddef6bf'
WHEEL = '58853b28a5a926cae14402bfd8d4d93a45ebf8f9e79533f37ab09d0d77a99c05'
PROFILE = dict(gpu='H200', gpu_count=1, cpu=2, ram_mib=8192, server_s=180,
               startup_s=120, child_s=150, deadline_s=330, cleanup_s=30,
               status_s=20, billing_s=20, max_gross_usd='0.75')


class Blocked(Exception):
    """Fixed nonsensitive codes only; raw exceptions do not cross the CLI boundary."""


def require(ok, code):
    if not ok:
        raise Blocked(code)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fp(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode()).hexdigest()


def sealed(value):
    return {**value, 'fingerprint': fp(value)}


def check_seal(value):
    body = {k: v for k, v in value.items() if k != 'fingerprint'}
    require(value.get('fingerprint') == fp(body), 'FINGERPRINT_MISMATCH')


def atomic(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.record-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
            f.write('\n'); f.flush(); os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name): os.unlink(name)


def owned(path):
    path = Path(path).absolute()
    require(not any(p.is_symlink() for p in [path, *path.parents]), 'SYMLINK_STATE_REJECTED')
    resolved = path.resolve()
    require(any(resolved == (ROOT / x).resolve() or (ROOT / x).resolve() in resolved.parents
                for x in ['state', 'outputs']), 'OWNED_STATE_REQUIRED')
    return resolved


def verify_pins():
    pins = read(ROOT / 'pins.json')
    for rel, digest in pins.items():
        p = PROJECT / rel
        require(not Path(rel).is_absolute() and '..' not in Path(rel).parts and
                not p.is_symlink() and p.is_file() and sha(p) == digest, 'HISTORICAL_OR_RUNTIME_INPUT_CHANGED')
    return pins


def review():
    """Recheck captured facts locally; never run the historical evaluator or any RPC."""
    pins = verify_pins()
    e, a = read(PROJECT / EV / 'provider-evidence.json'), read(PROJECT / EV / 'assessment.json')
    result, probe = read(PROJECT / ATTEMPT / 'result.json'), read(PROJECT / ATTEMPT / 'remote-result.json')
    require(result['cleanup'] == 'UNCONFIRMED' and result['execution'] == 'COMPLETED' and
            not (PROJECT / ATTEMPT / 'image-ready.json').exists(), 'HISTORICAL_FAIL_MUST_REMAIN')
    require(a['original_controller_result'] == dict(preserved_unchanged='FAIL', ready_receipt_published=False,
                                                   authorization_consumed=True), 'HISTORICAL_FAIL_MUST_REMAIN')
    require(e['sdk'] == '1.7.0' and e['read_only'] is True and e['automatic_retries'] == 0 and
            e['call_count'] == len(e['calls']) == 22 and all(c['ok'] is True for c in e['calls']), 'RECOVERY_CAPTURE_INVALID')
    require(e['image_id'] == IMAGE and e['main_app_id'] == APP and e['image']['image_id'] == IMAGE, 'IMAGE_BINDING_FAILED')
    metadata = e['image']['metadata']
    require(metadata['image_builder_version'] == '2026.10' and
            metadata['python_version_info'].startswith('Python 3.11.18 ') and
            metadata['libc_version_info'] == 'glibc 2.35', 'IMAGE_RUNTIME_MISMATCH')
    normalize = lambda s: re.sub(r'[-_.]+', '-', s).lower()
    packages = {normalize(k): v for k, v in metadata['python_packages'].items()}
    versions = dict(re.findall(r'^([\w.-]+)==([^\s\\]+)', (PROJECT/S1/'preflight/step3c4/runtime/runtime-requirements.lock').read_text(), re.M))
    unreported = sorted(k for k in versions if normalize(k) not in packages)
    # Image metadata omits packages supplied through /__modal/deps. Do not claim
    # metadata verifies them: the unchanged installer checked the effective 116.
    expected_unreported = {'aiohappyeyeballs','aiohttp','aiosignal','attrs','frozenlist','grpclib',
                           'h2','hpack','hyperframe','propcache','typing-extensions','yarl'}
    require(len(versions) == 116 and set(unreported) == expected_unreported and
            all(packages[normalize(k)] == v for k, v in versions.items() if k not in unreported) and
            packages.get('flash-attn') == '2.7.4.post1', 'CAPTURED_PACKAGE_VERSIONS_CHANGED')
    require(probe['runtime_fingerprint'] == RUNTIME and probe['python'] == '3.11.18' and
            probe['modal_sdk'] == '1.7.0' and probe['flash_wheel_sha256'] == WHEEL and
            all(probe[x] is True for x in ['imports_passed', 'no_gpu_build', 'commercial_mdx_only']), 'CPU_RECEIPT_MISMATCH')
    steps = e['build_chains'][IMAGE]['build_steps']
    require(len(steps) == 7 and len({s['image_id'] for s in steps}) == 7 and steps[-1]['image_id'] == IMAGE,
            'INCOMPLETE_BUILD_CHAIN')
    attempt_steps = [s for s in steps if s['builder_app_id'] == APP]
    require(len(attempt_steps) == 6, 'INCOMPLETE_ATTEMPT_TASK_SET')
    task_ids = {s['builder_task_id'] for s in steps} | {'ta-01M9X0H3GWG3C3XY80YQWMZP2R'}
    require(task_ids == set(e['task_info']), 'INCOMPLETE_TASK_PROOF')
    for tid in task_ids:
        task = e['task_info'][tid]; info = task['info']
        expected_app = next((s['builder_app_id'] for s in steps if s['builder_task_id'] == tid), APP)
        require(task['app_id'] == expected_app and info['id'] == tid and
                0 < info['started_at'] <= info['finished_at'] and
                info['result']['status'] == 'GENERIC_STATUS_SUCCESS', 'TASK_NOT_TERMINAL_SUCCESS')
    apps = {s['builder_app_id'] for s in steps}
    for app in apps:
        require(e['app_lifecycle'][app]['lifecycle']['app_state'] == 'APP_STATE_STOPPED' and
                e['app_lifecycle'][app]['lifecycle']['stopped_at'] > 0 and
                e['app_tasks'][app].get('tasks', []) == [], 'APP_NOT_PROVEN_STOPPED')
    env = e['environment_main']
    require(len(env) == 1 and env[0]['name'] == 'main' and
            env[0].get('current_concurrent_tasks', 0) == env[0].get('current_concurrent_gpus', 0) == 0,
            'ACTIVE_OR_UNKNOWN_ENVIRONMENT')
    interval = e['billing_interval']
    require(interval == dict(start='2026-12-15T14:00:00Z', end='2026-12-15T15:00:00Z', resolution='h') and
            datetime.fromisoformat(e['observed_at_utc']) >= datetime(2026, 12, 15, 15, tzinfo=timezone.utc), 'BILLING_INTERVAL_NOT_CLOSED')
    rows = e['billing_app_rows']
    require(rows == e['billing_workspace_rows'] and len(rows) == 1 and rows[0]['object_id'] == APP and
            rows[0]['interval'] == interval['start'], 'USAGE_NOT_ATTRIBUTED')
    cost = Decimal(rows[0]['cost'])
    require(cost.is_finite() and Decimal(0) <= cost <= Decimal('1.00'), 'RECOVERED_COST_OVER_CEILING')
    resources = [Decimal(x) for x in rows[0]['cost_by_resource'].values()]
    require(all(x.is_finite() and x >= 0 for x in resources) and abs(sum(resources)-cost) <= Decimal('.00000001'), 'COST_BREAKDOWN_MISMATCH')
    require(a['invoice_settlement'] == dict(established=False, status='UNVERIFIED'), 'INVOICE_CLAIM_FORBIDDEN')
    preservation = read(PROJECT / EV / 'preservation-verification.json')
    require(preservation['no_workspace_changes_during_verification'] is True and preservation['original_baseline_explained'] is True,
            'PRESERVATION_EVIDENCE_REQUIRED')
    return dict(status='SUPPORTS_SEPARATE_RECOVERY_APPROVAL', image_id=IMAGE,
                historical_result='FAIL', termination='ESTABLISHED_BY_CAPTURED_TASK_AND_APP_RECORDS',
                provider_reported_gross_usd=str(cost), invoice_settlement='UNVERIFIED',
                evidence_fingerprint=fp(pins), runtime_fingerprint=RUNTIME, cloud_calls=0,
                locked_versions_reported_in_image_metadata=116-len(unreported),
                packages_not_listed_in_image_metadata=unreported)


def recovery_contract():
    r = review()
    return sealed(dict(schema='longcat.stage1.recovery-contract.v1', image_id=IMAGE, original_app_id=APP,
        evidence_fingerprint=r['evidence_fingerprint'], historical_result='FAIL', old_authorization='CONSUMED',
        runtime_fingerprint=RUNTIME, provider_reported_gross_usd=r['provider_reported_gross_usd'],
        usage_basis='CLOSED_HOUR_PROVIDER_ATTRIBUTED_NOT_FINAL_INVOICE', invoice_settlement='UNVERIFIED',
        permitted_use='STAGE2_MODEL_FREE_H200_DIAGNOSTIC_ONLY', rebuild=False, production_approval=False))


def bundle():
    return fp([[p.relative_to(ROOT).as_posix(), sha(p)] for p in sorted((ROOT/'stage2').glob('*.py'))])


def make_plan():
    contract = recovery_contract(); old = read(PROJECT / S1 / 'plans/image.json')
    diagnostic = PROJECT / S1 / 'preflight/step3c4/runtime/gpu_numerics.py'
    rates = read(PROJECT / 'migration/longcat_py311_candidate/validation-stages.json')['rates']
    per_s = Decimal(rates['gpu_h200_per_s']) + 2*Decimal(rates['cpu_per_core_s']) + 8*Decimal(rates['ram_per_gib_s'])
    return sealed(dict(schema='longcat.stage2.h200-diagnostic.v1', phase='kernel_bf16', image_id=IMAGE,
        workspace='nitish-70583', environment='main', builder='2026.10', sdk='1.7.0',
        recovery_contract=contract['fingerprint'], inputs_sha256=sha(ROOT/'pins.json'),
        adapter_fingerprint=bundle(), runtime_fingerprint=RUNTIME, baseline=old['baseline'],
        source_mounts={n: sha(ROOT/'stage2'/n) for n in ['__init__.py','remote.py']},
        diagnostic_sha256=sha(diagnostic), profile=PROFILE,
        tolerance=dict(atol=.02, rtol=.02, relative_rms_max=.01),
        scope=dict(kernel_bf16=True, rebuild=False, models=False, generation=False, promotion=False),
        replay_dict='longcat-stage1-cpu-replay-v1', create_dict=False,
        rates_basis='RETAINED_PROPOSAL_NOT_REQUERIED_OR_CURRENTLY_VERIFIED', rates= rates,
        conservative_resource_scenario_usd=str(per_s*390), invoice_guarantee=False))


ACKS = ['preserve_historical_fail', 'accept_provider_usage_not_invoice', 'acknowledge_unsigned_wheel']


def template(kind, target):
    return dict(schema='longcat.'+kind+'.authorization.v1', approved=False, kind=kind,
                authorization_id='UNRESOLVED', fingerprint=target['fingerprint'], attempts=1,
                operator_evidence=None, expires_at_utc=None, workspace='nitish-70583', environment='main',
                max_gross_usd='0.00' if kind == 'recovery' else '0.75',
                recovery_receipt_fingerprint=None,
                confirmed_available_credits_usd=None, confirmed_paid_spend_limit_usd=None,
                account_confirmation_evidence=None,
                confirmed_compute_rates=None, pricing_confirmation_evidence=None,
                **{k: False for k in ACKS + ([] if kind == 'recovery' else ['acknowledge_nonabsolute_budget', 'acknowledge_existing_dict_use', 'acknowledge_uncalibrated_tolerances'])})


def validate_auth(auth, kind, target, now=None):
    now = now or datetime.now(timezone.utc)
    require(auth.get('schema') == 'longcat.'+kind+'.authorization.v1' and auth.get('kind') == kind and
            auth.get('approved') is True and type(auth.get('attempts')) is int and auth['attempts'] == 1,
            'FRESH_EXPLICIT_APPROVAL_REQUIRED')
    require(auth.get('fingerprint') == target['fingerprint'], 'AUTHORIZATION_FINGERPRINT_MISMATCH')
    prefix = 'longcat-'+kind+'-'
    identity = auth.get('authorization_id', '')
    try:
        u = uuid.UUID(identity.removeprefix(prefix))
        require(identity == prefix+str(u) and u.version == 4, 'NEW_SCOPE_UUID_REQUIRED')
    except (ValueError, AttributeError): raise Blocked('NEW_SCOPE_UUID_REQUIRED') from None
    require(auth.get('max_gross_usd') == ('0.00' if kind == 'recovery' else '0.75'), 'EXACT_BUDGET_REQUIRED')
    require(auth.get('workspace') == 'nitish-70583' and auth.get('environment') == 'main', 'WORKSPACE_CONFIRMATION_REQUIRED')
    if kind == 'stage2':
        try: credits = Decimal(auth.get('confirmed_available_credits_usd'))
        except (TypeError, ValueError, ArithmeticError): raise Blocked('FRESH_ACCOUNT_CONFIRMATION_REQUIRED') from None
        require(credits.is_finite() and credits >= Decimal('.75') and auth.get('confirmed_paid_spend_limit_usd') == '0.00' and
                isinstance(auth.get('account_confirmation_evidence'), str) and bool(auth['account_confirmation_evidence'].strip()),
                'FRESH_ACCOUNT_CONFIRMATION_REQUIRED')
        expected_rates = {k: target['rates'][k] for k in ['gpu_h200_per_s', 'cpu_per_core_s', 'ram_per_gib_s']}
        require(auth.get('confirmed_compute_rates') == expected_rates and
                isinstance(auth.get('pricing_confirmation_evidence'), str) and bool(auth['pricing_confirmation_evidence'].strip()),
                'CURRENT_PRICING_CONFIRMATION_REQUIRED')
    require(isinstance(auth.get('operator_evidence'), str) and auth['operator_evidence'].strip(), 'OPERATOR_EVIDENCE_REQUIRED')
    checks = ACKS + ([] if kind == 'recovery' else ['acknowledge_nonabsolute_budget', 'acknowledge_existing_dict_use', 'acknowledge_uncalibrated_tolerances'])
    require(all(auth.get(k) is True for k in checks), 'EXPLICIT_RISK_ACKNOWLEDGEMENTS_REQUIRED')
    try: expiry = datetime.fromisoformat(auth['expires_at_utc'].replace('Z', '+00:00'))
    except (KeyError, ValueError, TypeError, AttributeError): raise Blocked('EXPIRY_REQUIRED') from None
    require(expiry.tzinfo is not None and now+timedelta(seconds=1 if kind == 'recovery' else 330) < expiry <= now+timedelta(hours=24), 'EXPIRED_OR_INSUFFICIENT_APPROVAL')
    return hashlib.sha256(identity.encode()).hexdigest(), expiry.timestamp()


def claim(auth, kind, target, now=None):
    key, expiry = validate_auth(auth, kind, target, now)
    # Read only filenames of historical ledgers, never credentials or old approval values.
    require(not any(PROJECT.rglob(key+'.claimed')), 'AUTHORIZATION_ALREADY_CONSUMED')
    path = owned(ROOT/'state'/kind/(key+'.claimed')); path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open('x', encoding='utf-8') as f:
            f.write(target['fingerprint']+'\n'); f.flush(); os.fsync(f.fileno())
    except FileExistsError: raise Blocked('AUTHORIZATION_ALREADY_CONSUMED') from None
    return key, expiry


def accept_recovery(contract, auth):
    require(contract == recovery_contract(), 'RECOVERY_CONTRACT_CHANGED')
    key, _ = claim(auth, 'recovery', contract)
    receipt = sealed(dict(schema='longcat.recovery-acceptance.v1', status='RECOVERY_ACCEPTED_FOR_STAGE2_ONLY',
        contract=contract['fingerprint'], image_id=IMAGE, runtime_fingerprint=RUNTIME,
        historical_result='FAIL', invoice_settlement='UNVERIFIED', approval=auth,
        accepted_at_utc=datetime.now(timezone.utc).isoformat()))
    atomic(owned(ROOT/'outputs'/'recovery'/key/'acceptance.local.json'), receipt)
    return receipt


def validate_receipt(receipt, contract):
    check_seal(receipt)
    require(receipt.get('schema') == 'longcat.recovery-acceptance.v1' and receipt.get('contract') == contract['fingerprint'] and
            receipt.get('status') == 'RECOVERY_ACCEPTED_FOR_STAGE2_ONLY' and receipt.get('image_id') == IMAGE and
            receipt.get('historical_result') == 'FAIL' and receipt.get('invoice_settlement') == 'UNVERIFIED' and
            receipt.get('runtime_fingerprint') == RUNTIME, 'RECOVERY_ACCEPTANCE_REQUIRED')
    # A receipt is tied to the locally consumed recovery approval, not a fabricated legacy image-ready record.
    auth = receipt['approval']; key = hashlib.sha256(auth['authorization_id'].encode()).hexdigest()
    validate_auth(auth, 'recovery', contract, datetime.fromisoformat(receipt['accepted_at_utc']))
    path = owned(ROOT/'state/recovery'/(key+'.claimed'))
    require(path.is_file() and path.read_text().strip() == contract['fingerprint'], 'RECOVERY_CLAIM_REQUIRED')
    require(auth.get('approved') is True and auth.get('fingerprint') == contract['fingerprint'] and
            auth.get('kind') == 'recovery' and all(auth.get(x) is True for x in ACKS), 'RECOVERY_APPROVAL_REQUIRED')


def validate_run(plan, auth, receipt):
    require(plan == make_plan(), 'STAGE2_PLAN_OR_SOURCE_CHANGED')
    contract = recovery_contract(); validate_receipt(receipt, contract)
    validate_auth(auth, 'stage2', plan)
    require(auth.get('recovery_receipt_fingerprint') == receipt['fingerprint'], 'RECOVERY_APPROVAL_BINDING_REQUIRED')
