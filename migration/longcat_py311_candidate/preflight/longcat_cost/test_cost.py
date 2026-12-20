"""CPU synthetic verification. Never build, hydrate SDK objects or fetch weights."""
import asyncio
from copy import deepcopy
from decimal import Decimal as D
import hashlib
import io
import json
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch,AsyncMock

from preflight.step3c4 import core as locked
from preflight.longcat_cost import config
from preflight.longcat_cost.execution import run,owned
from preflight.longcat_cost.image import stage_context,define_image
from preflight.longcat_cost.remote import consume_claim,stream_models


def auth(p):
    return {**config.auth_template(p),'approved':True,'authorization_id':'SYNTHETIC',
            'operator_evidence':'SYNTHETIC ONLY'}


def seal(p):
    p['fingerprint']=config.fingerprint(p)
    return p


class ConfigurationTests(unittest.TestCase):
    def test_exact_function_rate_and_saving(self):
        self.assertEqual(config.rate()*3600,D('7.224192'))
        self.assertEqual(config.rate(kind='sandbox')*3600,D('11.704320'))
        self.assertEqual(config.rate()*2700,D('5.418144'))

    def test_economic_targets_are_runtime_conditions_not_benchmarks(self):
        row=config.economics()['scenarios'][1]
        self.assertEqual(row['runtime'],'UNMEASURED')
        self.assertLess(D(row['thresholds_s']['0.05']),D(25))
        self.assertLess(D(row['thresholds_s']['1.00']),D(499))

    def test_all_phase_bounds_fit_proposed_budgets(self):
        for phase in config.PROFILES:
            p=config.make_plan(phase)
            prof=p['profile']
            self.assertLess(config.rate(prof['gpu'],prof['cpu'],prof['ram'])*prof['timeout']+D('.10'),D(prof['budget']))

    def test_quality_baseline_preserved(self):
        p=config.make_plan()
        self.assertEqual(p['baseline'],locked.BASELINE)
        p['baseline']['steps']=4
        with self.assertRaisesRegex(config.Blocked,'QUALITY_OR_RESOURCE'):config.validate(seal(p))

    def test_gpu_or_ram_cannot_change_silently(self):
        p=config.make_plan()
        p['profile']['ram']=16
        with self.assertRaisesRegex(config.Blocked,'QUALITY_OR_RESOURCE'):config.validate(seal(p))

    def test_unapproved_authorization_rejected(self):
        p=config.make_plan()
        with self.assertRaisesRegex(config.Blocked,'EXPLICIT_AUTHORIZATION'):
            config.validate(p,config.auth_template(p))

    def test_insufficient_budget_or_wrong_scope_rejected(self):
        p=config.make_plan()
        a=auth(p);a['max_gross_usd']='0.99'
        with self.assertRaisesRegex(config.Blocked,'BUDGET_NOT_AUTHORIZED'):config.validate(p,a)
        a=auth(p);a['phase']='first'
        with self.assertRaisesRegex(config.Blocked,'AUTHORIZATION_MISMATCH'):config.validate(p,a)

    def test_missing_image_gate(self):
        with self.assertRaisesRegex(config.Blocked,'IMAGE_PROBE_REQUIRED'):
            config.validate(config.make_plan('first'))

    def test_real_receipt_and_missing_models_gate(self):
        p=config.make_plan('first')
        p['image_receipt']=dict(imports_passed=True,commercial_mdx_only=True,no_gpu_build=True,
                               modal_image_id='im-SYNTHETIC',**{k:p[k] for k in ['locked_bundle','cost_bundle','manifest_sha256','runtime_fingerprint']})
        with self.assertRaisesRegex(config.Blocked,'PREPARED_MODELS_REQUIRED'):config.validate(seal(p))

    def test_receipt_is_bound_to_source(self):
        p=config.make_plan('models')
        p['image_receipt']=dict(imports_passed=True,commercial_mdx_only=True,no_gpu_build=True,
                               modal_image_id='im-SYNTHETIC',locked_bundle='WRONG')
        with self.assertRaisesRegex(config.Blocked,'IMAGE_RECEIPT_MISMATCH'):config.validate(seal(p))

    def test_write_into_locked_project_rejected(self):
        for name in ['docs','library','preflight/step3c4']:
            with self.assertRaisesRegex(config.Blocked,'LOCKED_PATH'):
                owned(config.ROOT.parents[1]/name)

    def test_local_paths_excluded_effective_inputs_included(self):
        p=config.make_plan();p['assets']=[dict(path='C:/a',sha256='a'*64)]
        other=deepcopy(p);other['assets'][0]['path']='D:/b'
        self.assertEqual(config.fingerprint(p),config.fingerprint(other))
        other['operator']['dialogue']='Changed'
        self.assertNotEqual(config.fingerprint(p),config.fingerprint(other))


class ImageTests(unittest.TestCase):
    def test_installed_sdk_accepts_definitions_without_client_or_build(self):
        import modal
        from modal.client import _Client
        from preflight.longcat_cost.remote import generate_once
        with tempfile.TemporaryDirectory(prefix='cost-sdk-test-') as tmp, \
             patch.object(_Client,'from_env',new=AsyncMock(side_effect=AssertionError('NO CLIENT ALLOWED'))):
            stage_context(tmp)
            image=define_image(modal,tmp)
            self.assertIsNotNone(image)
            app=modal.App('synthetic-definition-only')
            fn=app.function(image=modal.Image.from_id('im-SYNTHETIC'),gpu='H200',
                cpu=(4,4),memory=(262144,262144),timeout=2700,retries=0,
                min_containers=0,max_containers=1,buffer_containers=0,
                single_use_containers=True,include_source=False,block_network=True)(generate_once)
            self.assertIsNotNone(fn)
            self.assertIsNone(app.app_id)

    def test_narrow_context_and_verified_bootstrap(self):
        with tempfile.TemporaryDirectory(prefix='cost-image-test-') as tmp:
            path=stage_context(tmp)
            text=path.read_text()
            self.assertIn('sha256sum -c -',text)
            self.assertNotIn('--checksum=',text)
            self.assertNotIn('pip install',text)
            self.assertNotIn('flash_attn',text)
            self.assertNotIn('GPU',text)
            spec=json.loads((config.ROOT/'locked-payload.json').read_text())
            self.assertEqual(len([p for p in Path(tmp).rglob('*') if p.is_file()]),len(spec['files'])+1)

    def test_cpu_image_builder_has_no_gpu_and_fixed_resources(self):
        calls=[]
        class Image:
            def add_local_file(self,*args,**kwargs):return self
            def run_function(self,*args,**kwargs):calls.append(kwargs);return self
        fake=SimpleNamespace(Image=SimpleNamespace(from_dockerfile=lambda *a,**kw: calls.append(kw) or Image()))
        define_image(fake,'synthetic-context')
        self.assertIsNone(calls[0]['gpu'])
        self.assertEqual(calls[1]['cpu'],2)
        self.assertEqual(calls[1]['memory'],8192)
        self.assertEqual(calls[1]['timeout'],1650)
        self.assertIsNone(calls[1]['gpu'])


class FirstPlanTests(unittest.TestCase):
    def setUp(self):
        from preflight.step3c4.tests.test_runtime import fixture
        self.temp=tempfile.TemporaryDirectory(prefix='cost-assets-test-');self.addCleanup(self.temp.cleanup)
        ref=fixture(Path(self.temp.name))
        p=self.p=config.make_plan('first')
        p.update(assets=ref['assets'],operator=ref['operator'],delivery=ref['delivery'],
                 acknowledge_platform_rescheduling=True)
        p['image_receipt']=dict(imports_passed=True,commercial_mdx_only=True,no_gpu_build=True,
               modal_image_id='im-SYNTHETIC',**{k:p[k] for k in ['locked_bundle','cost_bundle','manifest_sha256','runtime_fingerprint']})
        p['models_receipt']=dict(verified=True,manifest_sha256=p['manifest_sha256'],volume=p['storage']['models'])
        seal(p)
    def test_complete_synthetic_first_plan(self):config.validate(self.p,auth(self.p))
    def test_missing_asset_fails_locally(self):
        Path(self.p['assets'][0]['path']).unlink()
        with self.assertRaisesRegex(config.Blocked,'ASSET_MISSING'):config.validate(self.p,auth(self.p))
    def test_platform_rescheduling_requires_explicit_ack(self):
        self.p['acknowledge_platform_rescheduling']=False
        with self.assertRaisesRegex(config.Blocked,'RESCHEDULING_ACK'):config.validate(seal(self.p))


class Aio:
    def __init__(self,f):self.f=f
    async def aio(self,*a,**kw):return self.f(*a,**kw)


class BackendTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_adapter_declaration_and_stop_with_fake_sdk(self):
        import sys
        from preflight.longcat_cost.backend import Backend
        calls=[]
        hydrated=SimpleNamespace(hydrate=Aio(lambda: None))
        fn=SimpleNamespace(object_id='fu-SYNTHETIC',get_current_stats=Aio(lambda:
                            SimpleNamespace(num_total_runners=0,num_running_inputs=0)))
        class Context:
            async def __aenter__(self):calls.append('enter')
            async def __aexit__(self,*args):calls.append('exit')
        class App:
            def __init__(self,*args):
                self.app_id='ap-SYNTHETIC'
                self.run=SimpleNamespace(aio=lambda **kw:Context())
                self.stop=Aio(lambda:calls.append('stop'))
                self.info=Aio(lambda **kw:SimpleNamespace(lifecycle=SimpleNamespace(state='stopped')))
            def function(self,**kwargs):calls.append(kwargs);return lambda f:fn
        fake=SimpleNamespace(App=App,Image=SimpleNamespace(from_id=lambda x:hydrated),
                             Volume=SimpleNamespace(from_name=lambda *a,**kw:hydrated),
                             Dict=SimpleNamespace(from_name=lambda *a,**kw:hydrated))
        p=config.make_plan('first');p['image_receipt']={'modal_image_id':'im-SYNTHETIC'}
        b=Backend()
        with tempfile.TemporaryDirectory(prefix='cost-backend-test-') as tmp, patch.dict(sys.modules,{'modal':fake}), \
             patch('preflight.step3c4.modal_backend.ModalBackend._summary',new=AsyncMock(return_value={})), \
             patch.object(b,'_upload_inputs',new=AsyncMock()):
            await b.start(p,'f'*64,Path(tmp),time.time()+60)
            options=next(x for x in calls if isinstance(x,dict))
            self.assertEqual(options['gpu'],'H200')
            self.assertEqual(options['memory'],(262144,262144))
            self.assertEqual(options['cpu'],(4,4))
            self.assertEqual(options['retries'],0)
            self.assertTrue(options['single_use_containers'])
            self.assertEqual(options['min_containers'],0)
            self.assertEqual(options['max_containers'],1)
            self.assertEqual(options['buffer_containers'],0)
            self.assertTrue(options['block_network'])
            self.assertFalse(options['include_source'])
            await b.stop()
            self.assertEqual(await b.status(),'STOPPED')
            self.assertIn('stop',calls);self.assertIn('exit',calls)


class DictStub:
    def __init__(self):self.items={};self.lock=threading.Lock()
    def put(self,key,value,skip_if_exists=False):
        assert skip_if_exists is True
        with self.lock:
            if key in self.items:return False
            self.items[key]=value
            return True


class GuardTests(unittest.TestCase):
    def test_remote_duplicate_blocks_before_heavy_work(self):
        guard=DictStub()
        consume_claim(guard,'synthetic',time.time()+60)
        with self.assertRaisesRegex(ValueError,'ALREADY_CONSUMED'):
            consume_claim(guard,'synthetic',time.time()+60)

    def test_expired_request_does_not_consume_claim(self):
        guard=DictStub()
        with self.assertRaisesRegex(ValueError,'DEADLINE_EXPIRED'):
            consume_claim(guard,'synthetic',time.time()-1)
        self.assertFalse(guard.items)

    def test_concurrent_remote_claim_one_winner(self):
        from concurrent.futures import ThreadPoolExecutor
        guard=DictStub()
        def attempt(_):
            try:consume_claim(guard,'synthetic',time.time()+60);return 1
            except ValueError:return 0
        with ThreadPoolExecutor(4) as pool:self.assertEqual(sum(pool.map(attempt,range(8))),1)


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='cost-download-test-')
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.data=b'SYNTHETIC BYTES; NOT MODEL WEIGHTS'
        self.spec={'files':[dict(destination='A/synthetic.dat',bytes=len(self.data),
                    sha256=hashlib.sha256(self.data).hexdigest(),url='https://invalid.example/synthetic')]}
        self.calls=0
    def fetch(self,url):self.calls+=1;return io.BytesIO(self.data)
    def stream(self):return stream_models(self.root,self.spec,time.time()+60,self.fetch,margin=0)
    def test_reuse_without_redownload_or_binary_duplication(self):
        self.assertEqual(self.stream()['downloaded'],1)
        self.assertEqual(self.stream()['reused'],1)
        self.assertEqual(self.calls,1)
        self.assertEqual(len(list(self.root.rglob('*.dat'))),1)
    def test_corrupt_cache_rejected(self):
        self.stream();(self.root/'models/A/synthetic.dat').write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError,'CACHED_MODEL_CORRUPT'):self.stream()
    def test_bad_checksum_never_published(self):
        self.data=b'x'*len(self.data)
        with self.assertRaisesRegex(ValueError,'INTEGRITY_FAILED'):self.stream()
        self.assertFalse(list(self.root.rglob('*.dat')))
        self.assertFalse(list(self.root.rglob('.partial-*')))
    def test_oversize_rejected(self):
        self.data+=b'extra'
        with self.assertRaisesRegex(ValueError,'MODEL_TOO_LARGE'):self.stream()
    def test_network_failure_no_retry(self):
        def fail(url):self.calls+=1;raise OSError('synthetic')
        with self.assertRaises(OSError):stream_models(self.root,self.spec,time.time()+60,fail,margin=0)
        self.assertEqual(self.calls,1)
        self.assertFalse(list(self.root.rglob('.partial-*')))
    def test_traversal_rejected(self):
        self.spec['files'][0]['destination']='../escape'
        with self.assertRaises(config.Blocked):self.stream()
    def test_duplicate_content_layout_requires_explicit_handling(self):
        self.spec['files'].append({**self.spec['files'][0],'destination':'B/other.dat'})
        with self.assertRaisesRegex(ValueError,'DUPLICATE_MODEL_HASH'):self.stream()


class FakeBackend:
    def __init__(self,failure=None):self.calls=[];self.failure=failure
    async def start(self,*args):
        self.calls.append('start')
        if self.failure=='start':raise RuntimeError('SECRET_SENTINEL')
    async def work(self):
        self.calls.append('work')
        if self.failure=='timeout':await asyncio.sleep(10)
        if self.failure=='failure':raise RuntimeError('SECRET_SENTINEL')
        return {'synthetic':True}
    async def stop(self):
        self.calls.append('stop')
        if self.failure=='stop':raise RuntimeError('synthetic')
    async def status(self):return 'UNKNOWN' if self.failure=='stop' else 'STOPPED'
    def identity(self):return {'app_id':'ap-SYNTHETIC'}
    async def finish(self,*args):self.calls.append('finish')
    async def billing(self):return {'scope':'workspace','settled':False}


class ControllerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='cost-controller-test-')
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        profile={**config.PROFILES['image'],'timeout':.2,'deadline':.08,'command':.04}
        self.patch=patch.dict(config.PROFILES,{'image':profile});self.patch.start();self.addCleanup(self.patch.stop)
        self.p=config.make_plan();self.a=auth(self.p)
    async def execute(self,b):return await run(self.p,self.a,b,self.root/'state',self.root/'output')
    async def test_success_stops_before_export(self):
        b=FakeBackend();r=await self.execute(b)
        self.assertEqual(r['execution'],'COMPLETED');self.assertEqual(r['cleanup'],'CONFIRMED')
        self.assertLess(b.calls.index('stop'),b.calls.index('finish'))
        self.assertIsNone(r['actual_cost_usd'])
        self.assertEqual(r['production_approval'],'UNREVIEWED')
    async def test_independent_timeout_cleanup(self):
        b=FakeBackend('timeout');r=await self.execute(b)
        self.assertEqual(r['execution'],'TIMED_OUT');self.assertIn('stop',b.calls)
    async def test_failure_and_start_failure_cleanup(self):
        for failure in ['failure','start']:
            self.a['authorization_id']=failure
            b=FakeBackend(failure);r=await self.execute(b)
            self.assertEqual(r['execution'],'FAILED');self.assertIn('stop',b.calls)
            self.assertNotIn('finish',b.calls)
    async def test_unconfirmed_cleanup_blocks_export(self):
        b=FakeBackend('stop');r=await self.execute(b)
        self.assertEqual(r['cleanup'],'UNCONFIRMED');self.assertNotIn('finish',b.calls)
    async def test_duplicate_before_any_backend_call(self):
        await self.execute(FakeBackend());b=FakeBackend()
        with self.assertRaisesRegex(config.Blocked,'DUPLICATE_EXECUTION'):await self.execute(b)
        self.assertFalse(b.calls)
    async def test_unauthorized_before_any_backend_call(self):
        self.a['approved']=False;b=FakeBackend()
        with self.assertRaisesRegex(config.Blocked,'EXPLICIT_AUTHORIZATION'):await self.execute(b)
        self.assertFalse(b.calls)
    async def test_credential_exception_details_withheld(self):
        await self.execute(FakeBackend('failure'))
        for p in self.root.rglob('*.json'):self.assertNotIn('SECRET_SENTINEL',p.read_text())


class SourceTests(unittest.TestCase):
    def test_compile_all_new_modules_without_importing_inference(self):
        for p in config.ROOT.glob('*.py'):compile(p.read_bytes(),str(p),'exec')
    def test_locked_runtime_offline_audit_still_passes(self):
        from preflight.step3c4.audit import audit
        self.assertEqual(audit()['offline_audit'],'PASS')


if __name__=='__main__':unittest.main()
