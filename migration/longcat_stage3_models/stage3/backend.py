"""Reuse the verified Stage 2 owner-loop, call, cleanup, task-status and billing code."""
import asyncio
import hashlib
from datetime import datetime,timezone
from importlib import metadata
from pathlib import Path
import tempfile
from . import core as c
from stage2.backend import Backend as PreviousBackend


def define(modal,plan,key,source,volume):
    from .remote import prepare
    image=modal.Image.from_id(plan['image_id'])
    for name in plan['mounts']:image=image.add_local_file(Path(source)/name,'/opt/stage3/'+name,copy=False)
    app=modal.App('longcat-stage3-models-'+key[:16])
    fn=app.function(image=image,gpu=None,cpu=(2,2),memory=(4096,4096),timeout=2700,startup_timeout=120,
        retries=0,min_containers=0,max_containers=1,buffer_containers=0,scaledown_window=2,
        single_use_containers=True,include_source=False,serialized=False,secrets=[],
        volumes={'/models':volume},block_network=False)(prepare)
    return app,fn,image


class Backend(PreviousBackend):
    async def start(self,plan,key,expires_at):
        c.require(metadata.version('modal')=='1.7.0','PINNED_SDK_REQUIRED')
        from modal._utils.async_utils import synchronizer
        c.require(synchronizer._is_inside_loop(),'SDK_OWNER_LOOP_REQUIRED')
        import modal
        from modal.client import _Client
        from modal_proto import api_pb2 as pb
        from google.protobuf.empty_pb2 import Empty
        from google.protobuf.json_format import MessageToDict
        self.modal,self.pb,self.convert=modal,pb,MessageToDict
        self.client=await _Client.from_env();self.plan,self.key=plan,key
        c.require(self.client._cancellation_context_event_loop is asyncio.get_running_loop(),'SDK_CLIENT_LOOP_MISMATCH')
        workspace=await self.rpc('WorkspaceNameLookup',Empty());c.require(workspace.username=='nitish-70583','WORKSPACE_MISMATCH')
        envs=await self.rpc('EnvironmentList',Empty());env=[e for e in envs.items if e.name=='main']
        c.require(len(env)==1 and env[0].current_concurrent_gpus==env[0].current_concurrent_tasks==0,'ACTIVE_OR_UNKNOWN_RESOURCES')
        image=await self.rpc('ImageFromId',pb.ImageFromIdRequest(image_id=plan['image_id']))
        c.require(image.image_id==plan['image_id'] and image.metadata.image_builder_version=='2026.10' and
                  image.metadata.python_version_info.startswith('Python 3.11.18 '),'EXISTING_IMAGE_REQUIRED')
        d=await self.rpc('DictGetOrCreate',pb.DictGetOrCreateRequest(deployment_name=plan['replay_dict'],environment_name='main'))
        from modal.dict import _serialize_dict
        claimed=await self.rpc('DictUpdate',pb.DictUpdateRequest(dict_id=d.dict_id,if_not_exists=True,
            updates=_serialize_dict({key+':dispatch':dict(fingerprint=plan['fingerprint'],expires_at=expires_at)})))
        c.require(claimed.created,'DISPATCH_ALREADY_CONSUMED')
        storage=plan['storage']
        c.require(storage.get('reuse_existing') is True and storage.get('create_if_missing') is False and
                  storage.get('delete_allowed') is False,'EXISTING_MODEL_VOLUME_REQUIRED')
        existing=await self.rpc('VolumeGetById',pb.VolumeGetByIdRequest(volume_id=storage['volume_id']))
        c.require(existing.volume_id==storage['volume_id'] and existing.metadata.name==storage['volume'] and
                  existing.metadata.version==pb.VOLUME_FS_VERSION_V2,'EXISTING_MODEL_VOLUME_REQUIRED')
        # Build the hydrated handle from the already-read metadata; the SDK
        # loader/hydrate path would issue an extra default-retry read RPC.
        self.models=modal.Volume._new_hydrated(existing.volume_id,self.client,existing.metadata,skip_reload=True)
        self.volume_id=self.models.object_id
        self.started=datetime.now(timezone.utc)
        self.source=tempfile.TemporaryDirectory(prefix='longcat-stage3-source-')
        for name,h in plan['mounts'].items():
            data=(c.ROOT/'stage3'/name).read_bytes();c.require(hashlib.sha256(data).hexdigest()==h,'SOURCE_CHANGED')
            (Path(self.source.name)/name).write_bytes(data)
        self.app,self.fn,self.image=define(modal,plan,key,self.source.name,self.models)
        self.context=self.app.run.aio(detach=False,environment_name='main')
        await self.context.__aenter__();self.entered=True;self.function_id=self.fn.object_id
        c.require(self.image.object_id==plan['image_id'],'NO_REBUILD_OR_IMAGE_REPLACEMENT')

    def identity(self):
        return {**super().identity(),'volume_id':getattr(self,'volume_id',None),'volume_name':c.VOLUME}

    async def status(self):
        status=await super().status()
        if status!='STOPPED':return status
        for info in self.observed['terminal_tasks'].values():
            task=info['info']
            if task.get('gpu_type','CPU')!='CPU' or task.get('gpu_config',{}).get('count',0)!=0:
                return 'UNCONFIRMED'
        return 'STOPPED'
