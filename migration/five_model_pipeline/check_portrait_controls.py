"""Offline integration checks. Run with the pinned WSL Python and the prepared private job."""
import argparse
import ast
import json
import math
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np
import PIL.Image
import torch
from diffusers.utils import load_image
from diffusers.video_processor import VideoProcessor

import adapters
import longcat15 as lc
import pipeline as p
from production import ROOT
import source_trial as trial


BASE = ROOT/'operator-input/fitness-001-first-video'
DIR = BASE.parent/trial.TRIAL
SOURCE = Path(sys.prefix).parent/'rootfs/opt/LongCat-Video'
RUNNER = SOURCE/'run_demo_avatar_single_audio_to_video.py'
PIPE = SOURCE/'longcat_video/pipeline_longcat_video_avatar.py'


def methods(source, names, bindings):
    nodes = [node for node in ast.walk(ast.parse(source))
             if isinstance(node, ast.FunctionDef) and node.name in names]
    if len(nodes) != len(names):
        raise AssertionError('unexpected upstream methods')
    exec(compile(ast.Module(nodes, []), '<local pinned methods>', 'exec'), bindings)


class PortraitControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.job = p.read(DIR/'video-job.json')
        cls.wav = Path(cls.job['local_paths']['speech'])
        cls.photo = Path(cls.job['local_paths']['portrait'])
        cls.runner, cls.pipeline = trial.conditioned_sources(RUNNER.read_bytes(), PIPE.read_bytes())

    def test_identity_delivery_and_no_approval(self):
        self.assertEqual(self.job, trial.candidate(BASE))
        previous = p.read(BASE/'video-job.json')
        for field in ('portrait','character_id','identity_revision','speech','dialogue','delivery','timeline'):
            self.assertEqual(previous['inputs'][field], self.job['inputs'][field])
        self.assertEqual(self.job['fresh_qwen_speech'], previous['fresh_qwen_speech'])
        self.assertEqual(self.job['runtime'], previous['runtime'])
        self.assertFalse(self.job['execution_authorized'] or self.job['approved'] or self.job['corrections'])
        self.assertEqual(self.job['creative_review'], 'UNREVIEWED')
        delivery = lc.delivery_command('ffmpeg', 'native', self.wav, 'delivery')
        self.assertEqual(Path(delivery[delivery.index('native')+2]), self.wav)
        self.assertIn('1:a:0', delivery)
        with self.assertRaises(ValueError):
            trial.admission(DIR, p.read(BASE.parent/'fitness-001-source-trial/video-job.json'), {})
        with self.assertRaises(ValueError):
            adapters.authorize_worker(self.job, self.job['runtime'], p.read(BASE/'authorization.json'))

    def test_pinned_runtime_and_overlay(self):
        with patch.object(lc.media, 'RUNNER', str(RUNNER)):
            trial.check_runner(lc, self.job)
        self.assertEqual(self.pipeline, lc.cp_runner.cp_sources(RUNNER.read_bytes(), PIPE.read_bytes())[1])
        with self.assertRaises(ValueError):
            trial.conditioned_sources(RUNNER.read_bytes()+b' ', PIPE.read_bytes())
        self.assertEqual(len(self.job['recipe']['segments']), lc.SEGMENTS)

    def test_reference_bucket_and_pixels(self):
        image = load_image(str(self.photo))
        crop = trial.portrait(image, self.job['recipe']['framing'])
        np.testing.assert_array_equal(np.asarray(crop), np.asarray(image)[0:780,268:728])
        env = {}
        buckets = SOURCE/'longcat_video/utils/bukcet_config.py'
        exec(compile(buckets.read_bytes(), str(buckets), 'exec'), env)
        methods(self.pipeline, {'get_condition_shape'}, env)
        h,w = env['get_condition_shape'](None, crop, '720p', 32)
        self.assertEqual((h,w), (1248,736))
        tensor = VideoProcessor(vae_scale_factor=8).preprocess(crop, height=h, width=w, resize_mode='crop')
        self.assertEqual(tuple(tensor.shape), (1,3,1248,736))
        self.assertTrue(torch.isfinite(tensor).all())
        with self.assertRaises(ValueError):
            trial.portrait(crop, trial.FRAMING)

    def test_pause_selection_follows_waveform(self):
        voice, rate = trial.clean_speech(self.wav)
        self.assertEqual((len(voice),rate), (240000,16000))
        segments = trial.directions(self.wav, 'scene')
        self.assertEqual([x['quiet'] for x in segments], [False]*4+[True])
        self.assertEqual([i for x in segments for i in range(x['start'],x['stop'])], list(range(375)))
        self.assertTrue(voice[320*640:331*640].any())
        self.assertFalse(voice[331*640:].any())
        # A different script with very quiet speech late in the clip must not inherit the hold.
        probe = np.zeros_like(voice)
        probe[367*640] = 1e-6
        with patch.object(trial, 'clean_speech', return_value=(probe,rate)):
            self.assertEqual([s['quiet'] for s in trial.directions(None, 'scene')], [True]*4+[False])

    def test_actual_adapter_schedule(self):
        env = {}
        dit = SOURCE/'longcat_video/modules/avatar/longcat_video_dit_avatar.py'
        methods(dit.read_bytes(), {'enable_lora_mix','set_lora_mix_step'}, env)
        model = SimpleNamespace(lora_dict={'dmd':Mock(),'opsd':Mock()},enable_loras=Mock())
        model.set_lora_mix_step = lambda n: env['set_lora_mix_step'](model,n)
        cfg = self.job['options']
        env['enable_lora_mix'](model, 'dmd','opsd',cfg['mix_alpha'],cfg['mix_steps'])
        for _ in range(5):
            for i in range(8):
                model.set_lora_mix_step(i)
                model.lora_dict['dmd'].set_multiplier.assert_called_with(float(i<5))
                model.lora_dict['opsd'].set_multiplier.assert_called_with(float(i>=5))

    def test_original_demo_control_flow(self):
        # Execute only the parser and control flow. All model, GPU, network and encoding
        # entry points below are local doubles. Never import the model constructors.
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            data = dict(cond_image=str(self.photo), cond_audio={'person1':str(self.wav)},
                        prompt=self.job['inputs']['prompt'])
            (work/'input.json').write_text(json.dumps(data))
            args = lc.command(work, sys.executable)
            with patch.object(lc, 'run_local_ranks') as launch:
                trial.masked_ranks(args,work,60)
                cli = launch.call_args.args[0]
                self.assertTrue(launch.call_args.kwargs['portrait_controls'])
            self.assertEqual(args[args.index('--mask_frame_range')+1], '0')
            self.assertEqual(args[args.index('--mix_steps')+1], '4')
            env = dict(argparse=argparse, Path=Path, os=os, json=json, math=math,
                       np=np, PIL=PIL, load_image=load_image, print=Mock())
            methods(self.runner, {'generate','_parse_args'}, env)
            with patch.object(sys, 'argv', cli[3:]):
                flags = env['_parse_args']()
            self.assertEqual((flags.model_type,flags.mix_steps,flags.mask_frame_range,
                              flags.context_parallel_size),('avatar-v1.6',5,3,2))
            self.assertFalse(flags.use_fp8 or flags.use_int8)
            pipe, cp, save = Mock(), Mock(), Mock()
            cp.get_cp_rank.return_value = 0
            cp.get_cp_size.return_value = 2
            dist = Mock()
            dist.get_rank.return_value = 0
            dist.get_world_size.return_value = 2
            fake_torch = Mock(wraps=torch)
            fake_torch.cuda = Mock()
            fake_torch.cuda.device_count.return_value = 2
            fake_torch.distributed = dist
            fake_torch.Generator = Mock()
            fake_torch.arange = torch.arange
            fake_torch.clamp = torch.clamp
            fake_torch.isnan = torch.isnan
            fake_torch.from_numpy = torch.from_numpy
            embeddings = torch.arange(438,dtype=torch.float32)[:,None,None]
            pipe.get_audio_embedding.return_value = embeddings
            fake_cp = Mock()
            fake_cp.share_audio.side_effect = lambda t:t
            for name in ('AutoTokenizer','UMT5EncoderModel','AutoencoderKLWan','FlowMatchEulerDiscreteScheduler',
                         'LongCatVideoAvatarTransformer3DModel','get_audio_encoder','get_audio_feature_extractor'):
                env[name] = Mock()
            env.update(torch=fake_torch,dist=dist,context_parallel_util=cp,_stage5_cp=fake_cp,
                       _stage5_timing=Mock(),LongCatVideoAvatarPipeline=Mock(return_value=pipe),
                       torch_gc=Mock(),save_video_ffmpeg=save)
            result = (np.zeros((1,93,2,2,3)),torch.zeros((1,1,24)))
            pipe.generate_ai2v.return_value = pipe.generate_avc.return_value = result
            # Stub only the demo's explicit .to(local_rank) device transfers.
            def cpu_transfer(t, *args, **kwargs):
                return t
            with patch.dict(os.environ, RANK='0'), patch.object(torch.Tensor, 'to', cpu_transfer), \
                    patch.object(os.path,'isfile',return_value=True):
                env['generate'](flags)
            audio = pipe.get_audio_embedding.call_args
            self.assertEqual(audio.kwargs['sample_rate'],16000)
            self.assertFalse(audio.kwargs['use_loudness_norm'])
            np.testing.assert_array_equal(audio.args[0][:240000],trial.clean_speech(self.wav)[0])
            self.assertFalse(audio.args[0][240000:].any())
            calls = [pipe.generate_ai2v.call_args, *pipe.generate_avc.call_args_list]
            self.assertEqual(len(calls), 5)
            self.assertEqual(calls[0].kwargs['image'].size, (460,780))
            for i,call in enumerate(calls):
                kw = call.kwargs
                self.assertEqual(kw['prompt'],self.job['recipe']['segments'][i]['prompt'])
                self.assertEqual((kw['num_inference_steps'],kw['audio_guidance_scale'],kw['text_guidance_scale']), (8,1,1))
                self.assertEqual(kw['audio_emb'][0,:,2,0,0].tolist(),list(range(80*i,80*i+93)))
                if i:
                    self.assertEqual((kw['ref_img_index'],kw['mask_frame_range']), (10,3))
            save.assert_called_once()
            self.assertEqual(save.call_args.args[2],str(self.wav))
            self.assertEqual(save.call_args.kwargs['fps'],25)


if __name__ == '__main__':
    unittest.main(verbosity=2)
