"""CPU-only validation of the new benchmark instrumentation."""
import ast
import asyncio
import hashlib
import json
from pathlib import Path
from statistics import median
import sys
import tempfile
from time import perf_counter_ns
import unittest
from unittest.mock import patch

from stage5 import core as c
from stage5 import profile_runner
from stage5.media import CHUNK, OUTPUTS, RUNNER, RUNNER_SHA
from stage5.profile_runner import PIPELINE_SHA, TIMING_SCHEMA, PhaseTimer, timed_sources
from stage5.retrieve import check_manifest, receive

PIPELINE_FILE = Path(RUNNER).parent/'longcat_video/pipeline_longcat_video_avatar.py'


class FakeCuda:
    """Independent controllable event time and synchronization tracking."""

    def __init__(self):
        self.ms = 0
        self.sync_count = 0
        self.event_count = 0
        self.stream = object()

    def current_stream(self):
        return self.stream

    def Event(self, enable_timing):
        assert enable_timing
        self.event_count += 1
        device = self

        class Event:
            def record(self, stream):
                assert stream is device.stream
                self.stamp = device.ms

            def elapsed_time(self, end):
                assert device.sync_count == 1
                return end.stamp - self.stamp

        return Event()

    def synchronize(self):
        self.sync_count += 1


def phases(timer, advance=lambda: None):
    for name in ('model_load', 'audio_conditioning'):
        timer.begin(name)
        advance()
        timer.end(name)
    for n in range(1, 5):
        timer.start_segment(n)
        advance()
        timer.end('conditioning')
        timer.begin('denoising')
        for _ in range(8):
            advance()
            timer.step_completed()
        timer.end('denoising')
        timer.begin('vae_decode')
        advance()
        timer.end('vae_decode')
    timer.begin('native_encode')
    advance()
    timer.end('native_encode')


class TimingTests(unittest.TestCase):
    def test_wall_and_cuda_units_are_independent_and_one_barrier(self):
        fake = FakeCuda()
        host_ns = 0
        def advance():
            nonlocal host_ns
            host_ns += 75_000_000
            fake.ms += 20
        timer = PhaseTimer(fake, lambda: host_ns)
        phases(timer, advance)
        self.assertEqual(fake.sync_count, 0)
        result = timer.finish()
        self.assertEqual(fake.sync_count, 1)
        self.assertEqual(fake.event_count, 24)
        self.assertEqual(result['shared']['model_load']['wall_seconds'], .075)
        for segment in result['segments']:
            self.assertEqual(segment['denoising_steps'], 8)
            self.assertEqual(segment['denoising'],dict(wall_seconds=.6,cuda_seconds=.16))
            self.assertEqual(segment['vae_decode'],dict(wall_seconds=.075,cuda_seconds=.02))
            self.assertEqual(segment['conditioning'],dict(wall_seconds=.075,cuda_seconds=.02))

    def test_missing_steps_and_changed_stream_fail_closed(self):
        fake = FakeCuda()
        timer = PhaseTimer(fake)
        phases(timer)
        timer.steps[2] -= 1
        with self.assertRaisesRegex(ValueError, 'PROFILE_INCOMPLETE'):
            timer.finish()
        self.assertEqual(fake.sync_count, 0)
        timer = PhaseTimer(fake)
        timer.start_segment(1)
        fake.stream = object()
        with self.assertRaisesRegex(ValueError, 'PROFILE_CUDA_STREAM_CHANGED'):
            timer.end('conditioning')

    def test_cpu_bookkeeping_overhead(self):
        # A fake CUDA implementation with a narrow fixed cost measures Python
        # bookkeeping only. Real driver/event overhead needs the GPU run.
        class FastFakeCuda:
            class Event:
                def __init__(self, enable_timing):
                    pass
                def record(self, stream):
                    pass
                def elapsed_time(self, end):
                    return 1
            def current_stream(self):
                return 0
            def synchronize(self):
                pass

        samples = []
        for _ in range(5):
            start = perf_counter_ns()
            for _ in range(2000):
                timer = PhaseTimer(FastFakeCuda())
                phases(timer)
                timer.finish()
            samples.append((perf_counter_ns()-start)/2000/1e6)
        print('CPU bookkeeping median ms per full four-segment profile:', round(median(samples),4))
        self.assertLess(median(samples), 10)


class SourceTests(unittest.TestCase):
    def test_exact_pinned_sources_compile_and_original_ast_is_unchanged(self):
        originals = [Path(RUNNER).read_bytes(),PIPELINE_FILE.read_bytes()]
        self.assertEqual([hashlib.sha256(b).hexdigest() for b in originals],[RUNNER_SHA,PIPELINE_SHA])
        start = perf_counter_ns()
        modified = timed_sources(*originals)
        for src in modified:
            compile(src,'profile-source','exec')
        print('Build and compile both verified source overlays ms:',round((perf_counter_ns()-start)/1e6,2))
        for i, src in enumerate(modified):
            original = originals[i].decode()
            stripped = ''.join(line for line in src.splitlines(keepends=True)
                               if not line.lstrip().startswith('_stage5_timing.'))
            self.assertEqual(stripped,original)
            # If insertion changed the AST ownership of any original line
            # (e.g. a block now has the wrong indentation), fail before GPU.
            class RemoveTiming(ast.NodeTransformer):
                def visit_Expr(self, node):
                    call = node.value
                    if (isinstance(call,ast.Call) and isinstance(call.func,ast.Attribute)
                        and isinstance(call.func.value,ast.Name) and call.func.value.id=='_stage5_timing'):
                        return None
                    return node
            self.assertEqual(ast.dump(RemoveTiming().visit(ast.parse(src))),ast.dump(ast.parse(original)))
        print('Verify hashes, build overlays, check ASTs and compile both sources ms:',round((perf_counter_ns()-start)/1e6,2))
        altered = originals[1]+b'\n'
        with self.assertRaisesRegex(ValueError,'PROFILE_SOURCE_CHECKSUM_MISMATCH'):
            timed_sources(originals[0],altered)

    def test_wrapper_preserves_script_arguments_and_normal_import_order(self):
        class Timer:
            def finish(self):
                return {'finished':True}

        name = 'local_profile_test_pipeline'
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            runner, pipeline, output = (root/'runner.py',root/(name+'.py'),root/'timings.json')
            runner.write_text('original runner',encoding='utf8')
            pipeline.write_text('raise AssertionError("unprofiled source executed")',encoding='utf8')
            runner_overlay = (
                'import sys\n'
                'assert sys.argv[1:] == ["--seed", "42"]\n'
                'assert __file__ == sys.argv[0]\n'
                'assert __name__ == "__main__" and __package__ is None\n'
                f'assert {name!r} not in sys.modules\n'
                f'from {name} import timing\n'
                'assert timing is _stage5_timing\n'
            )
            pipeline_overlay = 'timing = _stage5_timing\n'
            argv = ['wrapper', str(output), '--seed', '42']
            with patch.object(sys,'argv',argv), patch.multiple(profile_runner,RUNNER=str(runner),
                    PIPELINE=name,PhaseTimer=Timer), patch.object(profile_runner,'timed_sources',
                    return_value=(runner_overlay,pipeline_overlay)) as overlay:
                try:
                    profile_runner.run(output)
                    self.assertIs(sys.argv,argv)
                    self.assertEqual(overlay.call_args.args,(runner.read_bytes(),pipeline.read_bytes()))
                finally:
                    sys.modules.pop(name,None)
            self.assertTrue(json.loads(output.read_text())['finished'])

    def test_profile_plan_retains_full_configuration_and_has_distinct_approval(self):
        plan,_ = c.make_plan()
        original = c.read(c.ORIGINAL/'outputs'/c.ORIGINAL_CLAIM/'plan.json')
        for key in ('baseline','delivery','profile','storage','image_id','scope','pricing','budget','max_gross_usd'):
            self.assertEqual(plan[key],original[key])
        self.assertNotEqual(plan['fingerprint'],original['fingerprint'])
        self.assertEqual(plan['profiling']['original_plan_fingerprint'],original['fingerprint'])
        request = c.pending(plan)
        self.assertIs(request['approved'],False)
        self.assertTrue(request['authorization_id'].startswith(c.AUTH_PREFIX))
        with self.assertRaisesRegex(c.Blocked,'APPROVED_INPUTS_REQUIRED'):
            c.validate_authorization(plan,request)


class TransferTests(unittest.IsolatedAsyncioTestCase):
    async def test_receipt_and_local_transfer_time_with_controlled_clock(self):
        key = 'a'*64
        plan=dict(files=40,bytes=100,manifest_fingerprint='f'*64,fingerprint='e'*64,
                  storage=dict(volume_id='vo-Offline'),image_id='im-Offline')
        data=b'x'*(CHUNK+10)
        files={name:dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest()) for name in OUTPUTS}
        audio_video=dict(height=1248,fps=25,frames=300,audio_decoded=True,audio_seconds=12.0,av_start_delta_seconds=0)
        span = dict(wall_seconds=0.2,cuda_seconds=0.15)
        profile=dict(schema=TIMING_SCHEMA,runner_sha256=RUNNER_SHA,pipeline_sha256=PIPELINE_SHA,
                     timed_runner_sha256='a'*64,timed_pipeline_sha256='b'*64,
                     shared={name:dict(wall_seconds=1) for name in ('model_load','audio_conditioning','native_encode')},
                     final_cuda_sync_seconds=0,unattributed_runner_wall_seconds=0.1,
                     native_validation_seconds=1,delivery_remux_seconds=1,
                     delivery_validation_and_output_hash_seconds=1,
                     segments=[dict(index=i,denoising_steps=8,conditioning=span,denoising=span,vae_decode=span)
                               for i in range(1,5)])
        metrics=dict(technical='PASS',creative_review='UNREVIEWED',files=files,profile=profile,
                     native=dict(audio_video,width=736),delivery=dict(audio_video,width=702),
                     verification=dict(schema='longcat.models.v1',verified=True,files=40,bytes=100,
                                       manifest_fingerprint=plan['manifest_fingerprint']))
        malformed = dict(metrics,profile=dict(profile,delivery_remux_seconds=float('nan')))
        with self.assertRaisesRegex(ValueError,'INCOMPLETE_OR_UNBOUND_PROFILE_RECEIPT'):
            check_manifest(malformed,plan)
        async def stream():
            yield dict(kind='started',task_id='ta-Local',claim_key=key,plan_fingerprint=plan['fingerprint'])
            yield dict(kind='manifest',metrics=metrics)
            for name in OUTPUTS:
                yield dict(kind='chunk',name=name,offset=0,bytes=data[:CHUNK])
                yield dict(kind='chunk',name=name,offset=CHUNK,bytes=data[CHUNK:])
            yield dict(kind='complete',task_id='ta-Local')
        fake_clock=iter([10,11,12,13,14,15,16,17,18,19])
        with tempfile.TemporaryDirectory() as d, patch('stage5.retrieve.perf_counter', lambda:next(fake_clock)):
            root=Path(d)
            receipt=await receive(stream(),root,plan,key,set())
            timing=json.loads((root/'transfer-timings.json').read_text())
            self.assertEqual(receipt['metrics']['profile'],profile)
            self.assertEqual(timing['first_to_last_chunk_seconds'],6)
            self.assertEqual(timing['complete_stream_to_publish_seconds'],1)
            for item in timing['files'].values():
                self.assertEqual(item['first_to_last_chunk_seconds'],2)
                self.assertEqual(item['local_write_and_verify_seconds'],2)
            for name in OUTPUTS:
                self.assertEqual((root/'video'/name).read_bytes(),data)
