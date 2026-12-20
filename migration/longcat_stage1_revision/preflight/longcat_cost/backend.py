"""Stage 1 CPU-only execution adapter. Construction has no SDK/RPC effects."""
import asyncio
from importlib import metadata
from pathlib import Path
import tempfile

from .config import Blocked,validate
from preflight.step3c4.core import atomic_json

def safe_id(obj,attribute='object_id'):
    try:return getattr(obj,attribute,None) if obj is not None else None
    except Exception:return None

class Backend:
    def __init__(self,expected_workspace):
        self.expected_workspace=expected_workspace
        self.app=self.fn=self.call=self.image=self.context=self.temporary=None
        self.builders=[];self.before=None;self.status_evidence={};self.build_attempted=False

    def _snapshot(self):
        from modal.workspace import Workspace
        ws=Workspace.from_context().hydrate()
        if ws.name!=self.expected_workspace:raise Blocked('WORKSPACE_MISMATCH')
        summary=ws.billing.summary()
        return dict(workspace=ws.name,metered=str(summary.metered_cost),billed=str(summary.billed_cost))

    async def start(self,plan,key,directory,expires_at):
        validate(plan)
        if metadata.version('modal')!='1.7.0':raise Blocked('PINNED_MODAL_SDK_REQUIRED')
        import modal
        from .image import stage_context,define_image,builder_functions
        from .remote import probe_image
        self.modal,self.plan,self.key,self.expires_at,self.directory=modal,plan,key,expires_at,directory
        self.before=await asyncio.to_thread(self._snapshot)
        # Explicitly scoped control metadata only: never model/output Volumes.
        self.guard=modal.Dict.from_name(plan['controls']['replay_dict'],environment_name='main',create_if_missing=True)
        await self.guard.hydrate.aio()
        self.app=modal.App('longcat-stage1-cpu-'+key[:16])
        self.temporary=tempfile.TemporaryDirectory(prefix='longcat-stage1-context-')
        stage_context(self.temporary.name)
        self.image=define_image(modal,self.temporary.name,plan,key,expires_at)
        self.builders=builder_functions(self.image)
        self.fn=self.app.function(image=self.image,gpu=None,cpu=(.125,.125),memory=(128,128),
            timeout=60,startup_timeout=60,retries=0,min_containers=0,max_containers=1,
            buffer_containers=0,scaledown_window=2,single_use_containers=True,include_source=False,secrets=[])(probe_image)
        self.context=self.app.run.aio(detach=False,environment_name='main')
        self.build_attempted=True
        await self.context.__aenter__()

    async def work(self):
        self.call=await self.fn.spawn.aio(self.plan['runtime_fingerprint'],self.plan['cost_bundle'],self.key,self.expires_at)
        atomic_json(self.directory/'resource.json',self.identity())
        self.value=await self.call.get.aio(timeout=self.plan['profile']['deadline'])
        return self.value

    def identity(self):
        return dict(app_id=safe_id(self.app,'app_id'),function_id=safe_id(self.fn),call_id=safe_id(self.call),
            image_id=safe_id(self.image),builder_function_ids=[safe_id(x) for x in self.builders],
            app_name='longcat-stage1-cpu-'+self.key[:16] if hasattr(self,'key') else None,
            status_evidence=self.status_evidence)

    async def stop(self):
        try:
            if self.call is not None:
                try:await asyncio.wait_for(self.call.cancel.aio(terminate_containers=True),5)
                except Exception:pass
            if safe_id(self.app,'app_id'):await asyncio.wait_for(self.app.stop.aio(),10)
        finally:
            try:
                if self.context is not None:await asyncio.wait_for(self.context.__aexit__(None,None,None),10)
            finally:
                if self.temporary is not None:self.temporary.cleanup()

    async def status(self):
        if not safe_id(self.app,'app_id'):return 'UNKNOWN'
        info=await self.app.info.aio(refresh=True)
        state=getattr(info.lifecycle.state,'value',info.lifecycle.state)
        self.status_evidence=dict(app_state=state,registered_functions=dict(info.functions),servers=dict(info.servers),checks=[])
        if state!='stopped' or info.servers:return 'UNCONFIRMED'
        handles={}
        for fid in info.functions.values():handles[fid]=self.modal.Function.from_id(fid)
        for fn in self.builders:
            fid=safe_id(fn)
            if fid is None:
                self.status_evidence['builder_handle']='UNKNOWN'
                return 'UNCONFIRMED'
            handles[fid]=fn
        if self.build_attempted and not self.builders:return 'UNCONFIRMED'
        for fid,fn in handles.items():
            stats=await fn.get_current_stats.aio()
            row=dict(function_id=fid,runners=stats.num_total_runners,inputs=stats.num_running_inputs)
            self.status_evidence['checks'].append(row)
            if row['runners']!=0 or row['inputs']!=0:return 'UNCONFIRMED'
        return 'STOPPED'

    async def finish(self,directory):
        value=self.value
        if any(value.get(k) is not True for k in ['imports_passed','commercial_mdx_only','no_gpu_build']):raise Blocked('CPU_PROBE_REQUIRED')
        for field,expected in [('runtime_fingerprint',self.plan['runtime_fingerprint']),('stage1_adapter_fingerprint',self.plan['cost_bundle']),('stage1_claim_key',self.key)]:
            if value.get(field)!=expected:raise Blocked('IMAGE_RECEIPT_MISMATCH')
        if value.get('modal_sdk')!='1.7.0' or value.get('python')!='3.11.18' or value.get('flash_wheel_sha256')!=self.plan['artifact_policy']['flash_wheel_sha256']:
            raise Blocked('RUNTIME_VERSION_OR_WHEEL_MISMATCH')
        if not safe_id(self.image):raise Blocked('BUILT_IMAGE_ID_REQUIRED')
        receipt={**value,'modal_image_id':safe_id(self.image),
            **{k:self.plan[k] for k in ['runtime_fingerprint','cost_bundle','locked_bundle','manifest_sha256']},
            'stage':'CPU_IMAGE_ONLY','production_approval':'UNREVIEWED'}
        atomic_json(Path(directory)/'image-ready.json',receipt)

    async def billing(self):
        after=await asyncio.to_thread(self._snapshot)
        return dict(scope='workspace',settled=False,before=self.before,after=after,actual_attempt_cost='UNKNOWN',resource=self.identity(),
            required_followup='Reconcile app/builder/probe resource charges; workspace delta is not settled attempt cost')
