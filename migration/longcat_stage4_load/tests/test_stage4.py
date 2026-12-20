"""New Stage 4 behavior only. Synthetic fixtures never become production assets."""
import asyncio
from copy import deepcopy
from datetime import datetime,timedelta,timezone
import json
import os
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace as S
import unittest
from unittest.mock import AsyncMock,Mock,patch
import uuid
from stage4 import core as c,execution as ex,backend as b,loader,remote


def auth(p):
    a=c.template(p);a.update(approved=True,authorization_id='longcat-stage4-'+str(uuid.uuid4()),
        operator_evidence='SYNTHETIC LOCAL TEST ONLY',expires_at_utc=(datetime.now(timezone.utc)+timedelta(hours=1)).isoformat(),
        confirmed_available_credits_usd='3.00',confirmed_paid_spend_limit_usd='0.00',account_evidence='SYNTHETIC',
        confirmed_pricing=p['pricing'],pricing_evidence='SYNTHETIC')
    for k in a:
        if k.startswith('acknowledge_'):a[k]=True
    return a


def result(p,key='synthetic'):
    load=dict(verification=dict(schema='longcat.models.v1',verified=True,files=40,bytes=p['bytes'],
        manifest_fingerprint=p['manifest_fingerprint']),loaded=True,quality_checks=True,generation_executed=False,
        gpu_count=1,gpu_name='NVIDIA H200',baseline=p['baseline'],vram_free_bytes=11*1024**3,
        component_seconds={k:0.1 for k in ['tokenizer','text_encoder','vae','scheduler','dit','loras','audio_encoder','audio_feature_extractor','mdx','pipeline']})
    return dict(schema='longcat.stage4.load-result.v1',plan_fingerprint=p['fingerprint'],claim_key=key,
        image_id=p['image_id'],volume_id=c.VOLUME_ID,task_id='ta-SYNTHETIC',load=load)


class ContractTests(unittest.TestCase):
    def setUp(self):self.p=c.make_plan()
    def test_predecessor_and_exact_baseline(self):
        self.assertEqual(self.p['baseline'],c.read(c.PROJECT/c.OUT/'plan.json')['baseline'])
        self.assertEqual(self.p['predecessor_fingerprint'],c.S3_FP)
        self.assertEqual(self.p['scope'],c.SCOPE)
        self.assertEqual(self.p['profile'],c.PROFILE)
        self.assertTrue(self.p['storage']['read_only'])
    def test_cost_scenario_arithmetic(self):
        self.assertEqual(self.p['cost_scenario']['gross_usd'],'2.107933333333333333333333333')
        self.assertLess(float(self.p['cost_scenario']['gross_usd']),2.25)
    def test_template_unapproved_and_cli_never_constructs_backend(self):
        import sys
        from stage4.__main__ import main
        with patch.object(sys,'argv',['stage4','run','--execute','--approval',str(c.ROOT/'plans/load.approval.template.json')]),patch.object(b,'Backend') as backend:
            with self.assertRaises(c.Blocked):main()
            backend.assert_not_called()
    def test_auth_budget_expiry_credits_and_old_stage_rejected(self):
        for key,value in [('authorization_id','longcat-stage3-'+str(uuid.uuid4())),('max_gross_usd','3.00'),
            ('attempts',2),('confirmed_available_credits_usd','NaN'),('confirmed_paid_spend_limit_usd','1.00'),
            ('acknowledge_unsigned_wheel',False),('expires_at_utc','2026-12-16T00:00:00Z'),('confirmed_pricing',{})]:
            a=auth(self.p);a[key]=value
            with self.subTest(key=key),self.assertRaises(c.Blocked):c.validate(self.p,a)
    def test_synthetic_valid_auth_then_duplicate_claim(self):
        a=auth(self.p);c.validate(self.p,a)
        with tempfile.TemporaryDirectory() as t,patch.object(c,'ROOT',Path(t)),patch.object(c,'PROJECT',Path(t)),patch.object(c,'make_plan',return_value=self.p):
            c.claim(self.p,a)
            with self.assertRaisesRegex(c.Blocked,'CONSUMED'):c.claim(self.p,a)
    def test_scope_and_quality_tampering_blocks(self):
        for field in ['scope','baseline','storage']:
            p=deepcopy(self.p);p[field]={}
            with self.subTest(field=field),self.assertRaises(c.Blocked):c.validate(p)
    def test_changed_predecessor_rejected(self):
        read=c.read
        def modified(path):
            v=read(path)
            if Path(path)==c.PROJECT/c.TERMINATION:v['termination_confirmed']=False
            return v
        with patch.object(c,'read',side_effect=modified),self.assertRaises(c.Blocked):c.verify_inputs()
    def test_remote_result_requires_quality_margin_and_manifest(self):
        v=result(self.p);ex.validate_result(v,self.p,'synthetic')
        for field,value in [('vram_free_bytes',1),('generation_executed',True),('quality_checks',False),('verification',{})]:
            bad=deepcopy(v);bad['load'][field]=value
            with self.subTest(field=field),self.assertRaises(c.Blocked):ex.validate_result(bad,self.p,'synthetic')
    def test_remote_invalid_scope_rejected_before_client(self):
        p=deepcopy(self.p);p['scope']['generation']=True
        with self.assertRaisesRegex(ValueError,'LOAD_ONLY_SCOPE'):
            asyncio.run(remote.prepare(p,'synthetic',time.time()+10))
    def test_previous_helpers_byte_identical(self):
        for n in ['verifier.py','process.py']:
            self.assertEqual((c.ROOT/'stage4'/n).read_bytes(),(c.PROJECT/c.S3/'stage3'/n).read_bytes())


def runtime():
    calls=[];bf16=object()
    class Model:
        def __init__(self):
            self.blocks=[S(**{name:S(enable_flashattn2=True,enable_flashattn3=False,enable_xformers=False,enable_bsa=False)
                for name in ['attn','cross_attn','audio_cross_attn']})];self.lora_dict={}
        def parameters(self):return iter([S(dtype=bf16)])
        def to(self,rank):calls.append(('to',rank));return self
        def load_lora(self,path,key,**kw):calls.append(('lora',path,key,kw));self.lora_dict[key]=S(loras=[S(multiplier=1.0,use_lora=True)])
        def enable_lora_mix(self,a,b,alpha,steps):
            self.lora_mix_config=dict(dmd_key=a,opsd_key=b,mix_alpha=alpha,mix_steps=steps)
            self.lora_dict['opsd'].loras[0].multiplier=0.0;self.lora_dict['opsd'].loras[0].use_lora=False
    def factory(name):
        def load(path,**kw):calls.append((name,path,kw));return Model()
        return S(from_pretrained=load)
    class Separator:
        def __init__(self,**kw):calls.append(('mdx',kw));self.onnx_execution_provider=['CUDAExecutionProvider']
        def load_model(self,name):calls.append(('mdx-load',name,self.onnx_execution_provider))
    class Pipeline:
        def __init__(self,**kw):calls.append(('pipeline',kw));self.model_type=kw['model_type'];self.use_vcond=False;self._num_distill_sample_steps=8
        def to(self,rank):calls.append(('pipe-to',rank))
        def __call__(self,*a,**kw):raise AssertionError('GENERATION_FORBIDDEN')
    rt=S(torch=S(bfloat16=bf16,cuda=S(synchronize=lambda:None)),
         context_parallel_util=S(get_cp_size=lambda:1,get_optimal_split=lambda size:[1,1]),
         Separator=Separator,LongCatVideoAvatarPipeline=Pipeline,
         get_audio_encoder=lambda p,m:(calls.append(('audio',p,m)) or Model()),
         get_audio_feature_extractor=lambda p,m:(calls.append(('audio-features',p,m)) or S()))
    for key in ['AutoTokenizer','UMT5EncoderModel','AutoencoderKLWan','FlowMatchEulerDiscreteScheduler','LongCatVideoAvatarTransformer3DModel']:
        setattr(rt,key,factory(key))
    return rt,calls


class LoaderTests(unittest.TestCase):
    def load(self):
        rt,calls=runtime()
        with tempfile.TemporaryDirectory() as t,context_cwd(t),patch.object(loader.os.path,'isfile',return_value=True):
            parts,seconds=loader.load_components(rt,'/models/models/LongCat-Video-Avatar-1.6')
        return rt,calls,parts,seconds
    def test_exact_sequence_bf16_loras_and_no_generation(self):
        rt,calls,parts,seconds=self.load()
        names=[call[0] for call in calls]
        self.assertLess(names.index('UMT5EncoderModel'),names.index('LongCatVideoAvatarTransformer3DModel'))
        self.assertLess(names.index('lora'),names.index('audio'));self.assertEqual(names[-1],'pipe-to')
        self.assertEqual(len(seconds),10)
        loras=[x for x in calls if x[0]=='lora'];self.assertEqual([x[2] for x in loras],['dmd','opsd'])
        self.assertEqual(loras[0][3],dict(multiplier=1.0,lora_network_dim=128,lora_network_alpha=64))
        for x in calls:
            if x[0] in ['AutoTokenizer','UMT5EncoderModel','AutoencoderKLWan','FlowMatchEulerDiscreteScheduler','LongCatVideoAvatarTransformer3DModel']:
                self.assertIs(x[2]['torch_dtype'],rt.torch.bfloat16)
        self.assertEqual(parts['dit'].lora_dict['opsd'].loras[0].multiplier,0.0)
    def test_audio_not_recast_and_mdx_original_provider_options(self):
        rt,calls,parts,_=self.load()
        self.assertIn(('audio','/models/models/LongCat-Video-Avatar-1.6/whisper-large-v3','avatar-v1.5'),calls)
        entry=next(x for x in calls if x[0]=='mdx-load')
        self.assertEqual(entry[1],'Kim_Vocal_2.onnx')
        self.assertEqual(entry[2],[('CUDAExecutionProvider',dict(device_id=0,cudnn_conv_algo_search='HEURISTIC'))])
    def test_missing_lora_stops_before_audio_or_pipeline(self):
        rt,calls=runtime()
        with patch.object(loader.os.path,'isfile',return_value=False),self.assertRaisesRegex(ValueError,'BOTH_ORIGINAL_LORAS'):
            loader.load_components(rt,'/synthetic')
        self.assertNotIn('audio',[x[0] for x in calls]);self.assertNotIn('pipeline',[x[0] for x in calls])
    def test_attention_fallback_rejected(self):
        rt,calls,parts,_=self.load();parts['dit'].blocks[0].attn.enable_flashattn2=False
        with self.assertRaisesRegex(ValueError,'FA2_BASELINE'):loader.quality(rt,parts)
    def test_bf16_or_lora_change_rejected(self):
        rt,calls,parts,_=self.load();parts['dit'].lora_mix_config['mix_alpha']=0.8
        with self.assertRaisesRegex(ValueError,'LORA_MIX'):loader.quality(rt,parts)
        parts['dit'].lora_mix_config['mix_alpha']=1.0;parts['vae'].parameters=lambda:iter([S(dtype='fp8')])
        with self.assertRaisesRegex(ValueError,'BF16'):loader.quality(rt,parts)
    def test_scope_rejects_quality_changes(self):
        p=c.make_plan();p['baseline']['steps']=4
        with self.assertRaisesRegex(ValueError,'QUALITY_CHANGED'):loader.scope(p)
    def test_no_generation_or_compression_imports(self):
        import ast
        tree=ast.parse((c.ROOT/'stage4/loader.py').read_text())
        for node in ast.walk(tree):
            if isinstance(node,ast.ImportFrom):
                self.assertNotIn('quantization',node.module or '')
                self.assertNotIn('torch_utils',node.module or '')
                self.assertNotIn('vocal_separator',node.module or '')
        for n in ['remote.py','backend.py','loader.py']:
            text=(c.ROOT/'stage4'/n).read_text()
            for forbidden in ['VolumeCommit','VolumeDelete','VolumeGetOrCreate','torch.compile','enable_fp8_ffn','load_quantized_dit']:
                self.assertNotIn(forbidden,text)


class context_cwd:
    def __init__(self,path):self.path=path
    def __enter__(self):self.old=os.getcwd();os.chdir(self.path)
    def __exit__(self,*args):os.chdir(self.old)


class ControllerTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self,mode,status='STOPPED'):
        p=c.make_plan()
        if mode=='timeout':p['profile']={**p['profile'],'deadline_s':0.05}
        async def work(*args):
            if mode=='timeout':await asyncio.sleep(2)
            if mode=='failure':raise RuntimeError('token=SYNTHETICSECRET')
            return result(p)
        backend=S(start=AsyncMock(),work=work,stop=AsyncMock(),status=AsyncMock(return_value=status),
            billing=AsyncMock(return_value=dict(invoice_settlement='UNVERIFIED')),identity=lambda:{})
        with tempfile.TemporaryDirectory() as t,patch.object(c,'ROOT',Path(t)),patch.object(c,'validate'),patch.object(c,'claim',return_value=('synthetic',time.time()+10)):
            value=await ex.run(p,{},backend);outputs=Path(t)/'outputs/synthetic'
            ready=(outputs/'model-load-ready.json').exists()
            if mode=='failure':self.assertNotIn('SYNTHETICSECRET',(outputs/'failure.json').read_text())
        backend.stop.assert_awaited_once();backend.status.assert_awaited_once();backend.billing.assert_awaited_once()
        self.assertEqual(value['progression'],'BLOCKED');self.assertEqual(value['production_approval'],'UNREVIEWED')
        return value,ready
    async def test_success_cleanup_then_load_marker_only(self):
        v,ready=await self.exercise('success');self.assertEqual(v['execution'],'COMPLETED');self.assertTrue(ready)
    async def test_failure_cleanup_and_sanitized_evidence(self):
        v,ready=await self.exercise('failure');self.assertEqual(v['execution'],'FAILED');self.assertFalse(ready)
    async def test_independent_deadline_cleanup(self):
        v,ready=await self.exercise('timeout');self.assertEqual(v['execution'],'TIMED_OUT');self.assertFalse(ready)
    async def test_unconfirmed_cleanup_prevents_marker(self):
        v,ready=await self.exercise('success','UNCONFIRMED');self.assertFalse(ready)
    async def test_h200_terminal_task_gate(self):
        backend=b.Backend()
        for config,expected in [({'gpu_type':'H200','count':1},'STOPPED'),({'gpu_type':'H200'},'UNCONFIRMED'),({'gpu_type':'CPU'},'UNCONFIRMED')]:
            backend.observed={'terminal_tasks':{'ta-SYNTHETIC':{'info':{'gpu_type':config['gpu_type'],'gpu_config':config}}}}
            with patch.object(b.PreviousBackend,'status',AsyncMock(return_value='STOPPED')):
                self.assertEqual(await backend.status(),expected)


class SdkTests(unittest.TestCase):
    def test_function_definition_exact_resource_and_mount_contract(self):
        p=c.make_plan();image=Mock();image.add_local_file.return_value=image
        app=Mock();app.function.return_value=lambda fn:fn
        modal=S(Image=S(from_id=Mock(return_value=image)),App=Mock(return_value=app))
        volume=object();b.define(modal,p,'synthetic','/synthetic',volume)
        kw=app.function.call_args.kwargs
        self.assertEqual((kw['gpu'],kw['cpu'],kw['memory']),('H200:1',(4,4),(262144,262144)))
        for k,v in dict(timeout=900,startup_timeout=120,retries=0,min_containers=0,max_containers=1,
            single_use_containers=True,include_source=False,serialized=False,secrets=[],block_network=True).items():self.assertEqual(kw[k],v)
        self.assertIs(kw['volumes']['/models'],volume)
        self.assertEqual(image.add_local_file.call_count,5)
        for call in image.add_local_file.call_args_list:self.assertIs(call.kwargs['copy'],False)
    def test_sdk_gpu_parser_and_read_only_volume_mount(self):
        from importlib.metadata import version
        from modal._utils.function_utils import parse_gpu_config
        from modal.volume import _Volume,_volume_to_mount_proto
        from modal_proto import api_pb2 as pb
        self.assertEqual(version('modal'),'1.7.0')
        cfg=parse_gpu_config('H200:1');self.assertEqual(cfg.gpu_type,'H200');self.assertEqual(cfg.count,1)
        volume=_Volume._new_hydrated(c.VOLUME_ID,S(),pb.VolumeMetadata(name=c.VOLUME,version=pb.VOLUME_FS_VERSION_V2),skip_reload=True)
        volume=volume.with_mount_options(read_only=True)
        self.assertTrue(volume._mount_options.read_only)
        mount=_volume_to_mount_proto('/models',volume)
        self.assertTrue(mount.read_only);self.assertEqual(mount.volume_id,c.VOLUME_ID)


class StartupTests(unittest.TestCase):
    def exercise(self,ambiguous=False):
        from modal.client import _Client
        from modal._utils.async_utils import synchronizer
        from modal_proto import api_pb2 as pb
        p=c.make_plan();seen=[]
        async def owner():
            responses=dict(WorkspaceNameLookup=S(username='nitish-70583'),
                EnvironmentList=S(items=[S(name='main',current_concurrent_gpus=0,current_concurrent_tasks=0)]),
                ImageFromId=S(image_id=c.IMAGE,metadata=S(image_builder_version='2026.10',python_version_info='Python 3.11.18 (SYNTHETIC)')),
                DictGetOrCreate=S(dict_id='di-SYNTHETIC'),DictUpdate=S(created=True),
                VolumeGetById=pb.VolumeGetByIdResponse(volume_id=c.VOLUME_ID,metadata=pb.VolumeMetadata(name=c.VOLUME,version=pb.VOLUME_FS_VERSION_V2)))
            stub=S()
            for name,value in responses.items():
                async def call(q,*,retry,timeout,name=name,value=value):
                    seen.append(name);self.assertIsNone(retry);self.assertEqual(timeout,10)
                    if name=='VolumeGetById' and ambiguous:raise RuntimeError('SYNTHETIC')
                    return value
                setattr(stub,name,call)
            import modal
            context=S(__aenter__=AsyncMock(),__aexit__=AsyncMock())
            app=S(run=S(aio=lambda **kw:context));backend=b.Backend()
            with patch.object(_Client,'from_env',AsyncMock(return_value=S(_stub=stub,_cancellation_context_event_loop=asyncio.get_running_loop()))),\
                 patch.object(b,'define',return_value=(app,S(object_id='fu-SYNTHETIC'),S(object_id=c.IMAGE))) as define:
                try:
                    if ambiguous:
                        with self.assertRaises(RuntimeError):await backend.start(p,'synthetic',time.time()+870)
                        define.assert_not_called();self.assertIsNone(backend.identity()['volume_read_only'])
                    else:
                        await backend.start(p,'synthetic',time.time()+870)
                        self.assertIs(define.call_args.args[-1],backend.models)
                        self.assertIsInstance(backend.models,modal.Volume)
                        self.assertTrue(backend.identity()['volume_read_only'])
                        self.assertEqual(backend.identity()['volume_mount_path'],'/models')
                        self.assertLess(seen.index('DictUpdate'),seen.index('VolumeGetById'))
                finally:
                    if backend.source:backend.source.cleanup()
        synchronizer.create_blocking(owner)()
        self.assertEqual(seen.count('VolumeGetById'),1)
    def test_owner_loop_hydrates_read_only_snapshot_once(self):self.exercise()
    def test_uncertain_volume_lookup_never_dispatches_or_retries(self):self.exercise(True)


class RemoteTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self,created):
        from modal.client import _Client
        p=c.make_plan();client=S(is_closed=lambda:False);real=Path
        def path(s):return c.ROOT/'stage4' if s=='/opt/stage4' else real(s)
        rpc=AsyncMock(side_effect=[S(dict_id='di-SYNTHETIC'),S(created=created)])
        with patch.object(_Client,'_client_from_env',client),patch.object(_Client,'from_env',AsyncMock()) as fresh,\
             patch.object(remote,'_rpc_on_owner_loop',rpc),patch.object(remote,'Path',side_effect=path),\
             patch.object(remote,'bounded',return_value={'SYNTHETIC':'LOAD_ONLY'}) as child:
            if created:
                value=await remote.prepare(p,'synthetic',time.time()+100)
                self.assertEqual(value['load'],{'SYNTHETIC':'LOAD_ONLY'})
                self.assertEqual(child.call_args.args[0][:4],['python3','-B','-m','stage4.loader'])
                self.assertLessEqual(child.call_args.args[1],70)
            else:
                with self.assertRaisesRegex(ValueError,'BODY_CLAIM'):await remote.prepare(p,'synthetic',time.time()+100)
                child.assert_not_called()
            fresh.assert_not_called();self.assertEqual(rpc.await_count,2)
    async def test_cached_client_single_child_and_deadline(self):await self.exercise(True)
    async def test_body_replay_prevents_child(self):await self.exercise(False)


if __name__=='__main__':unittest.main()
