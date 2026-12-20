"""Targeted CPU validation for the isolated dual-rank benchmark."""

import ast
import asyncio
from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from stage5 import backend, core, ranks
from stage5.cp_runner import cp_sources
from stage5.evaluate import compare_rgb
from stage5.media import RUNNER, runner_command
from stage5.profile_runner import PIPELINE, timed_sources
from stage5.retrieve import check_rank_receipt


class SourceTests(unittest.TestCase):
    def test_only_rendezvous_transport_and_vae_entry_change(self):
        runner_path = Path(RUNNER)
        pipeline_path = runner_path.parent/(PIPELINE.replace('.','/')+'.py')
        raw = runner_path.read_bytes(), pipeline_path.read_bytes()
        original_runner, original_pipeline = timed_sources(*raw)
        runner, pipeline = cp_sources(*raw)
        for src in (runner,pipeline):
            compile(src,'verified-cp-source','exec')

        def runner_body(src):
            fn, = (n for n in ast.parse(src).body if isinstance(n,ast.FunctionDef) and n.name=='generate')
            return fn.body

        before = runner_body(original_runner)
        after = runner_body(runner)
        changes = [(old,new) for old,new in zip(before,after,strict=True)
                   if ast.dump(old)!=ast.dump(new)]
        self.assertEqual(len(changes),2)
        original_init, new_init = changes[0]
        self.assertTrue(ast.unparse(original_init).startswith('dist.init_process_group('))
        self.assertEqual(ast.unparse(new_init),'_stage5_cp.initialize()')
        original_audio, new_audio = changes[1]
        self.assertEqual(ast.dump(original_audio.test),ast.dump(new_audio.test))
        self.assertEqual([ast.dump(x) for x in original_audio.body[:-1]],
                         [ast.dump(x) for x in new_audio.body[:-1]])
        self.assertEqual(ast.unparse(new_audio.body[-1]),
                         'full_audio_emb = _stage5_cp.share_audio(full_audio_emb)')
        self.assertEqual(ast.unparse(new_audio.orelse[0]),
                         'full_audio_emb = _stage5_cp.share_audio(None)')

        def tree_without_decoder(src):
            tree = ast.parse(src)
            decoder, = (n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef)
                        and n.name=='_decode_video_latents')
            body = decoder.body
            decoder.body = [ast.Pass()]
            return ast.dump(tree),body

        old_tree, old_decoder = tree_without_decoder(original_pipeline)
        new_tree, new_decoder = tree_without_decoder(pipeline)
        self.assertEqual(old_tree,new_tree)
        self.assertIn('self.vae.decode(latents, return_dict=False)[0]',ast.unparse(old_decoder[1]))
        self.assertEqual(ast.unparse(new_decoder[0]),'return _stage5_cp.decode(self, latents)')
        with self.assertRaisesRegex(ValueError,'PROFILE_SOURCE_CHECKSUM_MISMATCH'):
            cp_sources(raw[0],raw[1]+b'\n')


class PlanTests(unittest.TestCase):
    def test_profile_a_reused_and_old_authorization_rejected(self):
        a = core.read(core.A_DIR/'plan.json')
        plan,_ = core.make_plan()
        for key in ('baseline','delivery','pricing','storage','scope','image_id','runtime_fingerprint',
                    'manifest_sha256','ffmpeg_sha256'):
            self.assertEqual(plan[key],a[key])
        self.assertNotEqual(plan['fingerprint'],a['fingerprint'])
        self.assertEqual(plan['profile']['gpu_count'],2)
        self.assertLess(Decimal(plan['budget']['total_usd']),Decimal(plan['max_gross_usd']))
        self.assertEqual(plan['budget']['hourly_usd'],'12.21720')
        plan['operator_inputs']=a['operator_inputs']
        old = core.read(core.A_DIR/'authorization.local.json')
        for unapproved in (old,core.pending(plan)):
            with self.assertRaisesRegex(core.Blocked,'EXACT_STAGE5_APPROVAL_REQUIRED'):
                core.validate_authorization(plan,unapproved)

    def test_modal_170_requests_two_gpus_and_exact_read_only_mount(self):
        import modal
        from modal._utils.async_utils import synchronizer
        from modal_proto import api_pb2 as pb
        from stage4.backend import checked_mount

        plan,_=core.make_plan()
        plan['operator_inputs']={'assets':{'reference.png':{},'speech.wav':{}}}
        metadata=pb.VolumeMetadata(name=plan['storage']['volume'],version=pb.VOLUME_FS_VERSION_V2)
        models=modal.Volume._new_hydrated(plan['storage']['volume_id'],SimpleNamespace(),
                                          metadata,skip_reload=True).with_mount_options(read_only=True)
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for name,source in core.source_mounts().items():
                target=root/name
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(source.read_bytes())
            (root/'media').mkdir()
            for name in plan['operator_inputs']['assets']:
                (root/'media'/name).write_bytes(b'fixture')
            _,fn,image=backend.define(modal,plan,'a'*64,root,models)
            spec=synchronizer._translate_in(fn)._spec_
            self.assertEqual(spec.gpus,'H200:2')
            self.assertIs(spec.volumes['/models'],synchronizer._translate_in(models))
            self.assertTrue(synchronizer._translate_in(fn)._is_generator)
            self.assertIsInstance(image,modal.Image)
            self.assertTrue(checked_mount(models,plan['storage']).read_only)

    def test_termination_requires_provider_count_two(self):
        worker=backend.Backend({},Path('.'))
        info={'gpu_type':'H200','gpu_config':{'gpu_type':'H200','count':1}}
        worker.observed={'terminal_tasks':{'fixture':{'info':info}}}
        with patch.object(backend.LifecycleBackend,'status',new_callable=AsyncMock,return_value='STOPPED'):
            self.assertEqual(asyncio.run(worker.status()),'UNCONFIRMED')
            info['gpu_config']['count']=2
            self.assertEqual(asyncio.run(worker.status()),'STOPPED')


class RankTests(unittest.TestCase):
    def test_only_context_size_changes_in_runner_command(self):
        original = runner_command(Path('/job'),'/python')
        expected = original[:]
        position=expected.index('--context_parallel_size')+1
        expected[position]='2'
        self.assertEqual(ranks.cp_command(original),expected)
        self.assertEqual(original[position],'1')
        self.assertEqual(ranks.rank_command(expected,Path('/job/timing'))[6:],expected[4:])

    def test_real_two_process_cpu_collectives_keep_shape_dtype_and_full_frame(self):
        program = '''
import json,os,sys
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
import torch
from stage5.cp_runner import ContextParallel, PARALLEL

torch.set_num_threads(1)
rank=int(os.environ['RANK'])
assert int(os.environ['LOCAL_RANK'])==rank and os.environ['WORLD_SIZE']=='2'
rendezvous=Path(os.environ['LONGCAT_CP_RENDEZVOUS'])
torch.distributed.init_process_group('gloo',init_method=rendezvous.as_uri(),rank=rank,
                                     world_size=2,timeout=timedelta(seconds=20))
try:
    cp=ContextParallel(torch,rank,rendezvous,collectives=torch.distributed)
    expected=torch.arange(30,dtype=torch.bfloat16).reshape(2,5,3)
    audio=cp.share_audio(expected if rank==0 else None)
    assert audio.dtype==torch.bfloat16 and torch.equal(audio,expected)
    # Use reduced spatial dimensions and the same 93-frame full tensor.
    PARALLEL['native_geometry']=[8,8]
    latents=torch.arange(20).reshape(1,1,5,2,2)
    decoded=torch.arange(1*3*93*8*8,dtype=torch.float32).reshape(1,3,93,8,8).transpose(-1,-2)
    calls=[]
    def decode(full,return_dict):
        assert rank==0 and full is latents and return_dict is False
        calls.append(1)
        return (decoded,)
    pipeline=SimpleNamespace(vae=SimpleNamespace(decode=decode))
    for _ in range(4):
        assert torch.equal(cp.decode(pipeline,latents),decoded)
    assert len(calls)==(4 if rank==0 else 0)
    Path(sys.argv[1]).write_text(json.dumps(dict(rank=rank,decodes=cp.decodes,
                                               process_group=os.getpgrp())))
finally:
    torch.distributed.destroy_process_group()
'''
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(ranks,'rank_command',side_effect=lambda _,p: [sys.executable,'-B','-c',program,str(p)]):
                env = dict(os.environ,GLOO_SOCKET_IFNAME='lo')
                results = ranks.run_ranks([],env,Path(folder),35)
            for rank,path in enumerate(results):
                value=json.loads(path.read_text())
                self.assertEqual(value['rank'],rank)
                self.assertEqual(value['process_group'],os.getpgrp())
                self.assertEqual(len(value['decodes']),4)
                self.assertIs(value['decodes'][0]['decoded_here'],rank==0)

    def test_rank_failure_stops_peer_and_timeout_reaps_both(self):
        program = '''
from pathlib import Path
import os,sys,time
rank=os.environ['RANK']
Path(f'pid{rank}').write_text(str(os.getpid()))
if sys.argv[1]=='fail' and rank=='1':
    while not Path('pid0').exists():
        time.sleep(.03)
    raise RuntimeError('Synthetic failure')
time.sleep(60)
'''
        for mode,pattern,deadline in [('fail','RUNNER_FAILED_EXIT_1_RANK_1',12),
                                      ('wait','CP_RANK_DEADLINE_EXCEEDED',2)]:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as folder:
                root=Path(folder)
                start=time.monotonic()
                with patch.object(ranks,'rank_command',return_value=[sys.executable,'-B','-c',program,mode]):
                    with self.assertRaisesRegex(ValueError,pattern):
                        ranks.run_ranks([],os.environ,root,deadline)
                self.assertLess(time.monotonic()-start,15)
                for rank in (0,1):
                    with self.assertRaises(ProcessLookupError):
                        os.kill(int((root/f'pid{rank}').read_text()),0)

    def test_missing_rank_decode_and_rank1_decode_are_rejected(self):
        from stage5.profile_runner import PIPELINE_SHA, RUNNER_SHA, TIMING_SCHEMA

        span=dict(wall_seconds=1.0,cuda_seconds=0.9)
        receipt=dict(rank=1,world_size=2,decoder='rank0_full_frame_broadcast',
                     decodes=[dict(shape=[1,3,93,1248,736],dtype='torch.bfloat16',
                                   decoded_here=False) for _ in range(4)])
        profile=dict(schema=TIMING_SCHEMA,runner_sha256=RUNNER_SHA,pipeline_sha256=PIPELINE_SHA,
                     timed_runner_sha256='a'*64,timed_pipeline_sha256='b'*64,
                     context_parallel=receipt, shared={'model_load':{'wall_seconds':1}},
                     segments=[dict(index=i,denoising_steps=8,conditioning=span,
                                    denoising=span,vae_decode=span) for i in range(1,5)],
                     final_cuda_sync_seconds=0)
        check_rank_receipt(profile,1)
        bad=deepcopy(profile)
        bad['context_parallel']['decodes'][2]['decoded_here']=True
        with self.assertRaisesRegex(ValueError,'INCOMPLETE_OR_UNBOUND_PROFILE'):
            check_rank_receipt(bad,1)
        receipt['decodes'].pop()
        with self.assertRaisesRegex(ValueError,'INCOMPLETE_OR_UNBOUND_PROFILE'):
            check_rank_receipt(profile,1)


class MetricTests(unittest.TestCase):
    def test_rgb_screen_identical_finite_error_and_dropped_frame(self):
        import numpy as np

        source = np.zeros((4,4,3),dtype=np.uint8)
        copy = compare_rgb([source], [source.copy()])
        self.assertIsNone(copy['pooled_rgb_psnr_db'])
        self.assertTrue(copy['identical_rgb'])
        self.assertTrue(copy['rgb_screen_pass'])
        self.assertFalse(compare_rgb([source],[np.full_like(source,50)])['rgb_screen_pass'])
        with self.assertRaises(ValueError):
            compare_rgb([source,source],[source])
