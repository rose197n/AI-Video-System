"""Offline regression for the public Windows controller and pinned Modal SDK."""
import inspect
import time
import unittest
from datetime import datetime, timezone
from importlib.metadata import version
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

import modal
from google.protobuf.json_format import MessageToDict
from modal._utils.async_utils import synchronizer
from modal.client import _Client
from modal.functions import FunctionCall
from modal_proto import api_pb2 as pb
from stage4 import backend, core as c


def public_volume(vid=c.VOLUME_ID, **options):
    metadata = pb.VolumeMetadata(name=c.VOLUME, version=pb.VOLUME_FS_VERSION_V2)
    volume = modal.Volume._new_hydrated(vid, NS(), metadata, skip_reload=True)
    return volume.with_mount_options(**options)


class Captured(Exception):
    """Terminate the local SDK loader at our fake transport boundary."""


class VolumeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if version('modal') != '1.7.0':
            raise AssertionError('Wrong SDK for the Stage 4 controller')
        cls.plan = c.make_plan()
        cls.storage = cls.plan['storage']

    def test_public_wrapper_without_private_field(self):
        handle = public_volume(read_only=True)
        self.assertIsInstance(handle, modal.Volume)
        self.assertFalse(hasattr(handle, '_mount_options'))
        proto = backend.checked_mount(handle, self.storage)
        decoded = pb.VolumeMount.FromString(proto.SerializeToString())
        self.assertEqual((decoded.volume_id, decoded.mount_path, decoded.read_only),
                         (c.VOLUME_ID, '/models', True))
        self.assertIsNone(backend.Backend().identity()['volume_read_only'])

    def test_wrong_volume_even_if_plan_agrees(self):
        with self.assertRaises(c.Blocked):
            backend.checked_mount(public_volume('vo-Wrong', read_only=True),
                                  dict(self.storage, volume_id='vo-Wrong'))

    def test_wrong_path_or_subtree(self):
        for path, sub in [('/other', None), ('/models', 'other')]:
            with self.subTest(path=path), self.assertRaises(c.Blocked):
                backend.checked_mount(public_volume(read_only=True, sub_path=sub),
                                      dict(self.storage, mount_path=path))

    def test_writable_or_default_mount(self):
        for options in [{}, {'read_only': False}]:
            with self.subTest(options=options), self.assertRaises(c.Blocked):
                backend.checked_mount(public_volume(**options), self.storage)

    def test_serialized_corruption_fails_closed(self):
        handle = public_volume(read_only=True)
        for key, bad in [('read_only', False), ('mount_path', '/wrong'), ('volume_id', 'vo-Wrong')]:
            proto = backend.checked_mount(handle, self.storage)
            setattr(proto, key, bad)
            with self.subTest(field=key), patch('modal.volume._volume_to_mount_proto',return_value=proto), self.assertRaises(c.Blocked):
                backend.checked_mount(handle, self.storage)

    def test_function_create_wire_request_without_transport(self):
        async def capture():
            public = public_volume(read_only=True)
            mount = backend.checked_mount(public, self.storage)
            app, fn, image = backend.define(modal, self.plan, 'offline', c.ROOT/'stage4', public)
            self.assertIsInstance(app, modal.App)
            self.assertIsInstance(image, modal.Image)
            self.assertIsInstance(fn, modal.Function)
            inner = synchronizer._translate_in(fn)
            self.assertIs(inner._spec_.volumes['/models'], synchronizer._translate_in(public))
            # Synthetic IDs and a transport that can only capture a request locally.
            stub = NS(FunctionCreate=AsyncMock(side_effect=Captured),
                      ImageFromId=AsyncMock(return_value=pb.ImageFromIdResponse(
                          image_id=c.IMAGE, metadata=pb.ImageMetadata(image_builder_version='2026.10'))))
            ctx = NS(app_id='ap-Offline', client=NS(_stub=stub))
            layers = []
            obj = synchronizer._translate_in(image)
            while obj._deps_():
                base, source = obj._deps_()
                source._hydrate('mo-Offline'+str(len(layers)), ctx.client, pb.MountHandleMetadata())
                layers.append(obj)
                obj = base
            self.assertEqual(len(layers), 5)
            await obj._load(obj, None, ctx, None)
            self.assertEqual(stub.ImageFromId.call_args.args[0].image_id, c.IMAGE)
            for layer in reversed(layers):
                await layer._load(layer, None, ctx, None)
            for idx, src in enumerate(inner._spec_.mounts):
                src._hydrate('mo-Local'+str(idx), ctx.client, pb.MountHandleMetadata())
            with self.assertRaises(Captured):
                await inner._load(inner, None, ctx, None)
            stub.FunctionCreate.assert_awaited_once()
            raw = stub.FunctionCreate.call_args.args[0].SerializeToString()
            f = pb.FunctionCreateRequest.FromString(raw).function
            self.assertEqual(list(f.volume_mounts), [mount])
            self.assertEqual(f.image_id, c.IMAGE)
            self.assertEqual((f.module_name, f.function_name), ('stage4.remote', 'prepare'))
            self.assertEqual((f.resources.gpu_config.gpu_type, f.resources.gpu_config.count), ('H200', 1))
            self.assertEqual((f.resources.milli_cpu, f.resources.memory_mb), (4000, 262144))
            self.assertEqual((f.timeout_secs, f.startup_timeout_secs), (900, 120))
            self.assertTrue(f.block_network and f.single_use_containers)
            self.assertEqual(f.autoscaler_settings.max_containers, 1)
            self.assertFalse(f.secret_ids)
            self.assertEqual(f.retry_policy.retries, 0)
            # Check the public signatures used downstream without entering the app.
            call = FunctionCall.from_id('fc-Offline')
            inspect.signature(modal.App.run.aio).bind(app, detach=False, environment_name='main')
            inspect.signature(modal.Function.spawn.aio).bind(fn, self.plan, 'offline', time.time()+870)
            inspect.signature(FunctionCall.get.aio).bind(call, timeout=10)
            inspect.signature(FunctionCall.cancel.aio).bind(call, terminate_containers=True)
            inspect.signature(modal.App.stop.aio).bind(app)
        with patch.object(_Client,'from_env',side_effect=AssertionError('No cloud access')):
            synchronizer.create_blocking(capture)()

    def test_terminal_task_and_usage_real_protobufs(self):
        async def inspect_results():
            b = backend.Backend()
            b.app = NS(app_id='ap-Offline')
            b.pb, b.convert = pb, MessageToDict
            b.started = datetime.now(timezone.utc)
            b.tasks.add('ta-Offline')
            responses = dict(AppGetLifecycle=pb.AppGetLifecycleResponse(lifecycle={'app_state':pb.APP_STATE_STOPPED}),
                TaskList=pb.TaskListResponse(), EnvironmentList=pb.EnvironmentListResponse(items=[{'name':'main'}]),
                AppFetchLogs=pb.AppFetchLogsResponse(), TaskGetInfo=pb.TaskGetInfoResponse(app_id=b.app.app_id,
                    info=dict(finished_at=1, gpu_type='H200', gpu_config=dict(gpu_type='H200', count=1),
                              result=dict(status=pb.GenericResult.GENERIC_STATUS_SUCCESS))))
            async def stream(q):
                self.assertEqual(list(q.app_ids), [b.app.app_id])
                yield pb.WorkspaceBillingReportItem(object_id=b.app.app_id, cost='0.01')
            b.client = NS(_stub=NS(**{k:AsyncMock(return_value=v) for k,v in responses.items()},
                                   WorkspaceBillingReport=NS(unary_stream=stream)))
            self.assertEqual(await b.status(), 'STOPPED')
            bill = await b.billing()
            self.assertEqual(bill['rows'][0]['object_id'], b.app.app_id)
            self.assertEqual(bill['invoice_settlement'], 'UNVERIFIED')
        synchronizer.create_blocking(inspect_results)()

    def test_old_approval_is_bound_to_failed_plan(self):
        previous = c.read(c.ROOT/'plans/load.approval.local.json')
        with self.assertRaisesRegex(c.Blocked, 'EXACT_PLAN_BUDGET_REQUIRED'):
            c.validate(self.plan, previous)
        with self.assertRaisesRegex(c.Blocked, 'FRESH_STAGE4_APPROVAL_REQUIRED'):
            c.validate(self.plan, c.template(self.plan))
