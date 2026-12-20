"""Two separately authorized stages: CPU publisher pull, then offline Qwen voice."""

import argparse
import asyncio
from contextlib import suppress
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
import sys
import time
import zipfile

import modal
import modal_qwen_runner as q
import qwen_pull_bootstrap as bootstrap
import qwen_volume_runner as previous
from pipeline import fingerprint, sha256
from runtime_gate import specification

PLAN = q.ROOT/'operator-input/qwen-pull-plan-v2.local.json'
PAYLOAD = q.QWEN_ROOT/'publisher-pull-payload.zip'
RECOVERY = q.ROOT/'operator-input/qwen-pull-recovery.local.json'
VOICE_FUNCTION = q.run_qwen_once


def save(path, data):
    temp = path.with_suffix('.pending')
    temp.write_text(json.dumps(data, indent=2)+'\n')
    temp.replace(path)


def make_plan():
    request, _, _ = q.build_request()
    root = previous.STAGING
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        worker_entry=zipfile.ZipInfo('qwen_worker.py',date_time=(2026,1,1,0,0,0))
        archive.writestr(worker_entry,q.WORKER_SCRIPT.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
        for name in ('source', 'sox-lib', 'sox.bin', 'bin/sox'):
            directory = root/name
            for path in sorted([directory] if directory.is_file() else directory.rglob('*')):
                if path.is_file():
                    entry = zipfile.ZipInfo(str(path.relative_to(root)), date_time=(2026,1,1,0,0,0))
                    archive.writestr(entry, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    payload = output.getvalue()
    if len(payload) > 12*1024**2:
        raise ValueError('small bootstrap payload exceeds allowance')
    if PAYLOAD.exists():
        existing=PAYLOAD.read_bytes()
        if existing!=payload:
            # Preserve the already verified payload, whose worker ZIP entry used a wall-clock timestamp.
            with zipfile.ZipFile(io.BytesIO(existing)) as prior, zipfile.ZipFile(io.BytesIO(payload)) as rebuilt:
                if (prior.namelist()!=rebuilt.namelist()
                        or any(prior.read(name)!=rebuilt.read(name) for name in prior.namelist())):
                    raise ValueError('existing payload content differs')
            payload=existing
    if not PAYLOAD.exists():
        PAYLOAD.write_bytes(payload)
    spec = specification('qwen3_tts')['weights'][0]
    checkpoint = [dict(path=row['path'], bytes=row['bytes'], sha256=request['checkpoint_artifacts'][row['path']],
                       url=f'https://huggingface.co/{spec["repo"]}/resolve/{spec["revision"]}/{row["file"]}?download=true')
                  for row in spec['files']]
    wheel = Path(q._read_json(q.QWEN_EVIDENCE)['flash_attention_wheel_path'])
    result = dict(schema='qwen-publisher-pull-plan.v1', job_fingerprint=request['job_fingerprint'],
                  runtime_fingerprint=request['runtime_fingerprint'], image_id=previous.IMAGE_ID,
                  workspace=previous.WORKSPACE, environment='main', checkpoint=checkpoint,
                  payload_sha256=hashlib.sha256(payload).hexdigest(), payload_bytes=len(payload),
                  dependency_lock_sha256=sha256(q.DEPENDENCY_LOCK),
                  expected_distributions=q._read_json(q.DEPENDENCY_REVIEW)['installed_distributions'],
                  flash_attention=dict(url=q.FLASH_ATTENTION_RELEASE_URL,filename=wheel.name,
                                       bytes=wheel.stat().st_size,sha256=sha256(wheel)),
                  cpu_child_seconds=840, cpu_server_seconds=900, cpu_startup_seconds=120,
                  rates=previous.RATES, maximum_staged_bytes=12*1024**3,
                  setup_gross_ceiling_usd='0.25', voice_gross_ceiling_usd='0.10',
                  setup_cpu=1, setup_ram_mib=8192,
                  source_hashes={p.name:sha256(p) for p in (Path(__file__),Path(bootstrap.__file__),
                                Path(previous.__file__),Path(q.__file__),q.WORKER_SCRIPT)})
    return {**result,'fingerprint':fingerprint(result)}


def admit(plan, approval, phase):
    if (approval.get('schema')!='qwen-publisher-pull-authorization.v1'
            or approval.get('phase')!=phase or approval.get('allow_public_publisher_downloads') is not True):
        raise ValueError('fresh phase-specific publisher-pull approval required')
    if phase=='setup' and approval.get('retain_prepared_volume_hours')!=24:
        raise ValueError('explicit 24-hour prepared Volume retention approval required')
    if phase=='voice':
        previous.authorize({**plan,'costs':{'maximum_gross_usd':plan['voice_gross_ceiling_usd']}},
                           {**approval,'schema':'qwen-modal-authorization.v2'})
        return approval['authorization_id']
    # CPU setup neither transmits private voice inputs nor admits a GPU call.
    if (approval.get('approved') is not True or approval.get('plan_fingerprint')!=plan['fingerprint']
            or approval.get('job_fingerprint')!=plan['job_fingerprint']
            or (approval.get('workspace'),approval.get('modal_environment'))!=('nitish-70583','main')
            or type(approval.get('attempts')) is not int or approval['attempts']!=1
            or type(approval.get('retries')) is not int or approval['retries']!=0
            or approval.get('gpu') is not None or approval.get('allow_one_inference') is not False):
        raise ValueError('CPU setup approval must exclude GPU inference and bind the exact one-attempt plan')
    flags=('allow_runtime_upload','allow_cpu_preflight','allow_delete_new_volume_after_attempt',
           'accept_modal_data_handling','acknowledge_no_hard_spend_cap')
    if not all(approval.get(name) is True for name in flags):
        raise ValueError('CPU setup requires explicit payload, preflight, cleanup and billing approval')
    now=datetime.now(timezone.utc)
    checked=datetime.fromisoformat(approval['balance_checked_at_utc'])
    expires=datetime.fromisoformat(approval['expires_at_utc'])
    if (checked.tzinfo is None or expires.tzinfo is None
            or not now-timedelta(minutes=15)<=checked<=now
            or not now<expires<=now+timedelta(hours=2)):
        raise ValueError('fresh balance and unexpired CPU setup approval required')
    for field in ('operator','approval_evidence','balance_evidence'):
        if not isinstance(approval.get(field),str) or not approval[field].strip():
            raise ValueError(f'explicit evidence required: {field}')
    setup=Decimal(plan['setup_gross_ceiling_usd'])
    required=Decimal('20.00')+setup+Decimal(plan['voice_gross_ceiling_usd'])
    if (q._money(approval['gross_usd'],'gross')!=setup
            or q._money(approval['paid_spend_limit_usd'],'paid limit')!=0
            or q._money(approval['available_credits_usd'],'credits')<required):
        raise ValueError('CPU setup must protect $20 reserve and the subsequent voice allowance')
    key=approval.get('authorization_id','')
    if not __import__('re').fullmatch(r'[a-z0-9-]{16,80}',key):
        raise ValueError('fresh unique authorization ID required')
    return key


def cli_volume(*args):
    import subprocess
    subprocess.run([sys.executable,'-m','modal','volume',*args],check=True,timeout=60)


def guarded_call(fn, args, seconds, state):
    call=fn.spawn(*args)
    state['call_id']=call.object_id
    save(RECOVERY,state)
    try:
        return call.get(timeout=seconds)
    except BaseException:
        with suppress(Exception):
            call.cancel(terminate_containers=True)
        raise


def execute(phase, plan, approval, output):
    key=admit(plan,approval,phase)
    if make_plan()!=plan:
        raise ValueError('local plan inputs changed')
    asyncio.run(previous.provider_check())
    claim=q.ROOT/'operator-input/qwen-claims'/key
    q._exclusive_write(claim,(plan['fingerprint']+'\n').encode())
    state=dict(plan_fingerprint=plan['fingerprint'],phase=phase,authorization_id=key,
               started_at_utc=datetime.now(timezone.utc).isoformat(),status='STARTED')
    if phase=='setup':
        if RECOVERY.exists():
            raise ValueError('existing recovery checkpoint requires review before another setup')
        volume_name='qwen-pull-'+hashlib.sha256(key.encode()).hexdigest()[:24]
    else:
        prior=q._read_json(RECOVERY)
        if (prior.get('status')!='SETUP_READY' or prior.get('plan_fingerprint')!=plan['fingerprint']
                or not prior.get('volume_name')):
            raise ValueError('a verified setup receipt is required')
        volume_name=prior['volume_name']
        state['setup_receipt']=prior['setup_receipt']
    state['volume_name']=volume_name
    save(RECOVERY,state)
    if phase=='setup':
        cli_volume('create','--env','main','--version','2',volume_name)
    keep=False
    try:
        volume=modal.Volume.from_name(volume_name,environment_name='main',create_if_missing=False,version=2)
        volume.hydrate()
        import cloudpickle
        cloudpickle.register_pickle_by_value(bootstrap)
        cloudpickle.register_pickle_by_value(q)
        cloudpickle.register_pickle_by_value(sys.modules[__name__])
        app=modal.App(volume_name+'-'+phase)
        common=dict(image=modal.Image.from_id(plan['image_id']),serialized=True,include_source=False,
                    retries=0,min_containers=0,max_containers=1,buffer_containers=0,
                    scaledown_window=2,single_use_containers=True)
        if phase=='setup':
            fn=app.function(**common,cpu=(1,1),memory=(8192,8192),timeout=900,startup_timeout=120,
                            volumes={'/models':volume})(bootstrap.remote_setup)
            args=(plan,PAYLOAD.read_bytes(),q.DEPENDENCY_LOCK.read_bytes())
            seconds=1050
        else:
            request,audio,artifacts=q.build_request()
            fn=app.function(**common,**previous.GPU,gpu='L4',block_network=True,
                            volumes={'/models':volume.with_mount_options(read_only=True)})(remote_voice)
            args=(plan,state['setup_receipt'],request,audio,artifacts)
            seconds=380
        with app.run(environment_name='main'):
            state['app_id']=app.app_id
            save(RECOVERY,state)
            result=guarded_call(fn,args,seconds,state)
        if phase=='setup':
            if result.get('plan_fingerprint')!=plan['fingerprint']:
                raise ValueError('setup receipt plan differs')
            state.update(status='SETUP_READY',setup_receipt=result)
            from datetime import timedelta
            state['delete_or_use_by_utc']=(datetime.now(timezone.utc)+timedelta(hours=24)).isoformat()
            keep=True
        else:
            wav=result.pop('wav')
            if (not wav or len(wav)>q.MAX_OUTPUT_BYTES
                    or result['job_fingerprint']!=plan['job_fingerprint']):
                raise ValueError('voice output failed integrity gate')
            q._exclusive_write(output,wav)
            result.update(output_sha256=hashlib.sha256(wav).hexdigest(),creative_review='UNREVIEWED')
            q._exclusive_write(output.with_suffix('.receipt.json'),json.dumps(result,indent=2).encode())
            state.update(status='VOICE_RETRIEVED',output=str(output),voice_receipt=result)
    except BaseException as error:
        state.update(status='FAILED',error_type=type(error).__name__,error=str(error)[:500])
        raise
    finally:
        state['finished_at_utc']=datetime.now(timezone.utc).isoformat()
        if not keep:
            state['cleanup']='PENDING'
            save(RECOVERY,state)
            cli_volume('delete','--env','main','--yes',volume_name)
            state['cleanup']='DELETE_COMMAND_SUCCEEDED'
        save(RECOVERY,state)


def remote_voice(plan,ready,request,audio,artifacts):
    if ready.get('plan_fingerprint')!=plan['fingerprint']:
        raise ValueError('unexpected prepared runtime')
    root=Path('/models')
    for name,(size,expected) in ready['runtime_files'].items():
        file=root/name
        if file.stat().st_size!=size or bootstrap.digest(file)!=expected:
            raise ValueError('prepared runtime modified')
    return VOICE_FUNCTION(request,audio,artifacts)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['prepare','setup','voice'])
    parser.add_argument('--authorization',type=Path)
    parser.add_argument('--output',type=Path,default=q.ROOT/'operator-input/qwen-first-sample.wav')
    args=parser.parse_args()
    if args.phase=='prepare':
        plan=make_plan()
        q._exclusive_write(PLAN,(json.dumps(plan,indent=2)+'\n').encode())
        print(json.dumps({k:plan[k] for k in ('fingerprint','payload_bytes','setup_gross_ceiling_usd',
                                             'voice_gross_ceiling_usd')},indent=2))
    else:
        if args.authorization is None:
            parser.error('fresh explicit authorization required')
        execute(args.phase,q._read_json(PLAN),q._read_json(args.authorization),args.output)


if __name__=='__main__':
    main()
