"""One read-only H200 loading diagnostic. No downloads or generation."""
import asyncio
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import tempfile
import time
from .process import bounded

async def _rpc_on_owner_loop(client,name,q,*,retry=None,timeout=30):
    """Run an RPC on the SDK client's owning event-loop thread.

    In a Modal container, prepare() runs on UserCodeEventLoop while the cached
    SDK client and its channels belong to the synchronicity owner loop. Calling
    the stub from the user loop triggers task-context warnings and bypasses the
    client's cancellation context. Scheduling the call onto the owner loop
    keeps the SDK's cancellation path intact. Calls use retry=None with a
    bounded timeout. This worker has no storage mutation operations.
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



def seal(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def child_command(path):
    return ['python3','-B','-m','stage4.loader',str(path)]


async def prepare(plan,key,expires_at):
    from .loader import scope
    scope(plan)
    if metadata.version('modal')!='1.7.0':raise ValueError('PINNED_SDK_REQUIRED')
    if (plan.get('schema')!='longcat.stage4.h200-model-load.v1' or
        plan.get('fingerprint')!=seal({k:v for k,v in plan.items() if k!='fingerprint'}) or
        time.time()>=expires_at):raise ValueError('PLAN_OR_DEADLINE_INVALID')
    for name,h in plan['mounts'].items():
        if name not in ['__init__.py','remote.py','loader.py','verifier.py','process.py'] or hashlib.sha256((Path('/opt/stage4')/name).read_bytes()).hexdigest()!=h:
            raise ValueError('SOURCE_CHANGED')
    storage=plan['storage']
    if (storage.get('read_only') is not True or storage.get('write_allowed') is not False or
        storage.get('commit_allowed') is not False or storage.get('reuse_existing') is not True or
        storage.get('create_if_missing') is not False or storage.get('delete_allowed') is not False):
        raise ValueError('READ_ONLY_EXISTING_VOLUME_REQUIRED')
    from modal.client import _Client
    from modal.dict import _serialize_dict
    from modal_proto import api_pb2 as pb
    client=getattr(_Client,'_client_from_env',None)
    if client is None or getattr(client,'is_closed',lambda:False)():client=await _Client.from_env()
    guard=await _rpc_on_owner_loop(client,'DictGetOrCreate',pb.DictGetOrCreateRequest(deployment_name=plan['replay_dict'],environment_name='main'))
    claim=await _rpc_on_owner_loop(client,'DictUpdate',pb.DictUpdateRequest(dict_id=guard.dict_id,if_not_exists=True,
        updates=_serialize_dict({key+':body':dict(fingerprint=plan['fingerprint'],expires_at=expires_at)})))
    if not claim.created:raise ValueError('BODY_CLAIM_REJECTED')
    remaining=min(plan['profile']['child_s'],expires_at-time.time()-30)
    if remaining<=0:raise ValueError('NO_LOAD_TIME_REMAINING')
    with tempfile.TemporaryDirectory(prefix='longcat-stage4-plan-') as work:
        path=Path(work)/'plan.json';path.write_text(json.dumps(plan,allow_nan=False))
        value=await asyncio.to_thread(bounded,child_command(path),remaining)
    if time.time()>=expires_at:raise ValueError('LATE_LOAD_RESULT_REJECTED')
    return dict(schema='longcat.stage4.load-result.v1',plan_fingerprint=plan['fingerprint'],claim_key=key,
        image_id=plan['image_id'],volume_id=storage['volume_id'],task_id=os.environ.get('MODAL_TASK_ID'),
        load=value,production_approval='UNREVIEWED')
