"""Future Modal adapter. Constructing this class is inert; no module-level SDK imports."""
from datetime import datetime, timezone
from importlib import metadata
import asyncio
import hashlib
from pathlib import Path
import tempfile
import time

from .core import ROOT, IMAGE, Blocked, require


def snapshot_sources(plan, directory):
    for name in ['__init__.py', 'remote.py']:
        data = (ROOT/'stage2'/name).read_bytes()
        require(hashlib.sha256(data).hexdigest() == plan['source_mounts'][name], 'SOURCE_MOUNT_CHANGED')
        (Path(directory)/name).write_bytes(data)


def define(modal, plan, key, source=None):
    from .remote import diagnostic
    image = modal.Image.from_id(IMAGE)
    for name in ['__init__.py', 'remote.py']:
        image = image.add_local_file((Path(source) if source else ROOT/'stage2')/name, '/opt/stage2/'+name, copy=False)
    app = modal.App('longcat-stage2-diagnostic-'+key[:16])
    fn = app.function(image=image, gpu='H200', cpu=(2, 2), memory=(8192, 8192), timeout=180,
        startup_timeout=120, retries=0, min_containers=0, max_containers=1, buffer_containers=0,
        scaledown_window=2, single_use_containers=True, include_source=False, serialized=False,
        secrets=[], volumes={}, block_network=True)(diagnostic)
    return app, fn, image


class Backend:
    def __init__(self):
        self.app = self.call = self.fn = self.context = None
        self.source = None
        self.function_id = None; self.tasks = set(); self.observed = {}; self.entered = False

    async def rpc(self, name, request):
        return await getattr(self.client._stub, name)(request, retry=None, timeout=10)

    async def start(self, plan, key, expires_at):
        require(metadata.version('modal') == '1.7.0', 'PINNED_SDK_REQUIRED')
        from modal._utils.async_utils import synchronizer
        require(synchronizer._is_inside_loop(), 'SDK_OWNER_LOOP_REQUIRED')
        import modal
        from modal.client import _Client
        from modal_proto import api_pb2 as pb
        from google.protobuf.empty_pb2 import Empty
        from google.protobuf.json_format import MessageToDict
        self.modal, self.pb, self.convert = modal, pb, MessageToDict
        self.client = await _Client.from_env(); self.plan = plan; self.key = key
        require(self.client._cancellation_context_event_loop is asyncio.get_running_loop(),
                'SDK_CLIENT_LOOP_MISMATCH')
        ws = await self.rpc('WorkspaceNameLookup', Empty())
        require(ws.username == plan['workspace'], 'AUTHENTICATED_WORKSPACE_MISMATCH')
        envs = await self.rpc('EnvironmentList', Empty())
        env = [e for e in envs.items if e.name == 'main']
        require(len(env) == 1 and env[0].current_concurrent_tasks == env[0].current_concurrent_gpus == 0,
                'PREFLIGHT_ACTIVE_OR_UNKNOWN_RESOURCES')
        settings = await self.rpc('WorkspaceSettings', Empty())
        require((env[0].image_builder_version or settings.image_builder_version) == '2026.10', 'BUILDER_CHANGED')
        image = await self.rpc('ImageFromId', pb.ImageFromIdRequest(image_id=IMAGE))
        require(image.image_id == IMAGE and image.metadata.image_builder_version == '2026.10' and
                image.metadata.python_version_info.startswith('Python 3.11.18 '), 'IMAGE_LOOKUP_MISMATCH')
        # Existing Dict only. A separate dispatch claim happens before any GPU submission.
        d = await self.rpc('DictGetOrCreate', pb.DictGetOrCreateRequest(deployment_name=plan['replay_dict'], environment_name='main'))
        from modal.dict import _serialize_dict
        claimed = await self.rpc('DictUpdate', pb.DictUpdateRequest(dict_id=d.dict_id,
            updates=_serialize_dict({key+':dispatch': dict(expires_at=expires_at, fingerprint=plan['fingerprint'])}), if_not_exists=True))
        require(claimed.created, 'REMOTE_DISPATCH_ALREADY_CONSUMED')
        self.started = datetime.now(timezone.utc)
        self.source = tempfile.TemporaryDirectory(prefix='longcat-stage2-source-')
        snapshot_sources(plan, self.source.name)
        self.app, self.fn, self.image = define(modal, plan, key, self.source.name)
        self.context = self.app.run.aio(detach=False, environment_name='main')
        await self.context.__aenter__(); self.entered = True
        self.function_id = self.fn.object_id
        require(self.image.object_id == IMAGE, 'UNEXPECTED_IMAGE_REBUILD_OR_REPLACEMENT')

    async def work(self, plan, key, expiry):
        self.call = await self.fn.spawn.aio(plan, key, expiry)
        value = await self.call.get.aio(timeout=max(1, expiry-time.time()))
        if value.get('task_id'): self.tasks.add(value['task_id'])
        return value

    def identity(self):
        def safe(obj, name):
            try: return getattr(obj, name) if obj else None
            except Exception: return None
        return dict(app_id=safe(self.app, 'app_id'), function_id=self.function_id,
                    call_id=safe(self.call, 'object_id'), image_id=IMAGE, observed=self.observed)

    async def stop(self):
        # Each cleanup action is attempted even when the preceding one fails.
        errors = []
        for action in [lambda: self.call.cancel.aio(terminate_containers=True) if self.call else None,
                       lambda: self.app.stop.aio() if self.app and self.app.app_id else None,
                       lambda: self.context.__aexit__(None, None, None) if self.context else None,
                       lambda: self.source.cleanup() if self.source else None]:
            try:
                value = action()
                if value is not None: await asyncio.wait_for(value, 8)
            except (Exception, asyncio.CancelledError): errors.append('CLEANUP_ACTION_UNCONFIRMED')
        if errors: raise Blocked('CLEANUP_ACTION_UNCONFIRMED')

    async def status(self):
        from google.protobuf.empty_pb2 import Empty
        pb = self.pb; app_id = self.app.app_id if self.app else None
        if not app_id: return 'UNCONFIRMED'
        life = await self.rpc('AppGetLifecycle', pb.AppGetLifecycleRequest(app_id=app_id))
        tasks = await self.rpc('TaskList', pb.TaskListRequest(app_id=app_id, environment_name='main'))
        envs = await self.rpc('EnvironmentList', Empty())
        env = [e for e in envs.items if e.name == 'main']
        q = pb.AppFetchLogsRequest(app_id=app_id, limit=1000)
        q.since.FromDatetime(self.started); q.until.FromDatetime(datetime.now(timezone.utc))
        logs = await self.rpc('AppFetchLogs', q)
        self.tasks.update(b.task_id for b in logs.batches if b.task_id)
        self.observed = dict(lifecycle=self.convert(life, preserving_proto_field_name=True),
            active_tasks=self.convert(tasks, preserving_proto_field_name=True),
            environment=[dict(containers=e.current_concurrent_tasks, gpus=e.current_concurrent_gpus) for e in env], terminal_tasks={})
        stopped = life.lifecycle.app_state == pb.APP_STATE_STOPPED and not tasks.tasks and len(env) == 1 and env[0].current_concurrent_tasks == env[0].current_concurrent_gpus == 0
        if not stopped or not self.tasks: return 'UNCONFIRMED'
        g = pb.GenericResult
        terminal = {g.GENERIC_STATUS_SUCCESS, g.GENERIC_STATUS_FAILURE, g.GENERIC_STATUS_TERMINATED,
                    g.GENERIC_STATUS_TIMEOUT, g.GENERIC_STATUS_INIT_FAILURE, g.GENERIC_STATUS_INTERNAL_FAILURE,
                    g.GENERIC_STATUS_IDLE_TIMEOUT, g.GENERIC_STATUS_MEMORY_MANAGER_EVICTION,
                    g.GENERIC_STATUS_MEMORY_THRASHING_EVICTION, g.GENERIC_STATUS_KERNEL_OOM_KILL}
        for tid in sorted(self.tasks):
            info = await self.rpc('TaskGetInfo', pb.TaskGetInfoRequest(task_id=tid))
            self.observed['terminal_tasks'][tid] = self.convert(info, preserving_proto_field_name=True)
            if info.app_id != app_id or info.info.finished_at <= 0 or info.info.result.status not in terminal:
                return 'UNCONFIRMED'
        return 'STOPPED'

    async def billing(self):
        pb = self.pb; end = datetime.now(timezone.utc)
        q = pb.WorkspaceBillingReportRequest(resolution='h', app_ids=[self.app.app_id])
        q.start_timestamp.FromDatetime(self.started.replace(minute=0, second=0, microsecond=0))
        q.end_timestamp.FromDatetime(end)
        rows = [self.convert(x, preserving_proto_field_name=True) async for x in self.client._stub.WorkspaceBillingReport.unary_stream(q)]
        return dict(rows=rows, status='PENDING_CLOSED_HOUR_RECONCILIATION', invoice_settlement='UNVERIFIED',
                    note='Partial last intervals may be omitted. No zero-cost or final-cost conclusion from an empty report.')
