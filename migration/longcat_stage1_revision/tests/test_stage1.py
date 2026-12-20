"""Stage 1 controls only. Synthetic approval/stubs; no cloud or GPU calls."""
import asyncio
from copy import deepcopy
from datetime import datetime,timezone,timedelta
import hashlib
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace as S
import unittest
from unittest.mock import patch,AsyncMock
import uuid

from preflight.longcat_cost import stage1_config as cfg
from preflight.longcat_cost import execution
from preflight.longcat_cost.backend import Backend,safe_id
from preflight.longcat_cost.guard import consume
from preflight.longcat_cost.install import run_bounded,install_runtime

REVISION=Path(__file__).resolve().parents[1]

def approval(plan):
    return dict(**{k:v for k,v in cfg.auth_template(plan).items() if k not in ['approved','authorization_id','operator_evidence','expires_at_utc','workspace','confirmed_image_builder','acknowledge_unsigned_wheel','acknowledge_nonabsolute_budget','acknowledge_replay_dict_creation']},
        approved=True,authorization_id='stage1-cpu-'+str(uuid.uuid4()),operator_evidence='SYNTHETIC CPU TEST ONLY',
        expires_at_utc=(datetime.now(timezone.utc)+timedelta(hours=1)).isoformat(),workspace='SYNTHETIC',confirmed_image_builder='2026.10',
        acknowledge_unsigned_wheel=True,acknowledge_nonabsolute_budget=True,acknowledge_replay_dict_creation=True)

class ConfigurationTests(unittest.TestCase):
    def setUp(self):self.p=cfg.make_plan();self.a=approval(self.p)
    def test_plan_stage_and_exact_cap(self):
        cfg.validate(self.p,self.a);self.assertIsNone(self.p['profile']['gpu']);self.assertEqual(self.p['profile']['budget'],'1.00')
        self.assertFalse(self.p['scope']['models']);self.assertFalse(self.p['scope']['generation'])
    def test_unapproved_rejected(self):
        with self.assertRaisesRegex(cfg.Blocked,'APPROVAL'):cfg.validate(self.p,cfg.auth_template(self.p))
    def test_only_image_phase(self):
        for phase in ['models','first','kernel_bf16','model_load']:
            p=deepcopy(self.p);p['phase']=phase;p['fingerprint']=cfg.fingerprint(p)
            with self.assertRaisesRegex(cfg.Blocked,'CPU_IMAGE_ONLY'):cfg.validate(p)
    def test_resource_or_scope_change_rejected_even_resealed(self):
        for section,key,value in [('profile','gpu','H200'),('profile','budget','2.00'),('scope','models',True),('controls','create_replay_dict',False)]:
            p=deepcopy(self.p);p[section][key]=value;p['fingerprint']=cfg.fingerprint(p)
            with self.assertRaisesRegex(cfg.Blocked,'CONFIG_OR_BUNDLE'):cfg.validate(p)
    def test_old_authorization_id_never_reused(self):
        self.a['authorization_id']='longcat-cpu-image-9399c40414d2451087a89f8e98382ee3'
        with self.assertRaisesRegex(cfg.Blocked,'NEW_STAGE1_UUID'):cfg.validate(self.p,self.a)
    def test_wrong_fingerprint_phase_or_revision_rejected(self):
        for key,value in [('fingerprint','0'*64),('phase','models'),('revision','old')]:
            a=deepcopy(self.a);a[key]=value
            with self.assertRaisesRegex(cfg.Blocked,'MISMATCH'):cfg.validate(self.p,a)
    def test_exact_one_dollar_one_attempt_required(self):
        for key,value in [('max_gross_usd','0.99'),('max_gross_usd','2.00'),('attempts',True),('attempts',2)]:
            a=deepcopy(self.a);a[key]=value
            with self.assertRaises(cfg.Blocked):cfg.validate(self.p,a)
    def test_expiry_workspace_builder_and_ack_required(self):
        for key,value in [('expires_at_utc',None),('expires_at_utc','2000-01-01T00:00:00Z'),('workspace',None),('confirmed_image_builder',None),('acknowledge_unsigned_wheel',False),('acknowledge_nonabsolute_budget',False),('acknowledge_replay_dict_creation',False)]:
            a=deepcopy(self.a);a[key]=value
            with self.assertRaises(cfg.Blocked):cfg.validate(self.p,a)
    def test_legacy_claim_filename_blocks_before_any_call(self):
        with tempfile.TemporaryDirectory() as t,patch.object(cfg,'PROJECT',Path(t)):
            ledger=Path(t)/'migration/old/state';ledger.mkdir(parents=True)
            key=hashlib.sha256(self.a['authorization_id'].encode()).hexdigest();(ledger/(key+'.claimed')).write_text('SYNTHETIC')
            with self.assertRaisesRegex(cfg.Blocked,'ALREADY_CONSUMED'):cfg.validate(self.p,self.a)
    def test_validated_runtime_and_model_files_identical(self):
        accepted=json.loads((REVISION/'evidence/accepted-fingerprints.json').read_text())
        self.assertEqual(self.p['runtime_fingerprint'],accepted['runtime_fingerprint'])
        self.assertEqual(self.p['locked_bundle'],accepted['locked_bundle'])
        self.assertEqual(self.p['manifest_sha256'],accepted['models_manifest_sha256'])
    def test_cli_unapproved_cannot_construct_backend(self):
        from preflight.longcat_cost.__main__ import main
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'p.json';a=Path(t)/'a.json';p.write_text(json.dumps(self.p));a.write_text(json.dumps(cfg.auth_template(self.p)))
            with patch.object(sys,'argv',['stage1','run','--execute','--plan',str(p),'--authorization',str(a)]),patch('preflight.longcat_cost.backend.Backend') as backend:
                with self.assertRaises(cfg.Blocked):main()
                backend.assert_not_called()
    def test_attempt_deadline_never_outlives_approval_after_local_delay(self):
        self.a['expires_at_utc']='2030-01-01T00:00:05Z'
        start=datetime(2030,1,1,tzinfo=timezone.utc).timestamp()
        self.assertEqual(execution.attempt_expiry(self.p,self.a,start),start+5)

class Claims:
    def __init__(self):self.data={};self.lock=threading.Lock()
    def put(self,key,value,skip_if_exists=False):
        assert skip_if_exists
        with self.lock:
            if key in self.data:return False
            self.data[key]=value;return True

class RemoteTests(unittest.TestCase):
    def test_one_atomic_remote_claim_wins(self):
        from concurrent.futures import ThreadPoolExecutor
        claims=Claims()
        def call(_):
            try:consume(claims,'synthetic',time.time()+60,'a'*64);return 1
            except ValueError:return 0
        with ThreadPoolExecutor(4) as pool:self.assertEqual(sum(pool.map(call,range(8))),1)
    def test_expiry_blocks_before_remote_claim(self):
        claims=Claims()
        with self.assertRaisesRegex(ValueError,'EXPIRED'):consume(claims,'synthetic',time.time()-1,'a'*64)
        self.assertFalse(claims.data)
    def test_replayed_installer_cannot_start_child(self):
        claims=Claims();consume(claims,'synthetic',time.time()+60,'a'*64)
        fake=S(Dict=S(from_name=lambda *a,**k:claims))
        with patch.dict(sys.modules,{'modal':fake}),patch('preflight.longcat_cost.install.run_bounded') as child:
            with self.assertRaisesRegex(ValueError,'ALREADY_CONSUMED'):
                install_runtime('synthetic','synthetic',time.time()+60,'a'*64,'b'*64,'main')
            child.assert_not_called()
    def test_ambiguous_guard_failure_no_retry_or_install(self):
        claims=S(put=lambda *a,**k:(_ for _ in ()).throw(RuntimeError('SYNTHETIC RPC FAILURE')))
        fake=S(Dict=S(from_name=lambda *a,**k:claims))
        with patch.dict(sys.modules,{'modal':fake}),patch('preflight.longcat_cost.install.run_bounded') as child:
            with self.assertRaises(RuntimeError):install_runtime('synthetic','key',time.time()+60,'a'*64,'b'*64,'main')
            child.assert_not_called()
    def test_actual_cpu_child_timeout_terminates(self):
        before=time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired):run_bounded([sys.executable,'-B','-c','import time;time.sleep(2)'],.05)
        self.assertLess(time.monotonic()-before,1.5)
    def test_actual_cpu_child_success(self):run_bounded([sys.executable,'-B','-c','pass'],1)

class Aio:
    def __init__(self,func):self.func=func
    async def aio(self,*a,**k):return self.func(*a,**k)

class IdentityTests(unittest.IsolatedAsyncioTestCase):
    async def test_unhydrated_ids_do_not_throw(self):
        class Unhydrated:
            @property
            def object_id(self):raise RuntimeError('UNHYDRATED')
        b=Backend('SYNTHETIC');b.fn=b.image=Unhydrated()
        self.assertIsNone(b.identity()['function_id']);self.assertIsNone(b.identity()['image_id'])
    def configured(self,builders=True,runners=0):
        b=Backend('SYNTHETIC');b.build_attempted=True
        info=S(lifecycle=S(state='stopped'),functions={},servers={})
        b.app=S(app_id='ap-SYNTHETIC',info=Aio(lambda **k:info))
        b.modal=S(Function=S(from_id=lambda fid:self.fail('unexpected function')))
        b.builders=[S(object_id='fu-SYNTHETIC',get_current_stats=Aio(lambda:S(num_total_runners=runners,num_running_inputs=0)))] if builders else []
        return b
    async def test_builder_stats_required_even_empty_app(self):
        b=self.configured(runners=1);self.assertEqual(await b.status(),'UNCONFIRMED')
        b=self.configured(builders=False);self.assertEqual(await b.status(),'UNCONFIRMED')
    async def test_known_stopped_builders_confirm(self):self.assertEqual(await self.configured().status(),'STOPPED')
    async def test_unknown_builder_id_fails_closed(self):
        b=self.configured();b.builders=[S()];self.assertEqual(await b.status(),'UNCONFIRMED')
    async def test_receipt_mismatch_not_published(self):
        b=Backend('SYNTHETIC');b.plan=cfg.make_plan();b.key='synthetic';b.image=S(object_id='im-SYNTHETIC')
        b.value=dict(imports_passed=True,commercial_mdx_only=True,no_gpu_build=True,runtime_fingerprint='WRONG')
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaisesRegex(cfg.Blocked,'RECEIPT_MISMATCH'):await b.finish(Path(t))
            self.assertFalse((Path(t)/'image-ready.json').exists())
    async def test_sdk_actual_definition_has_one_cpu_builder_no_client(self):
        import modal
        from modal.client import _Client
        from preflight.longcat_cost.image import stage_context,define_image,builder_functions
        with tempfile.TemporaryDirectory() as t,patch.object(_Client,'from_env',new=AsyncMock(side_effect=AssertionError('NO CLOUD'))):
            stage_context(t);image=define_image(modal,t,cfg.make_plan(),'SYNTHETIC',time.time()+60)
            self.assertEqual(len(builder_functions(image)),1)
            self.assertIsNone(safe_id(image))
        self.assertIn('kwargs',inspect.signature(modal.Image.run_function).parameters)
    async def test_stage1_backend_defines_only_cpu_probe_and_control_dict(self):
        calls=[]
        class Context:
            async def __aenter__(self):calls.append('entered')
            async def __aexit__(self,*a):calls.append('exited')
        class App:
            def __init__(self,name):self.app_id='ap-SYNTHETIC';calls.append(name);self.run=S(aio=lambda **k:Context())
            def function(self,**kwargs):calls.append(kwargs);return lambda f:S(object_id='fu-PROBE')
        guard=S(hydrate=Aio(lambda:None))
        fake=S(App=App,Dict=S(from_name=lambda name,**kw:calls.append((name,kw)) or guard))
        b=Backend('SYNTHETIC');image=S();builder=S()
        with tempfile.TemporaryDirectory() as t,patch.dict(sys.modules,{'modal':fake}),\
             patch.object(b,'_snapshot',return_value={'workspace':'SYNTHETIC'}),\
             patch('preflight.longcat_cost.image.stage_context'),patch('preflight.longcat_cost.image.define_image',return_value=image),\
             patch('preflight.longcat_cost.image.builder_functions',return_value=[builder]):
            await b.start(cfg.make_plan(),'SYNTHETIC',Path(t),time.time()+60)
            options=next(x for x in calls if isinstance(x,dict))
            self.assertIsNone(options['gpu']);self.assertEqual(options['cpu'],(.125,.125));self.assertEqual(options['memory'],(128,128))
            self.assertEqual(options['retries'],0);self.assertEqual(options['max_containers'],1);self.assertEqual(options['min_containers'],0)
            self.assertTrue(any(isinstance(x,tuple) and x[1].get('create_if_missing') is True for x in calls))
            b.temporary.cleanup()
    async def test_ready_receipt_requires_and_preserves_real_runtime_fields(self):
        b=Backend('SYNTHETIC');b.plan=cfg.make_plan();b.key='synthetic';b.image=S(object_id='im-SYNTHETIC')
        b.value=dict(imports_passed=True,commercial_mdx_only=True,no_gpu_build=True,
            runtime_fingerprint=b.plan['runtime_fingerprint'],stage1_adapter_fingerprint=b.plan['cost_bundle'],stage1_claim_key=b.key,
            python='3.11.18',modal_sdk='1.7.0',flash_wheel_sha256=b.plan['artifact_policy']['flash_wheel_sha256'])
        with tempfile.TemporaryDirectory() as t:
            await b.finish(Path(t));value=json.loads((Path(t)/'image-ready.json').read_text())
            self.assertEqual(value['stage'],'CPU_IMAGE_ONLY');self.assertEqual(value['modal_image_id'],'im-SYNTHETIC')
            self.assertEqual(value['production_approval'],'UNREVIEWED')

class FakeBackend:
    def __init__(self,failure=None):self.calls=[];self.failure=failure
    async def start(self,*a):
        self.calls.append('start')
        if self.failure=='start':raise RuntimeError('SECRET_SENTINEL')
    async def work(self):
        self.calls.append('work')
        if self.failure=='timeout':await asyncio.sleep(.5)
        if self.failure=='failure':raise RuntimeError('SECRET_SENTINEL')
        return {'synthetic':True}
    async def stop(self):
        self.calls.append('stop')
        if self.failure=='stop':raise RuntimeError('synthetic')
    async def status(self):return 'UNKNOWN' if self.failure=='stop' else 'STOPPED'
    def identity(self):return dict(app_id='ap-SYNTHETIC')
    async def finish(self,*a):self.calls.append('finish')
    async def billing(self):return dict(scope='workspace',settled=False)

class ControllerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.p=cfg.make_plan();self.a=approval(self.p)
        self.patch=patch.object(execution,'ROOT',self.root/'adapter');self.patch.start();self.addCleanup(self.patch.stop)
    async def run_one(self,backend):
        return await execution.run(self.p,self.a,backend,execution.ROOT/'state',execution.ROOT/'outputs')
    async def test_success_terminates_before_receipt(self):
        b=FakeBackend();r=await self.run_one(b)
        self.assertEqual(r['cleanup'],'CONFIRMED');self.assertLess(b.calls.index('stop'),b.calls.index('finish'))
        self.assertIsNone(r['actual_cost_usd']);self.assertEqual(r['billing'],'PENDING_RECONCILIATION')
    async def test_failure_and_partial_start_cleanup(self):
        for failure in ['start','failure']:
            self.a=approval(self.p);b=FakeBackend(failure);r=await self.run_one(b)
            self.assertEqual(r['execution'],'FAILED');self.assertIn('stop',b.calls);self.assertNotIn('finish',b.calls)
    async def test_independent_timer_cleanup(self):
        real=threading.Timer
        with patch.object(execution.threading,'Timer',side_effect=lambda seconds,callback:real(.04,callback)):
            b=FakeBackend('timeout');r=await self.run_one(b)
        self.assertEqual(r['execution'],'TIMED_OUT');self.assertIn('stop',b.calls)
    async def test_late_result_cannot_win_timer_delivery_race(self):
        class Late(FakeBackend):
            late=False
            async def work(self):self.late=True;return {'synthetic':True}
        b=Late();real=time.time
        with patch.object(execution.time,'time',side_effect=lambda:real()+(3000 if b.late else 0)):
            r=await self.run_one(b)
        self.assertEqual(r['execution'],'TIMED_OUT');self.assertNotIn('finish',b.calls)
    async def test_unconfirmed_cleanup_no_ready_receipt(self):
        b=FakeBackend('stop');r=await self.run_one(b)
        self.assertEqual(r['cleanup'],'UNCONFIRMED');self.assertNotIn('finish',b.calls)
    async def test_duplicate_execution_before_backend(self):
        await self.run_one(FakeBackend());b=FakeBackend()
        with self.assertRaises(cfg.Blocked):await self.run_one(b)
        self.assertFalse(b.calls)
    async def test_unapproved_before_backend(self):
        self.a['approved']=False;b=FakeBackend()
        with self.assertRaises(cfg.Blocked):await self.run_one(b)
        self.assertFalse(b.calls)
    async def test_paths_cannot_target_active_or_accepted_tree(self):
        for target in [self.root/'elsewhere',REVISION.parent/'longcat_py311_candidate']:
            with self.assertRaisesRegex(cfg.Blocked,'OWNED_PATH'):execution.owned(target)
    async def test_exception_credentials_not_written(self):
        await self.run_one(FakeBackend('failure'))
        self.assertTrue(all('SECRET_SENTINEL' not in p.read_text() for p in self.root.rglob('*.json')))

if __name__=='__main__':unittest.main()
