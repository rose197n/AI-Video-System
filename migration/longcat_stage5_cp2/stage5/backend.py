"""Reuse Stage 4's Modal lifecycle and read-only mount checks."""
import asyncio
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
import shutil
import tempfile

from . import core as c
from stage4.backend import Backend as LoadBackend, PreviousBackend as LifecycleBackend, checked_mount
from .media import sha_file
from .remote import generate_clip
from .retrieve import receive


def define(modal, plan, key, snapshot, models):
    image=modal.Image.from_id(plan['image_id'])
    for name in plan['mounts']:
        image=image.add_local_file(snapshot/name,'/opt/'+name,copy=False)
    for name in plan['operator_inputs']['assets']:
        image=image.add_local_file(snapshot/'media'/name,'/opt/stage5-input/'+name,copy=False)
    app=modal.App('longcat-stage5-cp2-'+key[:16])
    p=plan['profile']
    fn=app.function(image=image,gpu='H200:2',cpu=(p['cpu'],p['cpu']),memory=(p['ram_mib'],p['ram_mib']),
        timeout=p['server_s'],startup_timeout=p['startup_s'],
        min_containers=0,max_containers=1,buffer_containers=0,scaledown_window=2,
        single_use_containers=True,include_source=False,is_generator=True,serialized=False,secrets=[],
        volumes={plan['storage']['mount_path']:models},block_network=True)(generate_clip)
    return app,fn,image


class Backend(LoadBackend):
    def __init__(self, paths, directory):
        super().__init__()
        self.input_paths=paths
        self.directory=directory

    async def start(self, plan, key, deadline):
        import modal
        from google.protobuf.empty_pb2 import Empty
        from google.protobuf.json_format import MessageToDict
        from modal._utils.async_utils import synchronizer
        from modal.client import _Client
        from modal.dict import _serialize_dict
        from modal_proto import api_pb2 as pb

        c.require(version('modal')=='1.7.0' and synchronizer._is_inside_loop(),'SDK_OWNER_LOOP_REQUIRED')
        self.modal,self.pb,self.convert=modal,pb,MessageToDict
        self.client=await _Client.from_env()
        self.plan,self.key=plan,key
        c.require(self.client._cancellation_context_event_loop is asyncio.get_running_loop(),'SDK_CLIENT_LOOP_MISMATCH')
        ws=await self.rpc('WorkspaceNameLookup',Empty())
        envs=await self.rpc('EnvironmentList',Empty())
        env=[x for x in envs.items if x.name==plan['environment']]
        c.require(ws.username==plan['workspace'] and len(env)==1 and
                  env[0].current_concurrent_gpus==env[0].current_concurrent_tasks==0,'WRONG_WORKSPACE_OR_BUSY')
        rates=await self.rpc('WorkspaceBillingRates',pb.WorkspaceBillingRatesRequest())
        c.require(all(rates.rates.get(k)==v for k,v in plan['pricing'].items()),'PRICING_CHANGED')
        im=await self.rpc('ImageFromId',pb.ImageFromIdRequest(image_id=plan['image_id']))
        c.require(im.image_id==plan['image_id'] and im.metadata.image_builder_version=='2026.10'
                  and im.metadata.python_version_info.startswith('Python 3.11.18 '),'EXISTING_IMAGE_REQUIRED')
        storage=plan['storage']
        existing=await self.rpc('VolumeGetById',pb.VolumeGetByIdRequest(volume_id=storage['volume_id']))
        c.require(existing.volume_id==storage['volume_id'] and existing.metadata.name==storage['volume']
                  and existing.metadata.version==pb.VOLUME_FS_VERSION_V2,'EXISTING_MODEL_VOLUME_REQUIRED')
        self.models=modal.Volume._new_hydrated(existing.volume_id,self.client,existing.metadata,
            skip_reload=True).with_mount_options(read_only=True)
        self.mount=checked_mount(self.models,storage)
        self.volume_id=self.mount.volume_id
        self.source=tempfile.TemporaryDirectory(prefix='longcat-stage5-input-')
        snapshot=Path(self.source.name)
        for name,src in c.source_mounts().items():
            dest=snapshot/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,dest)
            c.require(sha_file(dest)==plan['mounts'][name],'SOURCE_CHANGED')
        (snapshot/'media').mkdir()
        for name,src in self.input_paths.items():
            dest=snapshot/'media'/name
            shutil.copyfile(src,dest)
            asset=plan['operator_inputs']['assets'][name]
            c.require(dest.stat().st_size==asset['bytes'] and sha_file(dest)==asset['sha256'],'ASSET_CHANGED')
        self.app,self.fn,self.image=define(modal,plan,key,snapshot,self.models)
        d=await self.rpc('DictGetOrCreate',pb.DictGetOrCreateRequest(
            deployment_name=plan['replay_dict'],environment_name=plan['environment']))
        claimed=await self.rpc('DictUpdate',pb.DictUpdateRequest(dict_id=d.dict_id,if_not_exists=True,
            updates=_serialize_dict({key+':dispatch':dict(fingerprint=plan['fingerprint'],expires_at=deadline)})))
        c.require(claimed.created,'DISPATCH_ALREADY_CONSUMED')
        self.started=datetime.now(timezone.utc)
        self.context=self.app.run.aio(detach=False,environment_name=plan['environment'])
        await self.context.__aenter__()
        self.entered=True
        self.function_id=self.fn.object_id
        c.require(self.image.object_id==plan['image_id'],'NO_REBUILD_OR_IMAGE_REPLACEMENT')

    async def work(self, plan, key, deadline):
        return await receive(self.fn.remote_gen.aio(plan,key,deadline),self.directory,plan,key,self.tasks)

    async def status(self):
        # The single-GPU Stage 4 override checks for count=1. Reuse its
        # parent lifecycle checks, then require the exact CP2 allocation.
        if await LifecycleBackend.status(self) != 'STOPPED':
            return 'UNCONFIRMED'
        expected = {'gpu_type':'H200','count':2}
        if not self.observed['terminal_tasks'] or any(
            entry['info'].get('gpu_type')!='H200' or entry['info'].get('gpu_config')!=expected
            for entry in self.observed['terminal_tasks'].values()
        ):
            return 'UNCONFIRMED'
        return 'STOPPED'

