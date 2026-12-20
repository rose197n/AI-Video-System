"""Future Modal implementation. No SDK import/network at construction time."""
import asyncio
import json
from pathlib import Path
import shutil
import tempfile

from .config import Blocked
from preflight.step3c4.core import atomic_json,sha_file
from preflight.step3c4.modal_backend import ModalBackend as ReferenceAdapter


class Backend:
    def __init__(self):
        self.app=self.call=self.context=self.temporary=self.fn=None
        self.before=None

    async def start(self,plan,key,directory,expires_at):
        import modal
        from . import remote
        self.modal,self.plan,self.key,self.expires_at=modal,plan,key,expires_at
        self.directory=directory
        self.adapter=ReferenceAdapter()
        self.before=await self.adapter._summary()
        phase,profile=plan['phase'],plan['profile']
        self.app=modal.App('longcat-cost-'+phase+'-'+key[:16])
        if phase=='image':
            from .image import stage_context,define_image
            self.temporary=tempfile.TemporaryDirectory(prefix='longcat-build-context-')
            stage_context(self.temporary.name)
            self.image=define_image(modal,self.temporary.name)
            function=remote.probe_image
            options=dict(cpu=(.125,.125),memory=(128,128),timeout=60,startup_timeout=60)
        else:
            self.image=modal.Image.from_id(plan['image_receipt']['modal_image_id'])
            await self.image.hydrate.aio()
            create=phase=='models' and plan['storage'].get('create') is True
            self.models=modal.Volume.from_name(plan['storage']['models'],create_if_missing=create)
            self.outputs=modal.Volume.from_name(plan['storage']['outputs'],create_if_missing=create)
            self.claims=modal.Dict.from_name(plan['storage']['claims'],create_if_missing=create)
            await self.models.hydrate.aio()
            await self.outputs.hydrate.aio()
            await self.claims.hydrate.aio()
            if phase=='first':
                await self._upload_inputs(plan,key)
            function=remote.prepare_models if phase=='models' else remote.generate_once
            options=dict(cpu=(profile['cpu'],profile['cpu']),memory=(profile['ram']*1024,profile['ram']*1024),
                         timeout=profile['timeout'],startup_timeout=120,
                         volumes={'/models':self.models,'/outputs':self.outputs},
                         block_network=phase=='first')
            if profile['gpu']:options['gpu']=profile['gpu']
        self.fn=self.app.function(image=self.image,retries=0,min_containers=0,max_containers=1,
                    buffer_containers=0,scaledown_window=2,single_use_containers=True,
                    include_source=False,secrets=[],**options)(function)
        self.context=self.app.run.aio(detach=False)
        await self.context.__aenter__()

    async def _upload_inputs(self,plan,key):
        with tempfile.TemporaryDirectory(prefix='longcat-inputs-') as temporary:
            temp=Path(temporary)
            assets=[]
            for a in plan['assets']:
                name='character.png' if a['role']=='image' else 'speech.wav'
                shutil.copyfile(a['path'],temp/name)
                if sha_file(temp/name)!=a['sha256']:raise Blocked('ASSET_CHANGED_BEFORE_UPLOAD')
                assets.append({**{k:v for k,v in a.items() if k!='path'},'path':'/outputs/'+key+'/inputs/'+name})
            request=dict(baseline=plan['baseline'],operator=plan['operator'],assets=assets,
                         delivery=plan['delivery'],output_dir='/outputs/'+key,model_root='/models/models',
                         manifest_sha256=plan['manifest_sha256'],command_timeout_s=plan['profile']['command'])
            atomic_json(temp/'request.json',request)
            def upload():
                with self.outputs.batch_upload(force=False) as batch:
                    for name in ['character.png','speech.wav','request.json']:
                        batch.put_file(temp/name,key+'/inputs/'+name)
            await asyncio.to_thread(upload)

    async def work(self):
        args=() if self.plan['phase']=='image' else (self.plan,self.key,self.expires_at)
        self.call=await self.fn.spawn.aio(*args)
        atomic_json(self.directory/'resource.json',self.identity())
        self.value=await self.call.get.aio(timeout=self.plan['profile']['deadline'])
        return self.value

    def identity(self):
        return dict(app_id=self.app.app_id if self.app else None,
                    function_id=self.fn.object_id if self.fn else None,
                    call_id=self.call.object_id if self.call else None)

    async def stop(self):
        # Stop the whole OWN ephemeral App, including containers rescheduled by
        # the provider. Not a workspace-wide stop and never a new deployment.
        if self.call is not None:
            try:await asyncio.wait_for(self.call.cancel.aio(terminate_containers=True),5)
            except Exception:pass
        try:
            if self.app is not None and self.app.app_id:
                await self.app.stop.aio()
        finally:
            try:
                if self.context is not None:
                    await self.context.__aexit__(None,None,None)
            finally:
                if self.temporary is not None:self.temporary.cleanup()

    async def status(self):
        if self.app is None or not self.app.app_id:return 'UNKNOWN'
        for _ in range(5):
            info=await self.app.info.aio(refresh=True)
            state=getattr(info.lifecycle.state,'value',info.lifecycle.state)
            if state=='stopped':
                stats=await self.fn.get_current_stats.aio()
                return 'STOPPED' if stats.num_total_runners==0 and stats.num_running_inputs==0 else 'UNCONFIRMED'
            await asyncio.sleep(.25)
        return 'UNCONFIRMED'

    async def finish(self,directory):
        if self.plan['phase']=='image':
            if any(self.value.get(k) is not True for k in ['imports_passed','commercial_mdx_only','no_gpu_build']):
                raise Blocked('IMAGE_PROBE_FAILED')
            receipt={**self.value,'modal_image_id':self.image.object_id,
                     **{k:self.plan[k] for k in ['locked_bundle','cost_bundle','manifest_sha256','runtime_fingerprint']}}
            atomic_json(directory/'image-ready.json',receipt)
        elif self.plan['phase']=='models':
            if self.value.get('verified') is not True:raise Blocked('MODEL_VERIFICATION_FAILED')
            atomic_json(directory/'models-ready.json',self.value)
        else:
            self.adapter.outputs=self.outputs
            await self.adapter.retrieve(self.key,directory)
            try:
                data=bytearray()
                async for block in self.outputs.read_file.aio(self.key+'/resource-measurements.json'):
                    data.extend(block)
                    if len(data)>65536:raise Blocked('MEASUREMENT_RECEIPT_TOO_LARGE')
                atomic_json(directory/'resource-measurements.json',json.loads(data))
            except Exception:
                atomic_json(directory/'resource-measurements.json',dict(availability='UNKNOWN'))

    async def billing(self):
        after=await self.adapter._summary()
        return dict(scope='workspace',settled=False,before=self.before,after=after,
                    actual_attempt_cost='UNKNOWN',resource=self.identity())
