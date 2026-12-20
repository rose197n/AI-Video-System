"""One CPU worker, existing replay Dict, direct model Volume; no GPU imports."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import time
from .process import bounded

RECOVERY_SCHEMA='longcat.stage3.verification-recovery.v1'
COMMIT_ATTEMPT_TIMEOUT_S=30


async def _rpc_on_owner_loop(client,name,q,*,retry=None,timeout=30):
    """Run an RPC on the SDK client's owning event-loop thread.

    In a Modal container, prepare() runs on UserCodeEventLoop while the cached
    SDK client and its channels belong to the synchronicity owner loop. Calling
    the stub from the user loop triggers task-context warnings and bypasses the
    client's cancellation context. Scheduling the call onto the owner loop
    keeps the SDK's cancellation path intact. Default calls use retry=None with
    a bounded timeout; VolumeCommit passes an SDK Retry(max_retries=0) so the
    SDK request wrapper supplies the required idempotency metadata in one
    bounded attempt.
    """
    async def call():
        if retry is None:
            return await getattr(client._stub,name)(q,retry=None,timeout=timeout)
        return await getattr(client._stub,name)(q,retry=retry)
    owner=getattr(client,'_cancellation_context_event_loop',None)
    current=asyncio.get_running_loop()
    if owner is None or owner is current:
        return await call()
    if owner.is_closed() or not owner.is_running():
        raise ValueError('SDK_OWNER_LOOP_UNAVAILABLE')
    try:
        future=asyncio.run_coroutine_threadsafe(call(),owner)
    except RuntimeError:
        raise ValueError('SDK_OWNER_LOOP_UNAVAILABLE') from None
    return await asyncio.wrap_future(future)


async def _commit_volume(client,volume_id):
    """One bounded VolumeCommit through the pinned SDK retry/metadata wrapper.

    Modal SDK 1.7.0 Volume.commit calls client._stub.VolumeCommit with
    Retry(max_retries=90), which routes through _retry_transient_errors to add
    x-idempotency-key and retry metadata. Retry(max_retries=0) uses the same
    supported request path but makes at most one attempt. total_timeout is
    below the SDK's minimum 0.1s server-throttle delay so a server retry
    instruction is also final (no automatic retry); attempt_timeout bounds the
    actual RPC at 30s through the matching attempt_timeout_floor.
    """
    from modal._utils.grpc_utils import Retry
    from modal_proto import api_pb2 as pb
    retry=Retry(max_retries=0,attempt_timeout=COMMIT_ATTEMPT_TIMEOUT_S,
                total_timeout=0.05,attempt_timeout_floor=COMMIT_ATTEMPT_TIMEOUT_S)
    return await _rpc_on_owner_loop(client,'VolumeCommit',
        pb.VolumeCommitRequest(volume_id=volume_id),retry=retry)


def child_command(expires_at):
    return ("import json;from stage3.worker import download;"
            "print(json.dumps(download('/models','/opt/step3c4/models.json',"
            +repr(expires_at-45)+",check_free_space=False),allow_nan=False))")


def recovery_verify_command():
    return ("import json;from preflight.step3c4.models import manifest;"
            "from stage3.verifier import verify;"
            "print(json.dumps(verify('/models',manifest('/opt/step3c4/models.json')),"
            "allow_nan=False))")


def _fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),
        ensure_ascii=False,allow_nan=False).encode()).hexdigest()


def _safe_path(root,parts):
    root=Path(root)
    current=root
    if not parts:
        raise ValueError('RECOVERY_PATH_UNSAFE')
    for part in parts:
        if (not isinstance(part,str) or part in ('','.','..') or
                '/' in part or '\\' in part or ':' in part):
            raise ValueError('RECOVERY_PATH_UNSAFE')
        current=current/part
        if current.is_symlink():
            raise ValueError('RECOVERY_PATH_SYMLINK_REJECTED')
    try:
        resolved=current.resolve()
    except OSError:
        raise ValueError('RECOVERY_PATH_UNSAFE') from None
    if root.resolve() not in resolved.parents:
        raise ValueError('RECOVERY_PATH_ESCAPE')
    return current


def _recovery_verification(plan,manifest_path,root):
    """Validate the persisted prior read-back receipt and cached file layout.

    The receipt is cryptographically pinned by the approved plan and bound to
    the prior plan fingerprint, manifest fingerprint and every manifest entry.
    All 40 cached paths are revalidated for path safety, symlinks below the
    trusted root and exact sizes. The caller then runs the same full SHA-256
    read-back verifier that produced the receipt, so current cached contents
    are confirmed without downloading anything.
    """
    recovery=plan.get('verification_recovery')
    required=('schema','source_claim_key','source_plan_fingerprint','source_app_id',
              'receipt_path','receipt_sha256','receipt_bytes','manifest_fingerprint')
    if (not isinstance(recovery,dict) or set(recovery)!=set(required) or
            recovery.get('schema')!=RECOVERY_SCHEMA):
        raise ValueError('RECOVERY_BINDING_REQUIRED')
    key=recovery['source_claim_key']
    def hex64(v):return isinstance(v,str) and len(v)==64 and all(ch in '0123456789abcdef' for ch in v)
    if (not hex64(key) or recovery['receipt_path']!='receipts/'+key+'/verification.json' or
            not hex64(recovery['source_plan_fingerprint']) or
            not hex64(recovery['receipt_sha256']) or
            not hex64(recovery['manifest_fingerprint']) or
            not isinstance(recovery['source_app_id'],str) or
            not recovery['source_app_id'].startswith('ap-') or
            type(recovery['receipt_bytes']) is not int or recovery['receipt_bytes']<=0):
        raise ValueError('RECOVERY_BINDING_REQUIRED')
    raw_manifest=Path(manifest_path).read_bytes()
    if hashlib.sha256(raw_manifest).hexdigest()!=plan['manifest_sha256']:
        raise ValueError('MODEL_MANIFEST_CHANGED')
    spec=json.loads(raw_manifest.decode('utf-8'))
    files=spec.get('files') if isinstance(spec,dict) else None
    if (spec.get('schema')!='longcat.models.v1' or not isinstance(files,list) or
            len(files)!=plan['files'] or len({f.get('destination') for f in files})!=len(files) or
            len({f.get('sha256') for f in files})!=len(files) or
            sum(f['bytes'] for f in files)!=plan['bytes'] or
            _fingerprint(spec)!=recovery['manifest_fingerprint']):
        raise ValueError('RECOVERY_MANIFEST_BINDING_REQUIRED')
    entries=[{'destination':f['destination'],'sha256':f['sha256'],'bytes':f['bytes']} for f in files]
    receipt_path=_safe_path(root,['receipts',key,'verification.json'])
    try:
        raw_receipt=receipt_path.read_bytes()
    except OSError:
        raise ValueError('RECOVERY_RECEIPT_MISSING') from None
    if (len(raw_receipt)!=recovery['receipt_bytes'] or
            hashlib.sha256(raw_receipt).hexdigest()!=recovery['receipt_sha256']):
        raise ValueError('RECOVERY_RECEIPT_BINDING_FAILED')
    receipt=json.loads(raw_receipt.decode('utf-8'))
    if (not isinstance(receipt,dict) or set(receipt)!={'plan_fingerprint','files'} or
            receipt['plan_fingerprint']!=recovery['source_plan_fingerprint']):
        raise ValueError('RECOVERY_RECEIPT_PLAN_MISMATCH')
    got=receipt['files']
    expected=dict(downloaded=0,reused=plan['files'],schema='longcat.models.v1',verified=True,
        manifest_fingerprint=recovery['manifest_fingerprint'],files=plan['files'],
        bytes=plan['bytes'],entries=entries)
    if (not isinstance(got,dict) or set(got)!=set(expected) or got!=expected or
            type(got.get('downloaded')) is not int or type(got.get('reused')) is not int or
            type(got.get('files')) is not int or type(got.get('bytes')) is not int or
            got.get('verified') is not True):
        raise ValueError('RECOVERY_RECEIPT_INVALID')
    for f in files:
        destination=f['destination']
        if (not isinstance(destination,str) or not destination or
                '\\' in destination or ':' in destination):
            raise ValueError('RECOVERY_PATH_UNSAFE')
        path=_safe_path(root,['models',*destination.split('/')])
        try:
            st=path.stat()
        except OSError:
            raise ValueError('RECOVERY_MODEL_MISSING') from None
        if not path.is_file() or st.st_size!=f['bytes']:
            raise ValueError('RECOVERY_MODEL_SIZE_MISMATCH')
    return got


async def prepare(plan,key,expires_at):
    from modal.client import _Client
    from modal.dict import _serialize_dict
    from modal_proto import api_pb2 as pb
    if time.time()>=expires_at or plan['profile']['gpu'] is not None or plan['phase']!='models':
        raise ValueError('CPU_STAGE3_SCOPE_OR_DEADLINE')
    if Path('/dev/nvidia0').exists():raise ValueError('CPU_ONLY_WORKER_REQUIRED')
    # The container bootstrap already created the cached client on the SDK owner loop.
    client=getattr(_Client,'_client_from_env',None)
    if client is None or getattr(client,'is_closed',lambda:False)():
        client=await _Client.from_env()
    async def rpc(name,q):return await _rpc_on_owner_loop(client,name,q)
    guard=await rpc('DictGetOrCreate',pb.DictGetOrCreateRequest(deployment_name=plan['replay_dict'],environment_name='main'))
    claim=await rpc('DictUpdate',pb.DictUpdateRequest(dict_id=guard.dict_id,if_not_exists=True,
        updates=_serialize_dict({key+':body':dict(fingerprint=plan['fingerprint'],expires_at=expires_at)})))
    if not claim.created or time.time()>=expires_at:raise ValueError('BODY_CLAIM_REJECTED')
    manifest_path=Path('/opt/step3c4/models.json')
    if hashlib.sha256(manifest_path.read_bytes()).hexdigest()!=plan['manifest_sha256']:raise ValueError('MODEL_MANIFEST_CHANGED')
    storage=plan['storage']
    if (storage.get('reuse_existing') is not True or storage.get('create_if_missing') is not False or
            storage.get('delete_allowed') is not False):
        raise ValueError('EXISTING_MODEL_VOLUME_REQUIRED')
    vol=await rpc('VolumeGetById',pb.VolumeGetByIdRequest(volume_id=storage['volume_id']))
    if (vol.volume_id!=storage['volume_id'] or vol.metadata.name!=storage['volume'] or
            vol.metadata.version!=pb.VOLUME_FS_VERSION_V2):
        raise ValueError('EXISTING_MODEL_VOLUME_REQUIRED')
    if time.time()>=expires_at-30:raise ValueError('NO_COMMIT_TIME_REMAINING')
    verification=_recovery_verification(plan,manifest_path,Path('/models'))
    remaining=min(plan['profile']['child_s'],expires_at-time.time()-30)
    if remaining<=0:raise ValueError('NO_COMMIT_TIME_REMAINING')
    # Re-run the same full SHA-256 read-back verifier that produced the pinned
    # receipt. It re-reads every cached file in a bounded child; no downloads.
    try:
        recheck=await asyncio.to_thread(bounded,['python3','-B','-c',recovery_verify_command()],remaining)
    except Exception:
        raise ValueError('RECOVERY_FULL_READBACK_FAILED') from None
    expected=dict(schema='longcat.models.v1',verified=True,
        manifest_fingerprint=plan['verification_recovery']['manifest_fingerprint'],
        files=plan['files'],bytes=plan['bytes'])
    if recheck!=expected:
        raise ValueError('RECOVERY_FULL_READBACK_FAILED')
    if time.time()>=expires_at-30:raise ValueError('NO_COMMIT_TIME_REMAINING')
    verification={**verification,'integrity_recheck':recheck}
    await _commit_volume(client,vol.volume_id)
    if time.time()>=expires_at:raise ValueError('COMMIT_RESULT_TOO_LATE')
    return dict(schema='longcat.stage3.models-result.v1',plan_fingerprint=plan['fingerprint'],claim_key=key,
        task_id=os.environ.get('MODAL_TASK_ID'),image_id=plan['image_id'],volume_id=storage['volume_id'],
        manifest_sha256=plan['manifest_sha256'],verification=verification,commit_confirmed=True,
        production_approval='UNREVIEWED')
