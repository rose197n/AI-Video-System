"""New recovery/Stage 2 controls only. All approvals, outputs and resources are synthetic."""
import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import inspect
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace as S
import unittest
from unittest.mock import AsyncMock, patch
import uuid

from stage2 import core as c, execution as ex, backend as b, remote


def approval(kind, target):
    a = c.template(kind, target)
    for k in a:
        if k.startswith(('acknowledge_', 'accept_', 'preserve_')): a[k] = True
    a.update(approved=True, authorization_id='longcat-'+kind+'-'+str(uuid.uuid4()),
             operator_evidence='SYNTHETIC LOCAL TEST ONLY - NOT AN OPERATOR APPROVAL',
             confirmed_available_credits_usd='1.00', confirmed_paid_spend_limit_usd='0.00', account_confirmation_evidence='SYNTHETIC NOT ACCOUNT EVIDENCE',
             expires_at_utc=(datetime.now(timezone.utc)+timedelta(hours=1)).isoformat())
    if kind=='stage2':
        a.update(confirmed_compute_rates={k:target['rates'][k] for k in ['gpu_h200_per_s','cpu_per_core_s','ram_per_gib_s']},
                 pricing_confirmation_evidence='SYNTHETIC NOT A CURRENT PRICE QUOTE')
    return a


def output(plan, key):
    names = [f'dense-{l}-{d}' for l in [93, 256] for d in [64, 128, 256]]+['varlen-35-93-128']
    n = dict(stage='H200_NATIVE_BF16_NUMERICS', precision='bf16', tolerance=plan['tolerance'],
        torch='2.6.0+cu124', cuda='12.4', device='SYNTHETIC H200', native_module='/synthetic/fa.so',
        tests=[dict(case=name, errors=dict(finite=True, allclose=True, relative_rms=.001, max_abs=.01)) for name in names],
        elapsed_s=.1, gpu_peak_allocated=100, gpu_peak_reserved=200)
    return dict(schema='longcat.stage2.native-result.v1', plan_fingerprint=plan['fingerprint'], claim_key=key,
        runtime_fingerprint=plan['runtime_fingerprint'], diagnostic_sha256=plan['diagnostic_sha256'], task_id='ta-SYNTHETIC', numerical=n)


class EvidenceTests(unittest.TestCase):
    def test_recovered_facts_support_proposal_only(self):
        r = c.review(); self.assertEqual(r['status'], 'SUPPORTS_SEPARATE_RECOVERY_APPROVAL')
        self.assertEqual(r['historical_result'], 'FAIL'); self.assertEqual(r['invoice_settlement'], 'UNVERIFIED')
        self.assertEqual(r['provider_reported_gross_usd'], '0.00909327')
    def altered(self, change):
        original = c.read
        def read(path):
            value = original(path)
            if Path(path).name == 'provider-evidence.json': change(value)
            return value
        with patch.object(c, 'read', read), self.assertRaises((c.Blocked, KeyError)):
            c.review()
    def test_missing_task_never_recovered(self): self.altered(lambda e: e['task_info'].pop(next(iter(e['task_info']))))
    def test_nonterminal_task_never_recovered(self): self.altered(lambda e: e['task_info'][next(iter(e['task_info']))]['info'].update(finished_at=0))
    def test_failed_task_never_recovered(self): self.altered(lambda e: e['task_info'][next(iter(e['task_info']))]['info']['result'].update(status='GENERIC_STATUS_FAILURE'))
    def test_active_app_never_recovered(self): self.altered(lambda e: e['app_lifecycle'][c.APP]['lifecycle'].update(app_state='APP_STATE_EPHEMERAL'))
    def test_active_environment_never_recovered(self): self.altered(lambda e: e['environment_main'][0].update(current_concurrent_gpus=1))
    def test_wrong_image_never_recovered(self): self.altered(lambda e: e.update(image_id='im-SYNTHETIC'))
    def test_incomplete_chain_never_recovered(self): self.altered(lambda e: e['build_chains'][c.IMAGE]['build_steps'].pop())
    def test_task_owner_mismatch_rejected(self): self.altered(lambda e: e['task_info'][next(iter(e['task_info']))].update(app_id='ap-SYNTHETIC'))
    def test_open_hour_not_accepted(self): self.altered(lambda e: e.update(observed_at_utc='2026-12-15T14:59:59+00:00'))
    def test_disagreeing_billing_rejected(self): self.altered(lambda e: e['billing_app_rows'][0].update(cost='.10'))
    def test_excess_cost_rejected(self):
        def change(e):
            for rows in [e['billing_app_rows'], e['billing_workspace_rows']]: rows[0]['cost'] = '1.01'
        self.altered(change)
    def test_package_metadata_mismatch_rejected(self): self.altered(lambda e: e['image']['metadata']['python_packages'].update(torch='2.6.0'))
    def test_pinned_input_changes_fail_closed(self):
        with patch.object(c, 'sha', return_value='0'*64), self.assertRaisesRegex(c.Blocked, 'INPUT_CHANGED'): c.verify_pins()
    def test_no_historical_ready_receipt_is_created(self): self.assertFalse((c.PROJECT/c.ATTEMPT/'image-ready.json').exists())


class ContractTests(unittest.TestCase):
    def setUp(self): self.contract = c.recovery_contract(); self.plan = c.make_plan()
    def test_fingerprints_deterministic_and_quality_unchanged(self):
        self.assertEqual(self.plan, c.make_plan())
        self.assertEqual(self.plan['baseline'], c.read(c.PROJECT/c.S1/'plans/image.json')['baseline'])
        self.assertEqual(self.plan['runtime_fingerprint'], c.RUNTIME)
    def test_both_templates_are_unapproved(self):
        for kind, target in [('recovery', self.contract), ('stage2', self.plan)]:
            with self.assertRaises(c.Blocked): c.validate_auth(c.template(kind, target), kind, target)
    def test_recovery_is_distinct_from_gpu_authorization(self):
        with self.assertRaises(c.Blocked): c.validate_auth(approval('recovery', self.contract), 'stage2', self.plan)
    def test_exact_budget_scope_and_one_attempt(self):
        for key, value in [('max_gross_usd', '1.00'), ('attempts', True), ('attempts', 2), ('workspace', 'other')]:
            a = approval('stage2', self.plan); a[key] = value
            with self.assertRaises(c.Blocked): c.validate_auth(a, 'stage2', self.plan)
    def test_expiry_and_risk_acknowledgements(self):
        for key, value in [('expires_at_utc', '2000-01-01T00:00:00Z'), ('acknowledge_unsigned_wheel', False), ('accept_provider_usage_not_invoice', False), ('acknowledge_nonabsolute_budget', False), ('acknowledge_uncalibrated_tolerances', False)]:
            a = approval('stage2', self.plan); a[key] = value
            with self.assertRaises(c.Blocked): c.validate_auth(a, 'stage2', self.plan)
    def test_missing_or_insufficient_account_confirmation_blocks(self):
        for key,value in [('confirmed_available_credits_usd',None),('confirmed_available_credits_usd','.74'),('confirmed_available_credits_usd','NaN'),('confirmed_paid_spend_limit_usd','1.00'),('account_confirmation_evidence',None)]:
            a=approval('stage2',self.plan);a[key]=value
            with self.assertRaises(c.Blocked): c.validate_auth(a,'stage2',self.plan)
    def test_unverified_or_changed_pricing_blocks(self):
        for key,value in [('confirmed_compute_rates',None),('confirmed_compute_rates',{}),('pricing_confirmation_evidence',None)]:
            a=approval('stage2',self.plan);a[key]=value
            with self.assertRaisesRegex(c.Blocked,'PRICING'):c.validate_auth(a,'stage2',self.plan)
    def test_consumed_stage1_id_rejected(self):
        a = approval('stage2', self.plan); a['authorization_id'] = 'stage1-cpu-ef7530ca-6509-4da6-87e9-5bd17ef7250f'
        with self.assertRaises(c.Blocked): c.validate_auth(a, 'stage2', self.plan)
    def test_local_replay_rejected(self):
        with tempfile.TemporaryDirectory() as t, patch.object(c, 'ROOT', Path(t)), patch.object(c, 'PROJECT', Path(t)):
            a = approval('stage2', self.plan); c.claim(a, 'stage2', self.plan)
            with self.assertRaisesRegex(c.Blocked, 'CONSUMED'): c.claim(a, 'stage2', self.plan)
    def test_state_outside_candidate_rejected(self):
        with self.assertRaises(c.Blocked): c.owned(c.PROJECT/'preflight')
    def test_recovery_receipt_needs_new_local_approval_and_claim(self):
        with tempfile.TemporaryDirectory() as t, patch.object(c, 'ROOT', Path(t)), patch.object(c, 'PROJECT', Path(t)), patch.object(c, 'recovery_contract', return_value=self.contract):
            receipt = c.accept_recovery(self.contract, approval('recovery', self.contract)); c.validate_receipt(receipt, self.contract)
            receipt['invoice_settlement'] = 'SETTLED'; receipt = c.sealed({k:v for k,v in receipt.items() if k!='fingerprint'})
            with self.assertRaises(c.Blocked): c.validate_receipt(receipt, self.contract)
    def test_resealed_quality_or_resource_changes_rejected(self):
        for section, key, value in [('baseline', 'steps', 4), ('profile', 'gpu', 'A100'), ('scope', 'models', True)]:
            p = deepcopy(self.plan); p[section][key] = value; p = c.sealed({k:v for k,v in p.items() if k!='fingerprint'})
            with self.assertRaisesRegex(c.Blocked, 'PLAN_OR_SOURCE'): c.validate_run(p, {}, {})
    def test_cli_blocks_before_backend_construction(self):
        from stage2.__main__ import main
        with tempfile.TemporaryDirectory() as t:
            a = Path(t)/'a'; a.write_text(json.dumps(c.template('stage2', self.plan)))
            r = Path(t)/'r'; r.write_text('{}')
            with patch.object(sys, 'argv', ['stage2','run','--execute','--approval',str(a),'--recovery',str(r)]), patch('stage2.backend.Backend') as backend:
                with self.assertRaises(c.Blocked): main()
                backend.assert_not_called()


class FakeBackend:
    def __init__(self, mode='ok'): self.mode=mode; self.starts=0; self.stops=0
    async def start(self, plan, key, expiry):
        self.starts+=1
        if self.mode=='start_fail': raise RuntimeError('SYNTHETIC SECRET MUST NOT APPEAR')
    async def work(self, plan, key, expiry):
        if self.mode=='fail': raise RuntimeError('SYNTHETIC')
        if self.mode=='timeout': await asyncio.sleep(.3)
        if self.mode=='late': time.sleep(.06)
        value=output(plan,key)
        if self.mode=='nan': value['numerical']['tests'][0]['errors']['relative_rms']=math.nan
        return value
    async def stop(self): self.stops+=1
    async def status(self): return 'UNKNOWN' if self.mode=='unknown' else 'STOPPED'
    async def billing(self): return dict(status='PENDING_CLOSED_HOUR_RECONCILIATION')
    def identity(self): return dict(app_id='ap-SYNTHETIC')


class ExecutionTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self, mode):
        p=c.make_plan(); p['profile']=dict(p['profile'], deadline_s=.04, cleanup_s=.5,status_s=.5,billing_s=.5)
        a=approval('stage2',p); backend=FakeBackend(mode)
        with tempfile.TemporaryDirectory() as t, patch.object(c,'ROOT',Path(t)), patch.object(c,'PROJECT',Path(t)), patch.object(ex,'ROOT',Path(t)), patch.object(ex,'validate_run'):
            result=await ex.run(p,a,{},backend)
            self.assertEqual(backend.starts,1); self.assertEqual(backend.stops,1)
            self.assertEqual(result['progression'],'BLOCKED'); self.assertEqual(result['invoice_settlement'],'UNVERIFIED')
            for path in Path(t).rglob('*.json'): self.assertNotIn('SECRET',path.read_text())
            return result
    async def test_success_always_cleans_and_cost_remains_pending(self):
        r=await self.exercise('ok'); self.assertEqual((r['diagnostic'],r['cleanup']),('PASS','CONFIRMED'))
    async def test_failure_cleans_without_retry(self): self.assertEqual((await self.exercise('fail'))['execution'],'FAILED')
    async def test_partial_start_cleans(self): self.assertEqual((await self.exercise('start_fail'))['cleanup'],'CONFIRMED')
    async def test_independent_timeout_cleans(self): self.assertEqual((await self.exercise('timeout'))['execution'],'TIMED_OUT')
    async def test_late_result_cannot_pass(self): self.assertNotEqual((await self.exercise('late'))['diagnostic'],'PASS')
    async def test_nan_cannot_pass(self): self.assertNotEqual((await self.exercise('nan'))['diagnostic'],'PASS')
    async def test_unconfirmed_status_cannot_be_green(self): self.assertEqual((await self.exercise('unknown'))['cleanup'],'UNCONFIRMED')
    async def test_remote_ambiguous_claim_has_no_retry(self):
        stub=S(DictUpdate=AsyncMock(side_effect=RuntimeError('SYNTHETIC AMBIGUOUS')))
        with self.assertRaises(RuntimeError): await remote.claim_once(stub,'di-SYNTHETIC','key',{})
        self.assertEqual(stub.DictUpdate.await_count,1)
        self.assertEqual(stub.DictUpdate.call_args.kwargs,dict(retry=None,timeout=10))
    async def test_remote_duplicate_claim_rejected(self):
        stub=S(DictUpdate=AsyncMock(return_value=S(created=False)))
        with self.assertRaisesRegex(ValueError,'ALREADY_CONSUMED'): await remote.claim_once(stub,'di-SYNTHETIC','key',{})
    async def test_cleanup_continues_after_cancel_failure(self):
        backend=b.Backend(); cancel=AsyncMock(side_effect=RuntimeError()); stop=AsyncMock(); exit=AsyncMock()
        backend.call=S(cancel=S(aio=cancel)); backend.app=S(app_id='ap-SYNTHETIC',stop=S(aio=stop)); backend.context=S(__aexit__=exit)
        with self.assertRaises(c.Blocked): await backend.stop()
        stop.assert_awaited_once(); exit.assert_awaited_once()


class AdapterTests(unittest.TestCase):
    def test_frozen_source_mount_bytes_match_plan(self):
        p=c.make_plan()
        with tempfile.TemporaryDirectory() as t:
            b.snapshot_sources(p,t)
            self.assertEqual({x.name:c.sha(x) for x in Path(t).iterdir()},p['source_mounts'])
            p['source_mounts']['remote.py']='0'*64
            with self.assertRaises(c.Blocked):b.snapshot_sources(p,t)
    def test_allowlisted_mounts_no_build_and_fixed_h200(self):
        image=S(add_local_file=lambda *a,**kw: image); options={}; mounts=[]
        image.add_local_file=lambda *a,**kw: (mounts.append((a,kw)) or image)
        def function(**kw): options.update(kw); return lambda f:f
        modal=S(Image=S(from_id=lambda iid:(self.assertEqual(iid,c.IMAGE) or image)),App=lambda name:S(function=function))
        b.define(modal,c.make_plan(),'synthetic')
        self.assertEqual(len(mounts),2); self.assertTrue(all(x[1]==dict(copy=False) for x in mounts))
        self.assertEqual(options['gpu'],'H200'); self.assertEqual(options['retries'],0)
        self.assertEqual(options['memory'],(8192,8192)); self.assertFalse(options['include_source']); self.assertFalse(options['serialized'])
        self.assertTrue(options['block_network']); self.assertEqual(options['volumes'],{})
    def test_real_pinned_sdk_declaration_without_hydration(self):
        import modal
        from modal.client import _Client
        with patch.object(_Client,'from_env',AsyncMock(side_effect=AssertionError('NO CLOUD'))):
            app,fn,image=b.define(modal,c.make_plan(),'synthetic')
            seen=set()
            def walk(obj):
                if id(obj) in seen:return
                seen.add(id(obj)); self.assertFalse(hasattr(obj,'get_current_stats'))
                deps=getattr(obj,'_deps_',None)
                if callable(deps):
                    for child in deps(): walk(child)
            walk(image)
            self.assertIsNone(app.app_id)
    def test_native_source_not_rewritten(self):
        p=c.make_plan(); original=c.PROJECT/c.S1/'preflight/step3c4/runtime/gpu_numerics.py'
        self.assertEqual(p['diagnostic_sha256'],c.sha(original))
        self.assertNotIn('run_gpu()',inspect.getsource(remote).split('def diagnostic')[0])
    def test_no_ready_receipt_or_automatic_progression(self):
        self.assertNotIn('image-ready.json',inspect.getsource(ex))
        self.assertNotIn('generate',inspect.getsource(remote))
    def test_original_numeric_result_binding_and_reject_missing_case(self):
        p=c.make_plan(); v=output(p,'synthetic'); ex.validate_result(v,p,'synthetic')
        v['numerical']['tests'].pop()
        with self.assertRaises(c.Blocked): ex.validate_result(v,p,'synthetic')
    @unittest.skipIf(sys.platform=='win32','POSIX process-group test runs in retained Linux environment')
    def test_child_cpu_success_and_timeout_cleanup(self):
        self.assertEqual(remote.bounded([sys.executable,'-B','-c','print("{\\"synthetic\\":true}")'],2),dict(synthetic=True))
        start=time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired): remote.bounded([sys.executable,'-B','-c','import time;time.sleep(5)'],.05)
        self.assertLess(time.monotonic()-start,2)


class StatusTests(unittest.IsolatedAsyncioTestCase):
    def backend(self,mode):
        from modal_proto import api_pb2 as pb
        from google.protobuf.json_format import MessageToDict
        x=b.Backend();x.app=S(app_id='ap-SYNTHETIC');x.started=datetime.now(timezone.utc)-timedelta(minutes=1)
        x.pb=pb;x.convert=MessageToDict
        async def rpc(name,request):
            if name=='AppGetLifecycle':return pb.AppGetLifecycleResponse(lifecycle=pb.AppLifecycle(app_state=pb.APP_STATE_STOPPED))
            if name=='TaskList':return pb.TaskListResponse()
            if name=='EnvironmentList':return pb.EnvironmentListResponse(items=[pb.EnvironmentListItem(name='main',current_concurrent_gpus=1 if mode=='active' else 0)])
            if name=='AppFetchLogs':return pb.AppFetchLogsResponse(batches=[] if mode=='no_task' else [pb.TaskLogsBatch(task_id='ta-SYNTHETIC')])
            if name=='TaskGetInfo':
                if mode=='unavailable':raise RuntimeError('SYNTHETIC NOT FOUND')
                return pb.TaskGetInfoResponse(app_id='ap-OTHER' if mode=='owner' else 'ap-SYNTHETIC',
                    info=pb.TaskInfo(id='ta-SYNTHETIC',finished_at=0 if mode=='running' else 1,
                    result=pb.GenericResult(status=pb.GenericResult.GENERIC_STATUS_KERNEL_OOM_KILL if mode=='oom' else pb.GenericResult.GENERIC_STATUS_SUCCESS)))
            raise AssertionError('UNEXPECTED RPC '+name)
        x.rpc=AsyncMock(side_effect=rpc);return x
    async def test_terminal_task_records_confirm_without_function_lookup(self):
        x=self.backend('ok');self.assertEqual(await x.status(),'STOPPED')
        self.assertFalse(any(a.args[0]=='FunctionGetCurrentStats' for a in x.rpc.call_args_list))
    async def test_no_known_task_remains_unconfirmed(self):self.assertEqual(await self.backend('no_task').status(),'UNCONFIRMED')
    async def test_nonterminal_task_remains_unconfirmed(self):self.assertEqual(await self.backend('running').status(),'UNCONFIRMED')
    async def test_wrong_task_owner_remains_unconfirmed(self):self.assertEqual(await self.backend('owner').status(),'UNCONFIRMED')
    async def test_active_environment_remains_unconfirmed(self):self.assertEqual(await self.backend('active').status(),'UNCONFIRMED')
    async def test_oom_is_terminal_but_not_a_numerical_pass(self):self.assertEqual(await self.backend('oom').status(),'STOPPED')
    async def test_missing_task_record_is_not_proof(self):
        with self.assertRaises(RuntimeError):await self.backend('unavailable').status()
    async def test_raw_unary_calls_disable_retry_and_have_deadline(self):
        x=b.Backend();call=AsyncMock(return_value='SYNTHETIC');x.client=S(_stub=S(ReadOnly=call))
        self.assertEqual(await x.rpc('ReadOnly','request'),'SYNTHETIC');self.assertEqual(call.call_args.kwargs,dict(retry=None,timeout=10))


class StartupTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self,mode):
        from modal.client import _Client
        names=[];requests=[]
        responses={
            'WorkspaceNameLookup':S(username='WRONG' if mode=='workspace' else 'nitish-70583'),
            'EnvironmentList':S(items=[S(name='main',current_concurrent_tasks=0,current_concurrent_gpus=0,image_builder_version='')]),
            'WorkspaceSettings':S(image_builder_version='2026.10'),
            'ImageFromId':S(image_id=c.IMAGE,metadata=S(image_builder_version='2026.10',python_version_info='Python 3.11.18 (SYNTHETIC)')),
            'DictGetOrCreate':S(dict_id='di-SYNTHETIC'),'DictUpdate':S(created=mode!='replay')}
        stub=S()
        for name,value in responses.items():
            async def call(request,*,retry,timeout,name=name,value=value):
                self.assertIsNone(retry);self.assertEqual(timeout,10);names.append(name);requests.append(request);return value
            setattr(stub,name,call)
        context=S(__aenter__=AsyncMock(),__aexit__=AsyncMock())
        app=S(run=S(aio=lambda **kwargs:context));fn=S(object_id='fu-SYNTHETIC');image=S(object_id=c.IMAGE)
        x=b.Backend()
        from modal._utils.async_utils import synchronizer
        with patch.object(_Client,'from_env',AsyncMock(side_effect=lambda:S(_stub=stub,_cancellation_context_event_loop=asyncio.get_running_loop()))),patch.object(b,'define',return_value=(app,fn,image)) as define:
            async def start_on_owner(*args):return await x.start(*args)
            start=synchronizer.create_blocking(start_on_owner)
            try:
                if mode=='ok':await start.aio(c.make_plan(),'synthetic',time.time()+330)
                else:
                    with self.assertRaises(c.Blocked):await start.aio(c.make_plan(),'synthetic',time.time()+330)
                if mode=='ok':
                    self.assertEqual(names[-1],'DictUpdate');define.assert_called_once()
                    q=requests[-2];self.assertEqual(q.object_creation_type,0);self.assertEqual(q.deployment_name,'longcat-stage1-cpu-replay-v1')
                else:define.assert_not_called()
            finally:
                if x.source:x.source.cleanup()
    async def test_dispatch_claim_precedes_gpu_definition(self):await self.exercise('ok')
    async def test_workspace_mismatch_cannot_define_gpu(self):await self.exercise('workspace')
    async def test_duplicate_dispatch_cannot_define_gpu(self):await self.exercise('replay')


if __name__=='__main__': unittest.main()
