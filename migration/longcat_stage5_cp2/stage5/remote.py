"""One guarded generation, with ordered video chunks over Modal's data plane."""
import asyncio
from importlib import metadata
import json
import os
from pathlib import Path
import sys
import tempfile
import time

from stage4.process import bounded
from stage4.remote import _rpc_on_owner_loop, seal
from .media import CHUNK, DELIVERY, OUTPUTS, sha_file
from .policy import CAP, PARALLEL, PROFILE, SCHEMA, SCOPE


async def generate_clip(plan, key, deadline):
    from modal.client import _Client
    from modal.dict import _serialize_dict
    from modal_proto import api_pb2 as pb
    from modal._utils.blob_utils import MAX_OBJECT_SIZE_BYTES

    body={k:v for k,v in plan.items() if k!='fingerprint'}
    if (metadata.version('modal')!='1.7.0' or plan.get('schema')!=SCHEMA
            or plan['fingerprint']!=seal(body) or time.time()>=deadline
            or len(key)!=64 or any(ch not in '0123456789abcdef' for ch in key)
            or plan['delivery']!=DELIVERY or not plan['operator_inputs']
            or plan['storage']['read_only'] is not True or plan['storage']['mount_path']!='/models'
            or plan['scope']!=SCOPE or plan['profile']!=PROFILE or plan['parallel']!=PARALLEL
            or plan['max_gross_usd']!=CAP):
        raise ValueError('CP2_PLAN_REJECTED')
    for module,digest in plan['mounts'].items():
        if sha_file(Path('/opt')/module)!=digest:
            raise ValueError('STAGE5_SOURCE_CHANGED')
    task=os.environ.get('MODAL_TASK_ID','')
    if not task.startswith('ta-'):
        raise ValueError('TASK_ID_REQUIRED')
    client=getattr(_Client,'_client_from_env',None)
    if client is None or client.is_closed():
        client=await _Client.from_env()
    d=await _rpc_on_owner_loop(client,'DictGetOrCreate',pb.DictGetOrCreateRequest(
        deployment_name=plan['replay_dict'],environment_name='main'))
    claim=await _rpc_on_owner_loop(client,'DictUpdate',pb.DictUpdateRequest(
        dict_id=d.dict_id,if_not_exists=True,updates=_serialize_dict(
            {key+':body':dict(fingerprint=plan['fingerprint'],expires_at=deadline)})))
    remaining=min(plan['profile']['child_s'],deadline-time.time()-90)
    if not claim.created or remaining<=0:
        raise ValueError('BODY_CLAIM_OR_DEADLINE_REJECTED')
    # Check the negotiated SDK inline threshold before doing paid inference.
    from modal._runtime.container_io_manager import _ContainerIOManager
    io=_ContainerIOManager._singleton
    if io is None or min(MAX_OBJECT_SIZE_BYTES,io._max_object_size_bytes)<CHUNK+4096:
        raise ValueError('INLINE_TRANSFER_LIMIT_INSUFFICIENT')
    yield dict(kind='started',task_id=task,claim_key=key,plan_fingerprint=plan['fingerprint'])
    with tempfile.TemporaryDirectory(prefix='longcat-stage5-') as folder:
        job=Path(folder)
        request=job/'plan.json'
        request.write_text(json.dumps(plan,allow_nan=False),encoding='utf8')
        metrics=await asyncio.to_thread(bounded,[sys.executable,'-B','-m','stage5.worker',str(request),str(job),
                                                str(time.time()+remaining)],remaining)
        yield dict(kind='manifest',metrics=metrics)
        for name in OUTPUTS:
            with (job/name).open('rb') as stream:
                offset=0
                for chunk in iter(lambda:stream.read(CHUNK),b''):
                    if time.time()>=deadline-10:
                        raise ValueError('OUTPUT_TRANSFER_DEADLINE')
                    yield dict(kind='chunk',name=name,offset=offset,bytes=chunk)
                    offset+=len(chunk)
        yield dict(kind='complete',task_id=task)
