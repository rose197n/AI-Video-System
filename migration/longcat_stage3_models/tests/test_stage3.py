"""Stage 3 changes only. Tiny injected synthetic fixtures; no network/model binaries."""
import asyncio
from copy import deepcopy
from datetime import datetime,timedelta,timezone
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace as S
import unittest
from unittest.mock import AsyncMock,patch
import uuid

from stage3 import core as c,streaming as st,execution as ex,backend as b,remote


def auth(plan):
    a=c.template(plan);a.update(approved=True,authorization_id='longcat-stage3-'+str(uuid.uuid4()),
        operator_evidence='SYNTHETIC LOCAL TEST ONLY',expires_at_utc=(datetime.now(timezone.utc)+timedelta(hours=1)).isoformat(),
        storage_review_due_at_utc=(datetime.now(timezone.utc)+timedelta(hours=48)).isoformat(),
        confirmed_available_credits_usd='2.00',confirmed_paid_spend_limit_usd='0.00',account_evidence='SYNTHETIC',
        confirmed_pricing=plan['pricing'],pricing_evidence='SYNTHETIC')
    for k in a:
        if k.startswith('acknowledge_'):a[k]=True
    return a


def result(plan,key):
    m=c.read(c.PROJECT/c.MANIFEST)
    return dict(schema='longcat.stage3.models-result.v1',plan_fingerprint=plan['fingerprint'],claim_key=key,
        image_id=plan['image_id'],manifest_sha256=plan['manifest_sha256'],task_id='ta-SYNTHETIC',volume_id='vo-SYNTHETIC',commit_confirmed=True,
        verification=dict(verified=True,files=40,bytes=plan['bytes'],manifest_fingerprint=c.fp(m),
            entries=[{k:f[k] for k in ['destination','sha256','bytes']} for f in m['files']]))


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.p=c.make_plan()
        for key in ['stage2_billing','stage3_failed_billing','stage3_corrected_failed_billing','stage3_mount_fix_failed_billing','stage3_readback_failed_billing']:
            self.p[key]=dict(status='PROVIDER_REPORTED_CLOSED_HOUR',sha256='SYNTHETIC')
    def test_exact_original_manifest_and_quality(self):
        p=c.make_plan();self.assertEqual(p['files'],40);self.assertEqual(p['bytes'],63163395226)
        self.assertEqual(p['baseline'],c.read(c.PROJECT/c.S2/'plan.json')['baseline']);self.assertIsNone(p['profile']['gpu'])
        self.assertFalse(p['scope']['model_loading']);self.assertEqual(len(c.read(c.PROJECT/c.MANIFEST)['files']),40)
    def test_stage2_pass_and_termination_inputs_required(self):
        original=c.read
        def fake(path):
            d=original(path)
            if Path(path)==c.PROJECT/c.S2/'result.json':d['cleanup']='UNCONFIRMED'
            return d
        with patch.object(c,'read',side_effect=fake),self.assertRaises(c.Blocked):c.verify_inputs()
    def test_missing_approval_blocks(self):
        with patch.object(c,'make_plan',return_value=self.p),self.assertRaises(c.Blocked):c.validate(self.p,c.template(self.p))
    def test_open_billing_blocks_even_synthetic_approval(self):
        self.p['stage2_billing']['status']='PENDING_AFTER_18_UTC'
        with patch.object(c,'make_plan',return_value=self.p),self.assertRaisesRegex(c.Blocked,'BILLING_PENDING'):c.validate(self.p,auth(self.p))
    def test_scope_budget_expiry_storage_and_ack_checks(self):
        for key,value in [('authorization_id','longcat-stage2-'+str(uuid.uuid4())),('max_gross_usd','.25'),('attempts',2),
                          ('acknowledge_existing_volume_reuse',False),('acknowledge_storage_until_deleted',False),
                          ('confirmed_available_credits_usd','NaN'),('expires_at_utc',None),('storage_review_due_at_utc',None)]:
            a=auth(self.p);a[key]=value
            with patch.object(c,'make_plan',return_value=self.p),self.assertRaises(c.Blocked):c.validate(self.p,a)
    def test_modified_manifest_or_baseline_rejected(self):
        p=c.make_plan();p['baseline']['steps']=4
        with self.assertRaises(c.Blocked):c.validate(p)
    def test_local_duplicate_claim_rejected(self):
        with tempfile.TemporaryDirectory() as t,patch.object(c,'ROOT',Path(t)),patch.object(c,'PROJECT',Path(t)),patch.object(c,'make_plan',return_value=self.p):
            a=auth(self.p);c.claim(self.p,a)
            with self.assertRaises(c.Blocked):c.claim(self.p,a)
    def test_parent_result_requires_all_original_files_and_commit(self):
        p=c.make_plan();v=result(p,'synthetic');ex.validate_result(v,p,'synthetic')
        for field,value in [('commit_confirmed',False),('manifest_sha256','bad')]:
            bad=deepcopy(v);bad[field]=value
            with self.assertRaises(c.Blocked):ex.validate_result(bad,p,'synthetic')
        v['verification']['entries'].pop()
        with self.assertRaises(c.Blocked):ex.validate_result(v,p,'synthetic')
    def test_cli_unapproved_cannot_construct_backend(self):
        from stage3.__main__ import main
        with patch.object(sys,'argv',['stage3','run','--execute','--approval',str(c.ROOT/'plans/models.approval.template.json')]),patch('stage3.backend.Backend') as backend:
            with self.assertRaises(c.Blocked):main()
            backend.assert_not_called()


class StreamingTests(unittest.TestCase):
    def setUp(self):
        self.content=[b'SYNTHETIC MODEL A',b'SYNTHETIC MODEL B'];self.calls=[]
        self.m=dict(files=[dict(destination='synthetic/'+str(i),bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),url=str(i)) for i,data in enumerate(self.content)])
    def fetch(self,url):self.calls.append(url);return io.BytesIO(self.content[int(url)])
    def run_stream(self,root,**kwargs):return st.stream_models(Path(root),self.m,time.time()+10,fetch=self.fetch,margin=0,**kwargs)
    def test_stream_then_reuse_without_duplicate_binaries(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(self.run_stream(t),dict(downloaded=2,reused=0));self.assertEqual(self.run_stream(t),dict(downloaded=0,reused=2))
            self.assertEqual(self.calls,['0','1']);self.assertEqual(len(list((Path(t)/'models').rglob('*'))),3)
    def test_corrupt_cache_rejected_without_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            self.run_stream(t);p=Path(t)/'models/synthetic/0';p.write_bytes(b'CORRUPT')
            with self.assertRaises(ValueError):self.run_stream(t)
            self.assertEqual(p.read_bytes(),b'CORRUPT');self.assertEqual(len(self.calls),2)
    def test_bad_hash_rejected_partial_removed(self):
        self.m['files'][0]['sha256']='0'*64
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):self.run_stream(t)
            self.assertEqual(len(self.calls),1);self.assertFalse(list((Path(t)/'models/synthetic').iterdir()))
    def test_bad_size_rejected(self):
        self.m['files'][0]['bytes']=1
        with tempfile.TemporaryDirectory() as t,self.assertRaises(ValueError):self.run_stream(t)
        self.assertEqual(len(self.calls),1)
    def test_network_failure_has_no_retry(self):
        fetch=unittest.mock.Mock(side_effect=OSError('SYNTHETIC'))
        with tempfile.TemporaryDirectory() as t,self.assertRaises(OSError):st.stream_models(Path(t),self.m,time.time()+10,fetch=fetch,margin=0)
        self.assertEqual(fetch.call_count,1)
    def test_no_disk_no_fetch(self):
        with tempfile.TemporaryDirectory() as t,patch.object(st.shutil,'disk_usage',return_value=S(free=0)),self.assertRaises(ValueError):self.run_stream(t)
        self.assertFalse(self.calls)
    def test_expiry_no_fetch(self):
        with tempfile.TemporaryDirectory() as t,self.assertRaises(ValueError):st.stream_models(Path(t),self.m,time.time()-1,fetch=self.fetch,margin=0)
        self.assertFalse(self.calls)
    def test_path_escape_rejected(self):
        self.m['files'][0]['destination']='../escape'
        with tempfile.TemporaryDirectory() as t,self.assertRaises(Exception):self.run_stream(t)
        self.assertFalse(self.calls)
    def test_duplicate_hash_rejected_before_network(self):
        self.m['files'][1]['sha256']=self.m['files'][0]['sha256']
        with tempfile.TemporaryDirectory() as t,self.assertRaises(ValueError):self.run_stream(t)
        self.assertFalse(self.calls)
    def test_symlink_target_rejected(self):
        if sys.platform=='win32':self.skipTest('POSIX case runs in Linux')
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/'models').mkdir();(root/'outside').mkdir();(root/'models/synthetic').symlink_to(root/'outside',target_is_directory=True)
            with self.assertRaises(ValueError):self.run_stream(t)
        self.assertFalse(self.calls)
    def test_trusted_mount_root_symlink_allowed(self):
        if sys.platform=='win32':self.skipTest('POSIX case runs in Linux')
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);real=root/'volume';real.mkdir();mounted=root/'models-mount'
            mounted.symlink_to(real,target_is_directory=True)
            self.assertEqual(self.run_stream(mounted),dict(downloaded=2,reused=0))
            self.assertEqual((real/'models/synthetic/0').read_bytes(),self.content[0])
    def test_symlink_below_trusted_mount_root_rejected(self):
        if sys.platform=='win32':self.skipTest('POSIX case runs in Linux')
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);real=root/'volume';real.mkdir();outside=root/'outside';outside.mkdir()
            mounted=root/'models-mount';mounted.symlink_to(real,target_is_directory=True)
            (real/'models').mkdir();(real/'models/synthetic').symlink_to(outside,target_is_directory=True)
            with self.assertRaisesRegex(ValueError,'SYMLINK_REJECTED'):self.run_stream(mounted)
        self.assertFalse(self.calls)


class BackendTests(unittest.TestCase):
    def test_only_cpu_existing_image_one_volume_no_build(self):
        plan=c.make_plan();options={};mounts=[];image=S();image.add_local_file=lambda *a,**kw:(mounts.append((a,kw)) or image)
        def function(**kw):options.update(kw);return lambda fn:fn
        modal=S(Image=S(from_id=lambda iid:(self.assertEqual(iid,c.prior.IMAGE) or image)),App=lambda name:S(function=function))
        b.define(modal,plan,'synthetic',c.ROOT/'stage3','SYNTHETIC VOLUME')
        self.assertIsNone(options['gpu']);self.assertEqual(options['cpu'],(2,2));self.assertEqual(options['memory'],(4096,4096))
        self.assertEqual(options['retries'],0);self.assertEqual(options['volumes'],{'/models':'SYNTHETIC VOLUME'})
        self.assertFalse(options['block_network']);self.assertTrue(all(kw=={'copy':False} for _,kw in mounts))
    def test_real_sdk_declaration_is_inert(self):
        import modal
        from modal.client import _Client
        with patch.object(_Client,'from_env',AsyncMock(side_effect=AssertionError('NO CLOUD'))):
            volume=modal.Volume.from_name('synthetic-stage3-volume',create_if_missing=False,version=2)
            app,fn,image=b.define(modal,c.make_plan(),'synthetic',c.ROOT/'stage3',volume)
            self.assertIsNone(app.app_id)
    def test_reuses_verified_backend_methods(self):
        from stage2.backend import Backend as Previous
        for name in ['rpc','work','stop','billing']:self.assertIs(getattr(b.Backend,name),getattr(Previous,name))


class ReadbackTests(unittest.TestCase):
    def test_worker_readback_catches_unpersisted_or_modified_file(self):
        from stage3 import worker
        data=b'SYNTHETIC SMALL FIXTURE';entry=dict(repo='SYNTHETIC/fixture',revision='0'*40,path='x',destination='fixture/x',
            bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),url='https://huggingface.co/SYNTHETIC/fixture/resolve/'+'0'*40+'/x')
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);manifest=root/'manifest.json';manifest.write_text(json.dumps(dict(schema='SYNTHETIC',files=[entry])))
            def fake(*args,**kwargs):
                dest=root/'models/fixture/x';dest.parent.mkdir(parents=True);dest.write_bytes(b'CORRUPT');return dict(downloaded=1,reused=0)
            with patch.object(worker,'stream_models',side_effect=fake),self.assertRaises(Exception):worker.download(root,manifest,time.time()+20)
    def test_worker_cache_reuse_and_compat_verifier_allow_trusted_mount_root_symlink(self):
        if sys.platform=='win32':self.skipTest('POSIX case runs in Linux')
        from stage3 import worker
        data=b'SYNTHETIC CACHED MODEL';entry=dict(repo='SYNTHETIC/fixture',revision='0'*40,path='x',destination='fixture/x',
            bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),url='https://huggingface.co/SYNTHETIC/fixture/resolve/'+'0'*40+'/x')
        with tempfile.TemporaryDirectory() as t:
            base=Path(t);real=base/'volume';real.mkdir();mounted=base/'models-mount'
            mounted.symlink_to(real,target_is_directory=True)
            dest=real/'models/fixture/x';dest.parent.mkdir(parents=True);dest.write_bytes(data)
            manifest=base/'manifest.json';manifest.write_text(json.dumps(dict(schema='SYNTHETIC',files=[entry])))
            calls=[]
            def fetch(url):calls.append(url);raise AssertionError('CACHE_REUSE_MUST_NOT_FETCH')
            got=worker.download(mounted,manifest,time.time()+20,fetch=fetch,check_free_space=False)
            self.assertEqual(got['downloaded'],0);self.assertEqual(got['reused'],1)
            self.assertTrue(got['verified']);self.assertEqual(got['files'],1);self.assertEqual(calls,[])
    def test_compat_verifier_rejects_below_root_symlinks_and_path_escape(self):
        if sys.platform=='win32':self.skipTest('POSIX case runs in Linux')
        from stage3 import verifier
        from preflight.step3c4.core import Blocked as PreflightBlocked
        data=b'SYNTHETIC READBACK';spec=dict(files=[dict(destination='fixture/x',bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest())])
        with tempfile.TemporaryDirectory() as t:
            base=Path(t);real=base/'volume';real.mkdir();mounted=base/'mount'
            mounted.symlink_to(real,target_is_directory=True)
            dest=real/'models/fixture/x';dest.parent.mkdir(parents=True);dest.write_bytes(data)
            self.assertTrue(verifier.verify(mounted,spec)['verified'])
            outside=base/'outside';outside.mkdir();(outside/'x').write_bytes(data)
            dest.unlink();dest.symlink_to(outside/'x')
            with self.assertRaisesRegex(PreflightBlocked,'SYMLINK_IN_MODEL_STORE'):verifier.verify(mounted,spec)
            dest.unlink();dest.parent.rmdir()
            (real/'models/fixture').symlink_to(outside,target_is_directory=True)
            with self.assertRaisesRegex(PreflightBlocked,'SYMLINK_IN_MODEL_STORE'):verifier.verify(mounted,spec)
            bad=dict(files=[dict(spec['files'][0],destination='../escape')])
            with self.assertRaisesRegex(PreflightBlocked,'UNSAFE_PATH'):verifier.verify(mounted,bad)
    def test_parent_does_not_publish_ready_when_cleanup_unknown(self):
        self.exercise('UNKNOWN')
    def test_parent_publishes_only_after_full_verification_and_cleanup(self):
        self.exercise('STOPPED')
    def exercise(self,status):
        plan=c.make_plan()
        class Fake:
            async def start(self,*a):pass
            async def work(self,p,key,*a):return result(p,key)
            async def stop(self):pass
            async def status(self):return status
            async def billing(self):return {}
            def identity(self):return dict(app_id='ap-SYNTHETIC')
        with tempfile.TemporaryDirectory() as t,patch.object(c,'ROOT',Path(t)),patch.object(c,'validate'),patch.object(c,'claim',return_value=('synthetic',time.time()+3000)):
            value=asyncio.run(ex.run(plan,{'fixture':'SYNTHETIC'},Fake()))
            self.assertEqual(bool(list(Path(t).rglob('models-ready.json'))),status=='STOPPED')
            self.assertEqual(value['progression'],'BLOCKED')


class RemoteTests(unittest.IsolatedAsyncioTestCase):
    async def test_remote_duplicate_stops_before_child(self):
        from modal.client import _Client
        stub=S(DictGetOrCreate=AsyncMock(return_value=S(dict_id='di-SYNTHETIC')),DictUpdate=AsyncMock(return_value=S(created=False)))
        with patch.object(_Client,'from_env',AsyncMock(return_value=S(_stub=stub))),patch.object(remote,'bounded') as child:
            with self.assertRaisesRegex(ValueError,'CLAIM_REJECTED'):await remote.prepare(c.make_plan(),'synthetic',time.time()+100)
            child.assert_not_called();self.assertEqual(stub.DictUpdate.call_args.kwargs,dict(retry=None,timeout=30))
    async def test_cleanup_requires_cpu_task(self):
        from stage2.backend import Backend as Previous
        x=b.Backend();x.observed={'terminal_tasks':{'ta-SYNTHETIC':{'info':{'gpu_type':'H200','gpu_config':{'count':1}}}}}
        with patch.object(Previous,'status',AsyncMock(return_value='STOPPED')):self.assertEqual(await x.status(),'UNCONFIRMED')
    async def test_failed_download_attempt_cleans_and_no_ready_receipt(self):
        plan=c.make_plan();plan['profile']=dict(plan['profile'],deadline_s=.03,cleanup_s=.5,status_s=.5,billing_s=.5)
        calls=[]
        class Fake:
            async def start(self,*a):calls.append('start')
            async def work(self,*a):await asyncio.sleep(1)
            async def stop(self):calls.append('stop')
            async def status(self):return 'STOPPED'
            async def billing(self):return {}
            def identity(self):return {'app_id':'ap-SYNTHETIC'}
        with tempfile.TemporaryDirectory() as t,patch.object(c,'ROOT',Path(t)),patch.object(c,'validate'),patch.object(c,'claim',return_value=('synthetic',time.time()+10)):
            value=await ex.run(plan,{'synthetic':True},Fake())
            self.assertFalse(list(Path(t).rglob('models-ready.json')))
        self.assertEqual(value['execution'],'TIMED_OUT');self.assertEqual(calls,['start','stop']);self.assertEqual(value['cleanup'],'CONFIRMED')
    async def test_remote_accepts_only_existing_volume_metadata_before_child(self):
        from modal.client import _Client
        plan=c.make_plan();raw=(c.PROJECT/c.MANIFEST).read_bytes()
        stub=S(DictGetOrCreate=AsyncMock(return_value=S(dict_id='di-SYNTHETIC')),DictUpdate=AsyncMock(return_value=S(created=True)),
            VolumeGetById=AsyncMock(return_value=S(volume_id='vo-WRONG',metadata=S(name=plan['storage']['volume'],version=2))),
            VolumeCommit=AsyncMock())
        real=Path
        with tempfile.TemporaryDirectory() as t:
            def path(s):
                if s=='/dev/nvidia0':return S(exists=lambda:False)
                if s=='/opt/step3c4/models.json':return S(read_bytes=lambda:raw)
                if s=='/models/receipts':return real(t)
                raise AssertionError('UNEXPECTED PATH')
            with patch.object(_Client,'_client_from_env',None),patch.object(_Client,'from_env',AsyncMock(return_value=S(_stub=stub))),\
                 patch.object(remote,'Path',side_effect=path),patch.object(remote,'bounded') as child:
                with self.assertRaisesRegex(ValueError,'EXISTING_MODEL_VOLUME_REQUIRED'):
                    await remote.prepare(plan,'synthetic',time.time()+100)
            child.assert_not_called();stub.VolumeCommit.assert_not_called()
            self.assertEqual(stub.VolumeGetById.await_count,1)
            self.assertEqual(stub.VolumeGetById.call_args.kwargs,dict(retry=None,timeout=30))


class StartupTests(unittest.TestCase):
    def exercise(self,ambiguous):
        from modal.client import _Client
        from modal._utils.async_utils import synchronizer
        from modal_proto import api_pb2 as pb
        plan=c.make_plan();seen=[];requests=[]
        async def on_owner():
            responses=dict(WorkspaceNameLookup=S(username='nitish-70583'),EnvironmentList=S(items=[S(name='main',current_concurrent_gpus=0,current_concurrent_tasks=0)]),
                ImageFromId=S(image_id=c.prior.IMAGE,metadata=S(image_builder_version='2026.10',python_version_info='Python 3.11.18 (SYNTHETIC)')),
                DictGetOrCreate=S(dict_id='di-SYNTHETIC'),DictUpdate=S(created=True),
                VolumeGetById=S(volume_id=plan['storage']['volume_id'],metadata=S(name=plan['storage']['volume'],version=pb.VOLUME_FS_VERSION_V2)))
            stub=S()
            for name,value in responses.items():
                async def call(q,*,retry,timeout,name=name,value=value):
                    self.assertIsNone(retry);self.assertEqual(timeout,10);seen.append(name);requests.append(q)
                    if name=='VolumeGetById' and ambiguous:raise RuntimeError('SYNTHETIC AMBIGUOUS LOOKUP')
                    return value
                setattr(stub,name,call)
            backend=b.Backend();volume=S(object_id=plan['storage']['volume_id'])
            context=S(__aenter__=AsyncMock(),__aexit__=AsyncMock());app=S(run=S(aio=lambda **kw:context));fn=S(object_id='fu-SYNTHETIC');image=S(object_id=c.prior.IMAGE)
            with patch.object(_Client,'from_env',AsyncMock(return_value=S(_stub=stub,_cancellation_context_event_loop=asyncio.get_running_loop()))),\
                 patch('modal.Volume._new_hydrated',return_value=volume) as handle,patch.object(b,'define',return_value=(app,fn,image)) as define:
                try:
                    if ambiguous:
                        with self.assertRaises(RuntimeError):await backend.start(plan,'synthetic',time.time()+2700)
                        define.assert_not_called();handle.assert_not_called()
                    else:
                        await backend.start(plan,'synthetic',time.time()+2700);define.assert_called_once();handle.assert_called_once()
                        self.assertEqual(handle.call_args.args[0],plan['storage']['volume_id'])
                        self.assertEqual(handle.call_args.args[2].name,plan['storage']['volume'])
                        self.assertEqual(handle.call_args.kwargs,dict(skip_reload=True))
                        self.assertEqual(requests[-1].volume_id,plan['storage']['volume_id'])
                        self.assertLess(seen.index('DictUpdate'),seen.index('VolumeGetById'))
                finally:
                    if backend.source:backend.source.cleanup()
        synchronizer.create_blocking(on_owner)()
        self.assertEqual(seen.count('VolumeGetById'),1)
        self.assertNotIn('VolumeGetOrCreate',seen)
        self.assertNotIn('VolumeDelete',seen)
    def test_existing_volume_lookup_is_scoped_once_after_dispatch(self):self.exercise(False)
    def test_failed_volume_lookup_never_submits_cpu_or_retries(self):self.exercise(True)


class RemediationTests(unittest.TestCase):
    def test_bounded_child_failure_reports_sanitized_diagnostics(self):
        from stage3 import process
        script=("import sys;print('OUT_MARKER');"
                "print('ERR_MARKER token=SUPERSECRET_VAL https://example.com/?sig=URLSECRET',file=sys.stderr);"
                "sys.exit(7)")
        with self.assertRaises(process.DiagnosticChildError) as ctx:
            process.bounded([sys.executable,'-B','-c',script],5)
        error=ctx.exception
        self.assertEqual(error.code,'DIAGNOSTIC_CHILD_FAILED');self.assertEqual(error.returncode,7)
        self.assertIn('OUT_MARKER',error.stdout_summary);self.assertIn('ERR_MARKER',error.stderr_summary)
        self.assertIn('[REDACTED]',error.stderr_summary);self.assertIn('[URL omitted]',error.stderr_summary)
        for secret in ['SUPERSECRET_VAL','URLSECRET','https://example.com']:
            self.assertNotIn(secret,str(error))
        self.assertIn('exit_code=7',str(error))
    def test_bounded_child_output_summaries_are_bounded(self):
        from stage3 import process
        script="import sys;print('OK_MARKER');sys.stderr.write('A'*10000);sys.exit(3)"
        with self.assertRaises(process.DiagnosticChildError) as ctx:
            process.bounded([sys.executable,'-B','-c',script],5)
        error=ctx.exception
        self.assertEqual(error.stdout_summary,'OK_MARKER')
        self.assertEqual(len(error.stderr_summary),process.MAX_DIAGNOSTIC_CHARS)
        self.assertTrue(error.stderr_summary.startswith('...[truncated] '))
    def test_bounded_child_timeout_uses_fixed_timeout_code(self):
        from stage3 import process
        script="import time;print('STARTED',flush=True);time.sleep(5)"
        with self.assertRaises(process.DiagnosticChildError) as ctx:
            process.bounded([sys.executable,'-B','-c',script],.2)
        self.assertEqual(ctx.exception.code,'DIAGNOSTIC_CHILD_TIMEOUT')
    def test_stream_models_volume_mode_skips_placeholder_statfs_and_maps_enospc(self):
        import errno
        data=b'SYNTHETIC VOLUME MODEL';m=dict(files=[dict(destination='synthetic/x',bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),url='0')])
        with tempfile.TemporaryDirectory() as t:
            with patch.object(st.shutil,'disk_usage',side_effect=AssertionError('STATFS_PLACEHOLDER_CALLED')) as disk:
                got=st.stream_models(Path(t),m,time.time()+10,fetch=lambda url:io.BytesIO(data),margin=0,check_free_space=False)
            self.assertEqual(got,dict(downloaded=1,reused=0));disk.assert_not_called()
        with tempfile.TemporaryDirectory() as t:
            with patch.object(st.os,'fsync',side_effect=OSError(errno.ENOSPC,'SYNTHETIC FULL')):
                with self.assertRaisesRegex(ValueError,'INSUFFICIENT_MODEL_DISK'):
                    st.stream_models(Path(t),m,time.time()+10,fetch=lambda url:io.BytesIO(data),margin=0,check_free_space=False)
            self.assertFalse(list((Path(t)/'models/synthetic').iterdir()))
    def test_plan_reuses_existing_volume_only_and_template_requires_reuse_ack(self):
        p=c.make_plan();storage=p['storage']
        self.assertEqual(storage['volume'],c.VOLUME);self.assertEqual(storage['volume_id'],c.VOLUME_ID)
        self.assertTrue(storage['reuse_existing']);self.assertFalse(storage['create_if_missing'])
        self.assertFalse(storage['delete_allowed']);self.assertFalse(storage['volume_free_space_check'])
        template=c.template(p)
        self.assertNotIn('acknowledge_volume_creation',template)
        self.assertIs(template['acknowledge_existing_volume_reuse'],False)
        p['stage2_billing']=dict(status='PROVIDER_REPORTED_CLOSED_HOUR',sha256='SYNTHETIC')
        p['stage3_failed_billing']=dict(status='PROVIDER_REPORTED_CLOSED_HOUR',sha256='SYNTHETIC')
        p['stage3_corrected_failed_billing']=dict(status='PROVIDER_REPORTED_CLOSED_HOUR',sha256='SYNTHETIC')
        p['stage3_mount_fix_failed_billing']=dict(status='PROVIDER_REPORTED_CLOSED_HOUR',sha256='SYNTHETIC')
        p['stage3_readback_failed_billing']=dict(status='PROVIDER_REPORTED_CLOSED_HOUR',sha256='SYNTHETIC')
        with patch.object(c,'make_plan',return_value=p):c.validate(p,auth(p))
        a=auth(p);a['acknowledge_existing_volume_reuse']=False
        with patch.object(c,'make_plan',return_value=p),self.assertRaisesRegex(c.Blocked,'ACKNOWLEDGEMENTS'):c.validate(p,a)
    def test_failed_attempt_billing_evidence_is_closed_hour_app_attributed(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/'evidence').mkdir()
            with patch.object(c,'ROOT',root):
                self.assertEqual(c.failed_attempt_billing_evidence()['status'],'PENDING_AFTER_19_UTC')
                value=dict(query_ok=True,invoice_settlement='UNVERIFIED',app_id=c.FAILED_APP,
                    request=dict(start_timestamp='2026-12-15T18:00:00Z',end_timestamp='2026-12-15T19:00:00Z'),
                    observed_at_utc='2026-12-15T19:00:05+00:00',
                    attempt_rows=[dict(object_id=c.FAILED_APP)],provider_reported_attempt_gross_usd='0.004')
                (root/'evidence/stage3-closed-hour-billing.json').write_text(json.dumps(value))
                got=c.failed_attempt_billing_evidence()
                self.assertEqual(got['status'],'PROVIDER_REPORTED_CLOSED_HOUR');self.assertEqual(len(got['sha256']),64)
    def test_corrected_attempt_billing_evidence_is_closed_hour_app_attributed(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/'evidence').mkdir()
            with patch.object(c,'ROOT',root):
                self.assertEqual(c.corrected_attempt_billing_evidence()['status'],'PENDING_AFTER_20_UTC')
                value=dict(query_ok=True,invoice_settlement='UNVERIFIED',app_id=c.CORRECTED_FAILED_APP,
                    request=dict(start_timestamp='2026-12-15T19:00:00Z',end_timestamp='2026-12-15T20:00:00Z'),
                    observed_at_utc='2026-12-15T20:00:05+00:00',
                    attempt_rows=[dict(object_id=c.CORRECTED_FAILED_APP)],provider_reported_attempt_gross_usd='0.002')
                (root/'evidence/stage3-corrected-attempt-billing.json').write_text(json.dumps(value))
                got=c.corrected_attempt_billing_evidence()
                self.assertEqual(got['status'],'PROVIDER_REPORTED_CLOSED_HOUR');self.assertEqual(len(got['sha256']),64)
    def test_mount_fix_attempt_billing_evidence_is_closed_hour_app_attributed(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/'evidence').mkdir()
            with patch.object(c,'ROOT',root):
                self.assertEqual(c.mount_fix_attempt_billing_evidence()['status'],'PENDING_AFTER_21_UTC')
                value=dict(query_ok=True,invoice_settlement='UNVERIFIED',app_id=c.MOUNT_FIX_FAILED_APP,
                    request=dict(start_timestamp='2026-12-15T20:00:00Z',end_timestamp='2026-12-15T21:00:00Z'),
                    observed_at_utc='2026-12-15T21:00:05+00:00',
                    attempt_rows=[dict(object_id=c.MOUNT_FIX_FAILED_APP)],provider_reported_attempt_gross_usd='0.003')
                (root/'evidence/stage3-mount-fix-attempt-billing.json').write_text(json.dumps(value))
                got=c.mount_fix_attempt_billing_evidence()
                self.assertEqual(got['status'],'PROVIDER_REPORTED_CLOSED_HOUR');self.assertEqual(len(got['sha256']),64)
class OwnerLoopTests(unittest.IsolatedAsyncioTestCase):
    async def test_raw_rpc_runs_on_sdk_owner_loop_without_task_context_warning(self):
        import threading
        from modal.client import _Client
        import modal.client as client_module
        owner=asyncio.new_event_loop();ready=threading.Event()
        def run():
            asyncio.set_event_loop(owner);ready.set();owner.run_forever()
        thread=threading.Thread(target=run,daemon=True);thread.start()
        self.assertTrue(ready.wait(5))
        calls={};created=[]
        class Context:
            def create_task(self,coro):
                task=asyncio.ensure_future(coro);created.append(task);return task
        class FakeClient:
            _call_safely=_Client._call_safely
            def __init__(self,stub):
                self._stub=stub;self._cancellation_context_event_loop=owner
                self._cancellation_context=Context();self._closed=False
            def is_closed(self):return self._closed
        client=FakeClient(S())
        async def lookup(q,*,retry,timeout):
            calls['kwargs']=dict(retry=retry,timeout=timeout)
            async def inner():
                calls['loop']=asyncio.get_running_loop();return 'RESULT'
            return await client._call_safely(inner(),'/modal.client.ModalClient/VolumeGetById')
        client._stub.VolumeGetById=lookup
        try:
            with patch.object(client_module.logger,'warning') as warn:
                value=await remote._rpc_on_owner_loop(client,'VolumeGetById',S())
            self.assertEqual(value,'RESULT');self.assertIs(calls['loop'],owner)
            self.assertEqual(calls['kwargs'],dict(retry=None,timeout=30))
            self.assertEqual(len(created),1);warn.assert_not_called()
        finally:
            owner.call_soon_threadsafe(owner.stop);thread.join(5);owner.close()
    async def test_raw_rpc_rejects_unavailable_owner_loop(self):
        class ClosedLoop:
            def is_closed(self):return True
            def is_running(self):return False
        client=S(_stub=S(),_cancellation_context_event_loop=ClosedLoop())
        with self.assertRaisesRegex(ValueError,'SDK_OWNER_LOOP_UNAVAILABLE'):
            await remote._rpc_on_owner_loop(client,'VolumeGetById',S())


class CommitRecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_recovery_receipt_binding_and_fail_closed(self):
        if sys.platform=='win32':self.skipTest('POSIX case runs in Linux')
        contents=[b'SYNTHETIC RECOVERY A',b'SYNTHETIC RECOVERY B']
        files=[dict(destination='synthetic/'+str(i)+'.bin',bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest()) for i,data in enumerate(contents)]
        spec=dict(schema='longcat.models.v1',files=files)
        with tempfile.TemporaryDirectory() as t:
            base=Path(t);volume=base/'volume';volume.mkdir()
            for f,data in zip(files,contents):
                dest=volume/'models'/f['destination'];dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
            mounted=base/'mount';mounted.symlink_to(volume,target_is_directory=True)
            manifest_bytes=json.dumps(spec,sort_keys=True).encode();manifest_path=base/'manifest.json'
            manifest_path.write_bytes(manifest_bytes)
            key='a'*64;source_fp='b'*64;manifest_fp=remote._fingerprint(spec)
            receipt=dict(plan_fingerprint=source_fp,files=dict(downloaded=0,reused=2,
                schema='longcat.models.v1',verified=True,manifest_fingerprint=manifest_fp,files=2,
                bytes=sum(f['bytes'] for f in files),
                entries=[{k:f[k] for k in ['destination','sha256','bytes']} for f in files]))
            receipt_bytes=json.dumps(receipt,sort_keys=True).encode()
            receipt_path=volume/'receipts'/key/'verification.json';receipt_path.parent.mkdir(parents=True)
            receipt_path.write_bytes(receipt_bytes)
            plan=dict(files=2,bytes=receipt['files']['bytes'],
                manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
                verification_recovery=dict(schema='longcat.stage3.verification-recovery.v1',
                    source_claim_key=key,source_plan_fingerprint=source_fp,source_app_id='ap-SYNTHETIC',
                    receipt_path='receipts/'+key+'/verification.json',
                    receipt_sha256=hashlib.sha256(receipt_bytes).hexdigest(),
                    receipt_bytes=len(receipt_bytes),manifest_fingerprint=manifest_fp))
            got=remote._recovery_verification(plan,manifest_path,mounted)
            self.assertEqual(got,receipt['files'])
            model=volume/'models'/files[0]['destination'];original=model.read_bytes()
            model.write_bytes(original+b'!')
            with self.assertRaisesRegex(ValueError,'RECOVERY_MODEL_SIZE_MISMATCH'):
                remote._recovery_verification(plan,manifest_path,mounted)
            model.write_bytes(original)
            receipt_path.write_bytes(receipt_bytes+b' ')
            with self.assertRaisesRegex(ValueError,'RECOVERY_RECEIPT_BINDING_FAILED'):
                remote._recovery_verification(plan,manifest_path,mounted)
            receipt_path.write_bytes(receipt_bytes)
            outside=base/'outside';outside.mkdir();(outside/'x').write_bytes(original)
            model.unlink();model.symlink_to(outside/'x')
            with self.assertRaisesRegex(ValueError,'RECOVERY_PATH_SYMLINK_REJECTED'):
                remote._recovery_verification(plan,manifest_path,mounted)

    async def test_recovery_prepare_rechecks_integrity_and_commits_once(self):
        from modal.client import _Client
        from modal_proto import api_pb2 as pb
        plan=c.make_plan();raw=(c.PROJECT/c.MANIFEST).read_bytes()
        verification=dict(schema='longcat.models.v1',verified=True,files=40,
            bytes=plan['bytes'],manifest_fingerprint=plan['verification_recovery']['manifest_fingerprint'],
            entries=[{k:f[k] for k in ['destination','sha256','bytes']} for f in c.read(c.PROJECT/c.MANIFEST)['files']],
            downloaded=0,reused=40)
        recheck=dict(schema='longcat.models.v1',verified=True,files=40,bytes=plan['bytes'],
            manifest_fingerprint=plan['verification_recovery']['manifest_fingerprint'])
        stub=S(DictGetOrCreate=AsyncMock(return_value=S(dict_id='di-SYNTHETIC')),
            DictUpdate=AsyncMock(return_value=S(created=True)),
            VolumeGetById=AsyncMock(return_value=S(volume_id=plan['storage']['volume_id'],
                metadata=S(name=plan['storage']['volume'],version=pb.VOLUME_FS_VERSION_V2))),
            VolumeCommit=AsyncMock(return_value=S(skip_reload=True)))
        client=S(_stub=stub,_cancellation_context_event_loop=None)
        real=Path
        with tempfile.TemporaryDirectory() as t:
            def path(s):
                if s=='/dev/nvidia0':return S(exists=lambda:False)
                if s=='/opt/step3c4/models.json':return S(read_bytes=lambda:raw)
                if s=='/models':return real(t)
                raise AssertionError('UNEXPECTED PATH')
            with patch.object(_Client,'_client_from_env',None),\
                 patch.object(_Client,'from_env',AsyncMock(return_value=client)),\
                 patch.object(remote,'_recovery_verification',return_value=verification) as recover,\
                 patch.object(remote,'Path',side_effect=path),\
                 patch.object(remote,'bounded',return_value=recheck) as child,\
                 patch.dict('os.environ',{'MODAL_TASK_ID':'ta-SYNTHETIC'}):
                value=await remote.prepare(plan,'synthetic',time.time()+100)
            recover.assert_called_once();child.assert_called_once()
            self.assertIn('stage3.verifier',child.call_args.args[0][3])
            self.assertIn("verify('/models'",child.call_args.args[0][3])
            stub.VolumeCommit.assert_awaited_once()
            commit=stub.VolumeCommit.call_args
            self.assertEqual(commit.args[0].volume_id,plan['storage']['volume_id'])
            self.assertEqual(set(commit.kwargs),{'retry'})
            self.assertEqual(commit.kwargs['retry'].max_retries,0)
            self.assertEqual(value, dict(schema='longcat.stage3.models-result.v1',
                plan_fingerprint=plan['fingerprint'],claim_key='synthetic',task_id='ta-SYNTHETIC',
                image_id=plan['image_id'],volume_id=plan['storage']['volume_id'],
                manifest_sha256=plan['manifest_sha256'],
                verification={**verification,'integrity_recheck':recheck},
                commit_confirmed=True,production_approval='UNREVIEWED'))

    async def test_volume_commit_uses_sdk_idempotency_metadata_single_attempt(self):
        from modal._grpc_client import UnaryUnaryWrapper
        calls=[]
        class Method:
            name='/modal.client.ModalClient/VolumeCommit';channel=None
        class FakeClient:
            _snapshotted=False
            async def _get_channel(self,url):return None
            async def _call_unary(self,method,req,timeout=None,metadata=None):
                calls.append((req,timeout,metadata));return 'COMMITTED'
        for expect_ok in [False,True]:
            calls.clear()
            if not expect_ok:
                class FailClient(FakeClient):
                    async def _call_unary(self,method,req,timeout=None,metadata=None):
                        calls.append((req,timeout,metadata));raise OSError('SYNTHETIC TRANSIENT')
                fake=FailClient()
            else:fake=FakeClient()
            stub=S(VolumeCommit=UnaryUnaryWrapper(Method(),fake,'https://synthetic'))
            client=S(_stub=stub,_cancellation_context_event_loop=None)
            if expect_ok:
                self.assertEqual(await remote._commit_volume(client,'vo-SYNTHETIC'),'COMMITTED')
            else:
                with self.assertRaises(Exception):
                    await remote._commit_volume(client,'vo-SYNTHETIC')
            self.assertEqual(len(calls),1)
            req,timeout,metadata=calls[0]
            self.assertEqual(req.volume_id,'vo-SYNTHETIC');self.assertEqual(timeout,30)
            values=dict(metadata)
            self.assertIn('x-idempotency-key',values);self.assertEqual(len(values['x-idempotency-key']),36)
            self.assertEqual(values['x-retry-attempt'],'0')
            self.assertEqual(values['x-throttle-retry-attempt'],'0')
            self.assertIn('x-modal-timestamp',values)

    def test_readback_attempt_billing_evidence_is_closed_hour_app_attributed(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/'evidence').mkdir()
            with patch.object(c,'ROOT',root):
                self.assertEqual(c.readback_attempt_billing_evidence()['status'],'PENDING_AFTER_22_UTC')
                value=dict(query_ok=True,invoice_settlement='UNVERIFIED',app_id=c.READBACK_FAILED_APP,
                    request=dict(start_timestamp='2026-12-15T21:00:00Z',end_timestamp='2026-12-15T22:00:00Z'),
                    observed_at_utc='2026-12-15T22:00:05+00:00',
                    attempt_rows=[dict(object_id=c.READBACK_FAILED_APP)],provider_reported_attempt_gross_usd='0.004')
                (root/'evidence/stage3-readback-attempt-billing.json').write_text(json.dumps(value))
                got=c.readback_attempt_billing_evidence()
                self.assertEqual(got['status'],'PROVIDER_REPORTED_CLOSED_HOUR');self.assertEqual(len(got['sha256']),64)

    def test_plan_contains_pinned_recovery_and_latest_billing_gate(self):
        p=c.make_plan();recovery=p['verification_recovery']
        self.assertEqual(p['stage3_readback_failed_billing']['status'],'PROVIDER_REPORTED_CLOSED_HOUR')
        self.assertEqual(recovery['schema'],'longcat.stage3.verification-recovery.v1')
        self.assertEqual(recovery['source_claim_key'],c.READBACK_CLAIM_KEY)
        self.assertEqual(recovery['source_plan_fingerprint'],c.READBACK_PLAN_FINGERPRINT)
        self.assertEqual(recovery['receipt_path'],'receipts/'+c.READBACK_CLAIM_KEY+'/verification.json')
        self.assertEqual(recovery['receipt_sha256'],c.READBACK_RECEIPT_SHA256)
        self.assertEqual(recovery['receipt_bytes'],c.READBACK_RECEIPT_BYTES)
        self.assertEqual(recovery['manifest_fingerprint'],c.fp(c.read(c.PROJECT/c.MANIFEST)))
        a=auth(p);c.validate(p,a)
        bad=deepcopy(p);bad['stage3_readback_failed_billing']=dict(status='PENDING_AFTER_22_UTC',sha256=None)
        with patch.object(c,'make_plan',return_value=bad),self.assertRaisesRegex(c.Blocked,'STAGE3_READBACK_FAILED_BILLING_PENDING'):
            c.validate(bad,auth(bad))


if __name__=='__main__':unittest.main()
