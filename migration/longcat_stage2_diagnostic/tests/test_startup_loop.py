"""Startup-loop regression only; real SDK boundaries, local transport, no cloud."""
import asyncio
from contextlib import asynccontextmanager
from copy import deepcopy
from datetime import datetime, timezone
import importlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as S
import unittest
from unittest.mock import AsyncMock, patch

from modal.client import _Client
from modal._utils.async_utils import synchronizer, TaskContext
from stage2 import core as c, backend as b, execution as ex


class LoopAffinity:
    """SDK client safety wrapper with a deterministic loop-affine fake transport.

    No real channel, credentials or RPC is created. Simulates a stalled response
    when a caller uses the transport on a non-owning loop; does not claim a live
    grpclib network reproduction.
    """
    def __init__(self): self.client=None; self.calls=[]; self.heartbeats=0
    async def open(self):
        self.owner=asyncio.get_running_loop();self.context=TaskContext(grace=0)
        await self.context.__aenter__()
        self.client=object.__new__(_Client)
        self.client._closed=False;self.client._cancellation_context=self.context
        self.client._cancellation_context_event_loop=self.owner
        return self.client
    async def rpc(self):
        async def transport():
            same=asyncio.get_running_loop() is self.owner;self.calls.append(same)
            if not same: await asyncio.Event().wait()
            return 'ap-SYNTHETIC'
        return await self.client._call_safely(transport(),'/modal.client.ModalClient/AppCreate')
    async def close(self): await self.context.__aexit__(None,None,None)


class BoundaryTests(unittest.TestCase):
    def test_old_boundary_reproduces_sdk_warning_and_startup_stall(self):
        fake=LoopAffinity()
        async def sdk_init():
            await fake.rpc();fake.heartbeats+=1
        managed=synchronizer.create_blocking(sdk_init)
        async def old_controller():
            await fake.open()
            try:
                with self.assertLogs('modal-client',level='WARNING') as logs:
                    with self.assertRaises(asyncio.TimeoutError):await asyncio.wait_for(managed.aio(),.05)
                self.assertTrue(any('outside of task context' in x for x in logs.output))
                self.assertEqual(fake.calls,[False]);self.assertEqual(fake.heartbeats,0)
            finally:await fake.close()
        asyncio.run(old_controller())
    def test_fixed_boundary_keeps_raw_client_app_and_heartbeat_on_owner(self):
        fake=LoopAffinity();owners=[]
        async def sdk_init():
            owners.append(asyncio.get_running_loop());return await fake.rpc()
        managed=synchronizer.create_blocking(sdk_init)
        async def controller():
            await fake.open()
            try:
                with self.assertNoLogs('modal-client',level='WARNING'):
                    self.assertEqual(await managed.aio(),'ap-SYNTHETIC')
                fake.heartbeats+=1
                self.assertIs(owners[0],fake.owner);self.assertEqual(fake.calls,[True])
            finally:await fake.close()
        synchronizer.create_blocking(controller)()
        self.assertEqual(fake.heartbeats,1)
    def test_actual_sdk_app_context_uses_same_loop_through_enter_heartbeat_exit(self):
        import modal
        from modal import runner
        events=[]
        async def controller():
            owner=asyncio.get_running_loop();fake_client=S()
            async def get_client():events.append(('client',asyncio.get_running_loop() is owner));return fake_client
            async def init(*args,**kwargs):
                self.assertIs(args[0],fake_client);events.append(('app_create',asyncio.get_running_loop() is owner))
                return S(app_id='ap-SYNTHETIC',app_page_url=None,app_logs_url=None,interactive=False)
            @asynccontextmanager
            async def set_app(client,running_app):
                events.append(('enter',asyncio.get_running_loop() is owner));yield
                events.append(('exit',asyncio.get_running_loop() is owner))
            async def heartbeat(*args):events.append(('heartbeat',asyncio.get_running_loop() is owner))
            app=modal.App('synthetic-startup-boundary')
            # Patch only network/hydration helpers; run the installed SDK's real
            # App.run.aio, TaskContext and synchronizer boundary.
            with patch.object(_Client,'from_env',side_effect=get_client),\
                 patch.object(runner,'_init_local_app_new',side_effect=init),\
                 patch.object(runner,'_create_all_objects',AsyncMock()),\
                 patch.object(runner,'_publish_app',AsyncMock()),\
                 patch.object(runner,'_heartbeat',side_effect=heartbeat),\
                 patch.object(runner,'_status_based_disconnect',AsyncMock()),\
                 patch.object(type(synchronizer._translate_in(app)),'_set_local_app',side_effect=set_app):
                async with app.run.aio(environment_name='main'):
                    events.append(('body',asyncio.get_running_loop() is owner));await asyncio.sleep(.02)
        synchronizer.create_blocking(controller)()
        self.assertTrue(events);self.assertTrue(all(same for _,same in events))
        self.assertTrue({'client','app_create','enter','heartbeat','body','exit'} <= {name for name,_ in events})
    def test_public_declarations_on_owner_loop_do_not_hydrate(self):
        import modal
        async def controller():
            with patch.object(_Client,'from_env',AsyncMock(side_effect=AssertionError('NO CLOUD'))):
                app,fn,image=b.define(modal,c.make_plan(),'synthetic-owner')
                self.assertIsNone(app.app_id)
        synchronizer.create_blocking(controller)()
    def test_wrong_loop_rejected_before_client_or_any_rpc(self):
        async def wrong():
            with patch.object(_Client,'from_env',AsyncMock()) as get:
                with self.assertRaisesRegex(c.Blocked,'SDK_OWNER_LOOP_REQUIRED'):
                    await b.Backend().start({},'synthetic',0)
                get.assert_not_called()
        asyncio.run(wrong())
    def test_stale_foreign_loop_client_rejected_before_rpc(self):
        async def controller():
            x=b.Backend();x.rpc=AsyncMock(side_effect=AssertionError('NO RPC'))
            with patch.object(_Client,'from_env',AsyncMock(return_value=S(_cancellation_context_event_loop=object()))):
                with self.assertRaisesRegex(c.Blocked,'SDK_CLIENT_LOOP_MISMATCH'):await x.start({},'synthetic',0)
                x.rpc.assert_not_called()
        synchronizer.create_blocking(controller)()
    def test_fixed_cli_invokes_controller_once_on_sdk_loop_after_gates(self):
        cli=importlib.import_module('stage2.__main__');seen=[]
        async def controller(plan,auth,receipt,backend):
            seen.append(synchronizer._is_inside_loop());return {'synthetic':True}
        def read(path):
            name=Path(path).name
            return {'kind':name}
        with patch.object(sys,'argv',['stage2','run','--execute','--approval','a','--recovery','r']),\
             patch.object(c,'read',side_effect=read),patch.object(c,'recovery_contract',return_value={'kind':'recovery.json'}),\
             patch.object(c,'make_plan',return_value={'kind':'stage2.json'}),patch.object(c,'validate_run') as gate,\
             patch.object(ex,'run',controller),patch.object(b,'Backend') as backend:
            self.assertEqual(cli.main(),dict(synthetic=True));gate.assert_called_once();backend.assert_called_once()
        self.assertEqual(seen,[True])
    def test_unapproved_cli_still_cannot_import_execution_backend(self):
        cli=importlib.import_module('stage2.__main__')
        with patch.object(sys,'argv',['stage2','run','--execute','--approval','plans/stage2.approval.template.json','--recovery','plans/recovery.json']),patch.object(b,'Backend') as backend:
            with self.assertRaises(c.Blocked):cli.main()
            backend.assert_not_called()
    def test_timeout_values_and_native_diagnostic_unchanged(self):
        plan=c.make_plan()
        original=c.read(c.ROOT/'evidence/stage2-startup-fix-20261215/before/plans/stage2.json')
        for field in ['profile','baseline','tolerance','diagnostic_sha256','runtime_fingerprint','image_id','source_mounts']:
            self.assertEqual(plan[field],original[field])
        self.assertNotEqual(plan['adapter_fingerprint'],original['adapter_fingerprint'])


class CleanupTests(unittest.TestCase):
    def test_native_controller_timeout_and_cleanup_on_sdk_loop(self):
        # Test the independent deadline/finally path only, not old configuration
        # suites. No real approval, output directory or client exists.
        events=[]
        class Fake:
            async def start(self,*a):events.append(('start',synchronizer._is_inside_loop()))
            async def work(self,*a):await asyncio.sleep(1)
            async def stop(self):events.append(('stop',synchronizer._is_inside_loop()))
            async def status(self):events.append(('status',synchronizer._is_inside_loop()));return 'STOPPED'
            async def billing(self):return dict(status='SYNTHETIC_PENDING')
            def identity(self):return dict(app_id='ap-SYNTHETIC')
        p=deepcopy(c.make_plan());p['profile'].update(deadline_s=.05,cleanup_s=.5,status_s=.5,billing_s=.5)
        with tempfile.TemporaryDirectory() as t,patch.object(ex,'ROOT',Path(t)),patch.object(c,'ROOT',Path(t)),\
             patch.object(ex,'validate_run'),patch.object(ex,'claim',return_value=('synthetic',datetime.now(timezone.utc).timestamp()+10)):
            result=synchronizer.create_blocking(ex.run)(p,{}, {},Fake())
        self.assertEqual(result['execution'],'TIMED_OUT');self.assertEqual(result['cleanup'],'CONFIRMED')
        self.assertEqual(events,[('start',True),('stop',True),('status',True)])


if __name__=='__main__':unittest.main()
