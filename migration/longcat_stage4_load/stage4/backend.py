"""Reuse the verified Stage 2 owner-loop, call, cleanup, task-status and billing code."""
import asyncio
import hashlib
from datetime import datetime,timezone
from importlib import metadata
from pathlib import Path
import tempfile
from . import core as c
from stage2.backend import Backend as PreviousBackend


def checked_mount(volume, storage):
    """Check the same protobuf Modal 1.7.0 uses for FunctionCreate."""
    from modal import Volume
    from modal._utils.async_utils import synchronizer
    from modal.volume import _Volume, _volume_to_mount_proto

    c.require(isinstance(volume, Volume), 'PUBLIC_VOLUME_REQUIRED')
    internal = synchronizer._translate_in(volume)
    c.require(isinstance(internal, _Volume), 'SDK_VOLUME_TRANSLATION_FAILED')
    mount = _volume_to_mount_proto(storage['mount_path'], internal)
    c.require(mount.volume_id == volume.object_id == storage['volume_id'] == c.VOLUME_ID
              and mount.mount_path == storage['mount_path'] == '/models'
              and mount.read_only is True and not mount.sub_path,
              'EXACT_READ_ONLY_MODEL_MOUNT_REQUIRED')
    return mount


def define(modal,plan,key,source,volume):
    from .remote import prepare
    image=modal.Image.from_id(plan['image_id'])
    for name in plan['mounts']:image=image.add_local_file(Path(source)/name,'/opt/stage4/'+name,copy=False)
    app=modal.App('longcat-stage4-models-'+key[:16])
    fn=app.function(image=image,gpu='H200:1',cpu=(4,4),memory=(262144,262144),timeout=900,startup_timeout=120,
        retries=0,min_containers=0,max_containers=1,buffer_containers=0,scaledown_window=2,
        single_use_containers=True,include_source=False,serialized=False,secrets=[],
        volumes={plan['storage']['mount_path']:volume},block_network=True)(prepare)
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
                  storage.get('delete_allowed') is False and storage.get('read_only') is True and
                  storage.get('write_allowed') is False and storage.get('commit_allowed') is False,'EXISTING_MODEL_VOLUME_REQUIRED')
        existing=await self.rpc('VolumeGetById',pb.VolumeGetByIdRequest(volume_id=storage['volume_id']))
        c.require(existing.volume_id==storage['volume_id'] and existing.metadata.name==storage['volume'] and
                  existing.metadata.version==pb.VOLUME_FS_VERSION_V2,'EXISTING_MODEL_VOLUME_REQUIRED')
        # Build the hydrated handle from the already-read metadata; the SDK
        # loader/hydrate path would issue an extra default-retry read RPC.
        self.models=modal.Volume._new_hydrated(existing.volume_id,self.client,existing.metadata,skip_reload=True).with_mount_options(read_only=True)
        self.mount=checked_mount(self.models,storage)
        self.volume_id=self.mount.volume_id
        self.started=datetime.now(timezone.utc)
        self.source=tempfile.TemporaryDirectory(prefix='longcat-stage4-source-')
        for name,h in plan['mounts'].items():
            data=(c.ROOT/'stage4'/name).read_bytes();c.require(hashlib.sha256(data).hexdigest()==h,'SOURCE_CHANGED')
            (Path(self.source.name)/name).write_bytes(data)
        self.app,self.fn,self.image=define(modal,plan,key,self.source.name,self.models)
        self.context=self.app.run.aio(detach=False,environment_name='main')
        await self.context.__aenter__();self.entered=True;self.function_id=self.fn.object_id
        c.require(self.image.object_id==plan['image_id'],'NO_REBUILD_OR_IMAGE_REPLACEMENT')

    def identity(self):
        mount=getattr(self,'mount',None)
        return {**super().identity(),'volume_id':getattr(self,'volume_id',None),'volume_name':c.VOLUME,
                'volume_read_only':mount.read_only if mount is not None else None,
                'volume_mount_path':mount.mount_path if mount is not None else None}

    async def status(self):
        status=await super().status()
        if status!='STOPPED':return status
        for info in self.observed['terminal_tasks'].values():
            task=info['info']
            if task.get('gpu_type')!='H200' or task.get('gpu_config')!={'gpu_type':'H200','count':1}:
                return 'UNCONFIRMED'
        return 'STOPPED'
