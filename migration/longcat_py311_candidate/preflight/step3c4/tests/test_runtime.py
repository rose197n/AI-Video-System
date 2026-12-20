"""Synthetic CPU-only contract tests. No SDK calls, model bytes or approvals."""
import asyncio
from copy import deepcopy
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

from preflight.step3c4 import core, models
from preflight.step3c4.audit import audit
from preflight.step3c4.build import build
from preflight.step3c4.controller import run
from preflight.step3c4.modal_backend import ModalBackend


def refresh(plan):
    plan['plan_fingerprint'] = core.plan_fingerprint(plan)
    return plan


def approve(plan, identifier='synthetic-only'):
    return {**core.authorization_template(plan), 'approved': True,
            'authorization_id': identifier, 'operator_evidence': 'SYNTHETIC TEST ONLY'}


def fixture(directory, phase='first'):
    plan = core.make_plan(phase)
    image = directory / 'synthetic.png'
    # Deliberately header-only: admission is not full image decoding/quality.
    image.write_bytes(b'\x89PNG\r\n\x1a\n' + struct.pack('>I', 13) + b'IHDR' +
                      struct.pack('>II', 1080, 1920) + bytes(9))
    speech = directory / 'synthetic.wav'
    with wave.open(str(speech), 'wb') as stream:
        stream.setparams((1, 2, 48000, 0, 'NONE', 'not compressed'))
        stream.writeframes(bytes(576000 * 2))
    plan['operator'] = dict(character_id='fixture', identity_revision='fixture-r1',
                            prompt='SYNTHETIC ONLY', dialogue='Synthetic silence is not speech approval.')
    plan['assets'] = [dict(role=role, asset_id='synthetic-' + role,
                          path=str(path), sha256=core.sha_file(path),
                          approval_evidence='SYNTHETIC TEST ONLY')
                      for role, path in [('image', image), ('speech', speech)]]
    plan['runtime_receipt'] = dict(imports_passed=True, models_verified=True,
                                  commercial_mdx_only=True, no_gpu_build=True,
                                  bundle_sha256=plan['bundle_sha256'],
                                  models_manifest_sha256=plan['models_manifest_sha256'],
                                  image='invalid.example/test@sha256:' + 'a' * 64,
                                  modal_image_id='im-SYNTHETIC',
                                  app_name='synthetic', model_volume='synthetic-models',
                                  output_volume='synthetic-outputs')
    plan['delivery']['crop_approved'] = True
    return refresh(plan)


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='step3c4-test-')
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.plan = fixture(self.dir)

    def blocked(self, code, action):
        with self.assertRaisesRegex(core.Blocked, code):
            action()

    def test_complete_synthetic_plan_admitted(self):
        core.validate(self.plan, generation=True)
        core.check_authorization(self.plan, approve(self.plan))

    def test_templates_never_authorize(self):
        self.assertFalse(core.authorization_template(self.plan)['approved'])
        self.blocked('EXPLICIT_AUTHORIZATION', lambda: core.check_authorization(
            self.plan, core.authorization_template(self.plan)))

    def test_paths_excluded_from_semantic_fingerprint(self):
        other = deepcopy(self.plan)
        other['assets'][0]['path'] = 'Z:/another-machine/image.png'
        other['local']['store'] = 'Z:/cache'
        self.assertEqual(core.plan_fingerprint(other), core.plan_fingerprint(self.plan))

    def test_effective_input_change_changes_fingerprint(self):
        other = deepcopy(self.plan)
        other['operator']['dialogue'] = 'Changed'
        self.assertNotEqual(core.plan_fingerprint(other), core.plan_fingerprint(self.plan))

    def test_baseline_and_resource_changes_rejected(self):
        for section, key, value in [('baseline', 'steps', 3), ('baseline', 'precision', 'int8'),
                                    ('baseline', 'native_width', 512), ('resources', 'ram_gib', 128)]:
            with self.subTest(key=key):
                p = deepcopy(self.plan)
                p[section][key] = value
                self.blocked('BASELINE_OR_RESOURCES', lambda: core.validate(refresh(p)))

    def test_implementation_and_manifest_changes_rejected(self):
        for key, code in [('bundle_sha256', 'IMPLEMENTATION_CHANGED'),
                          ('models_manifest_sha256', 'MODEL_MANIFEST_CHANGED')]:
            p = deepcopy(self.plan)
            p[key] = '0' * 64
            self.blocked(code, lambda: core.validate(refresh(p)))

    def test_stale_plan_rejected(self):
        self.plan['operator']['prompt'] = 'Changed'
        self.blocked('PLAN_FINGERPRINT', lambda: core.validate(self.plan))

    def test_invalid_money_rejected(self):
        for value in ['NaN', 'Infinity', '-1', 3, None]:
            with self.subTest(value=value):
                self.blocked('INVALID_MONEY', lambda: core.amount(value))

    def test_insufficient_budget_rejected(self):
        self.plan['budget_usd'] = '1.00'
        self.blocked('BUDGET_INFEASIBLE', lambda: core.validate(refresh(self.plan)))

    def test_excess_budget_rejected(self):
        self.plan['budget_usd'] = '11.00'
        self.blocked('INVALID_BUDGET', lambda: core.validate(refresh(self.plan)))

    def test_timeout_order_and_nonfinite_rejected(self):
        for key, value, code in [('deadline_s', float('nan'), 'INVALID_TIMEOUT'),
                                 ('deadline_s', 2520, 'INVALID_TIMEOUT_ORDER'),
                                 ('server_timeout_s', True, 'INVALID_TIMEOUT')]:
            p = deepcopy(self.plan)
            p[key] = value
            if value != value:
                # Canonical serialization itself rejects nonfinite inputs.
                with self.assertRaises(ValueError):
                    refresh(p)
            else:
                self.blocked(code, lambda: core.validate(refresh(p)))

    def test_authorization_scope_and_budget_rejected(self):
        for key, value, code in [('phase', 'prepare', 'AUTHORIZATION_MISMATCH'),
                                 ('attempts', 2, 'EXPLICIT_AUTHORIZATION'),
                                 ('max_gross_usd', '9.99', 'BUDGET_NOT_AUTHORIZED'),
                                 ('authorization_id', 'UNRESOLVED', 'AUTHORIZATION_ID_REQUIRED')]:
            a = approve(self.plan)
            a[key] = value
            self.blocked(code, lambda: core.check_authorization(self.plan, a))

    def test_runtime_receipt_cannot_be_missing(self):
        self.plan['runtime_receipt'] = None
        self.blocked('RUNTIME_NOT_VERIFIED', lambda: core.validate(refresh(self.plan), generation=True))

    def test_immutable_image_required(self):
        self.plan['runtime_receipt']['image'] = 'image:latest'
        self.blocked('IMMUTABLE_IMAGE', lambda: core.validate(refresh(self.plan), generation=True))

    def test_generation_requires_prepared_modal_image(self):
        self.plan['runtime_receipt'].pop('modal_image_id')
        self.blocked('PREPARED_MODAL_IMAGE', lambda: core.validate(refresh(self.plan), generation=True))

    def test_asset_approval_and_missing_assets_rejected(self):
        self.plan['assets'][0]['approval_evidence'] = ''
        self.blocked('ASSET_APPROVAL', lambda: core.validate(refresh(self.plan), generation=True))
        self.plan['assets'][0]['approval_evidence'] = 'synthetic'
        Path(self.plan['assets'][0]['path']).unlink()
        self.blocked('ASSET_MISSING', lambda: core.validate(refresh(self.plan), generation=True))

    def test_modified_asset_rejected(self):
        Path(self.plan['assets'][0]['path']).write_bytes(b'changed')
        self.blocked('ASSET_MODIFIED', lambda: core.validate(self.plan, generation=True))

    def test_wrong_speech_duration_rejected(self):
        path = Path(self.plan['assets'][1]['path'])
        with wave.open(str(path), 'wb') as stream:
            stream.setparams((1, 2, 48000, 0, 'NONE', ''))
            stream.writeframes(bytes(48000 * 2))
        self.plan['assets'][1]['sha256'] = core.sha_file(path)
        self.blocked('EXACT_12S', lambda: core.validate(refresh(self.plan), generation=True))

    def test_delivery_crop_requires_explicit_approval(self):
        self.plan['delivery']['crop_approved'] = False
        self.blocked('DELIVERY_APPROVAL', lambda: core.validate(refresh(self.plan), generation=True))

    def test_warm_budget_requires_measured_receipt(self):
        p = fixture(self.dir, 'warm20')
        self.blocked('MEASURED_WARM', lambda: core.validate(p, generation=True))
        p['warm_receipt'] = dict(successful=True, same_runtime=p['bundle_sha256'], elapsed_s=900)
        core.validate(refresh(p), generation=True)

    def test_partial_claim_blocks_reexecution(self):
        key = core.claim(self.dir / 'claims', 'test', 'a')
        (self.dir / 'claims' / (key + '.claimed')).write_bytes(b'{')
        self.blocked('DUPLICATE', lambda: core.claim(self.dir / 'claims', 'test', 'a'))

    def test_concurrent_claim_only_one_winner(self):
        import concurrent.futures
        def attempt(_):
            try:
                core.claim(self.dir / 'claims', 'same', 'a')
                return True
            except core.Blocked:
                return False
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            self.assertEqual(sum(pool.map(attempt, range(8))), 1)

    def test_atomic_interruption_preserves_record(self):
        path = self.dir / 'record.json'
        core.atomic_json(path, {'approved': False})
        with patch('preflight.step3c4.core.os.replace', side_effect=OSError('interrupted')):
            with self.assertRaises(OSError):
                core.atomic_json(path, {'approved': True})
        self.assertEqual(json.loads(path.read_text()), {'approved': False})
        self.assertFalse(list(self.dir.glob('.record-*')))

    def test_locked_project_paths_rejected(self):
        for name in ['library', 'docs', 'preflight/step3c2']:
            self.blocked('LOCKED_PROJECT', lambda: models.isolated_directory(core.ROOT.parents[1] / name))

    def test_prepare_build_rejected_before_subprocess(self):
        p = core.make_plan('prepare')
        with patch('preflight.step3c4.build.subprocess.run') as process:
            self.blocked('EXPLICIT_AUTHORIZATION', lambda: build(p, core.authorization_template(p),
                         self.dir / 'state', self.dir / 'build'))
            process.assert_not_called()


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='step3c4-cas-')
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.data = b'isolated synthetic bytes; NOT A MODEL'
        self.sha = hashlib.sha256(self.data).hexdigest()
        self.spec = {'files': [dict(destination='A/file.dat', sha256=self.sha,
                                    bytes=len(self.data), url='https://invalid.example/fixture')]}
        self.fetches = 0

    def fetch(self, *args):
        self.fetches += 1
        return io.BytesIO(self.data)

    def populate(self, **kwargs):
        return models.populate(self.dir, self.spec, fetch=self.fetch, free_margin=0, **kwargs)

    def test_deduplication_and_restart_reuse(self):
        self.spec['files'].append({**self.spec['files'][0], 'destination': 'B/same.dat'})
        result = self.populate()
        self.assertEqual(result['downloaded_objects'], 1)
        self.assertEqual(self.fetches, 1)
        self.assertTrue(os.path.samefile(self.dir / 'models/A/file.dat', self.dir / 'models/B/same.dat'))
        self.populate()
        self.assertEqual(self.fetches, 1)
        self.assertEqual(models.verify(self.dir, self.spec)['files'], 2)

    def test_modified_model_detected(self):
        self.populate()
        (self.dir / 'models/A/file.dat').write_bytes(b'bad')
        with self.assertRaisesRegex(core.Blocked, 'MODEL_INTEGRITY'):
            models.verify(self.dir, self.spec)
        with self.assertRaisesRegex(core.Blocked, 'CORRUPT_CACHED'):
            self.populate()

    def test_missing_model_detected(self):
        self.populate()
        (self.dir / 'models/A/file.dat').unlink()
        with self.assertRaisesRegex(core.Blocked, 'MODEL_MISSING'):
            models.verify(self.dir, self.spec)

    def test_checksum_failure_never_publishes_ready(self):
        self.data = b'x' * len(self.data)
        with self.assertRaisesRegex(core.Blocked, 'MODEL_CHECKSUM'):
            self.populate()
        self.assertFalse((self.dir / 'models-ready.json').exists())
        self.assertFalse(list(self.dir.rglob('.download-*')))

    def test_oversized_download_rejected(self):
        self.data += b'extra'
        with self.assertRaisesRegex(core.Blocked, 'MODEL_SIZE'):
            self.populate()

    def test_network_failure_not_retried(self):
        calls = []
        def fail(*args):
            calls.append(True)
            raise OSError('synthetic network failure')
        with self.assertRaises(OSError):
            models.populate(self.dir, self.spec, fetch=fail, free_margin=0)
        self.assertEqual(len(calls), 1)
        self.assertFalse((self.dir / 'models-ready.json').exists())
        self.assertFalse(list(self.dir.rglob('.download-*')))

    def test_disk_capacity_gate(self):
        with patch('preflight.step3c4.models.shutil.disk_usage', return_value=SimpleNamespace(free=0)):
            with self.assertRaisesRegex(core.Blocked, 'INSUFFICIENT_MODEL_DISK'):
                self.populate()
        self.assertEqual(self.fetches, 0)

    def test_deadline_gate(self):
        with self.assertRaisesRegex(core.Blocked, 'DOWNLOAD_DEADLINE'):
            self.populate(deadline_s=-1)
        self.assertEqual(self.fetches, 0)

    def test_traversal_and_ambiguous_paths(self):
        for path in ['../escape', '/absolute', 'x/../escape', 'C:/escape', 'x\\y', 'x//y', 'x/./y']:
            with self.subTest(path=path):
                with self.assertRaises(core.Blocked):
                    core.relative_path(path)

    def test_model_download_requires_authorization_before_fetch(self):
        p = core.make_plan('download')
        with self.assertRaisesRegex(core.Blocked, 'EXPLICIT_AUTHORIZATION'):
            models.download(p, core.authorization_template(p), self.dir, self.dir / 'state', fetch=self.fetch)
        self.assertEqual(self.fetches, 0)


class FakeBackend:
    def __init__(self, failure=None):
        self.calls = []
        self.failure = failure

    async def prepare(self, *args):
        self.calls.append('prepare')
        if self.failure == 'prepare':
            raise RuntimeError('SECRET_SENTINEL_MUST_NOT_ESCAPE')

    async def create(self, *args):
        self.calls.append('create')
        if self.failure == 'create':
            raise RuntimeError('response lost after create')

    async def execute(self, *args):
        self.calls.append('execute')
        if self.failure == 'timeout':
            await asyncio.sleep(10)
        if self.failure == 'exception':
            raise RuntimeError('SECRET_SENTINEL_MUST_NOT_ESCAPE')
        return 1 if self.failure == 'exit' else 0

    async def terminate(self, *args):
        self.calls.append('terminate')
        if self.failure == 'termination':
            raise RuntimeError('shutdown unavailable')

    async def status(self, *args):
        self.calls.append('status')
        return 'RUNNING' if self.failure == 'termination' else 'TERMINATED'

    async def retrieve(self, *args):
        self.calls.append('retrieve')
        if self.failure == 'retrieve':
            raise RuntimeError('corrupt output')

    async def billing(self, *args):
        self.calls.append('billing')
        if self.failure == 'settled':
            return dict(scope='attempt', settled=True, gross_usd='11')
        return dict(scope='workspace', settled=False)


class ControllerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='step3c4-controller-')
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.plan = fixture(self.dir)
        self.plan.update(server_timeout_s=1, deadline_s=.15, command_timeout_s=.05)
        refresh(self.plan)
        self.auth = approve(self.plan)

    async def execute(self, backend):
        return await run(self.plan, self.auth, backend, self.dir / 'state', self.dir / 'outputs')

    async def test_success_cleanup_before_retrieval(self):
        backend = FakeBackend()
        result = await self.execute(backend)
        self.assertEqual((result.execution, result.cleanup, result.outputs), ('COMPLETED', 'CONFIRMED', 'VERIFIED'))
        self.assertLess(backend.calls.index('terminate'), backend.calls.index('retrieve'))
        self.assertEqual(result.production_approval, 'UNREVIEWED')
        self.assertEqual(result.billing, 'PENDING_WORKSPACE_AGGREGATE')
        self.assertIsNone(result.actual_cost_usd)

    async def test_exception_and_nonzero_cleanup(self):
        for failure in ['exception', 'exit', 'create']:
            with self.subTest(failure=failure):
                self.auth = approve(self.plan, failure)
                backend = FakeBackend(failure)
                result = await self.execute(backend)
                self.assertEqual(result.execution, 'FAILED')
                self.assertEqual(result.cleanup, 'CONFIRMED')
                self.assertEqual(backend.calls.count('create'), 1)
                self.assertNotIn('retrieve', backend.calls)

    async def test_independent_timeout_cleanup(self):
        backend = FakeBackend('timeout')
        result = await self.execute(backend)
        self.assertEqual(result.execution, 'TIMED_OUT')
        self.assertEqual(result.cleanup, 'CONFIRMED')
        self.assertLess(result.elapsed_s, 2)

    async def test_cancellation_cleanup(self):
        backend = FakeBackend('timeout')
        task = asyncio.create_task(self.execute(backend))
        await asyncio.sleep(.02)
        task.cancel()
        result = await task
        self.assertEqual(result.execution, 'CANCELLED')
        self.assertEqual(result.cleanup, 'CONFIRMED')

    async def test_unconfirmed_shutdown_blocks_retrieval(self):
        backend = FakeBackend('termination')
        result = await self.execute(backend)
        self.assertEqual(result.cleanup, 'UNCONFIRMED')
        self.assertEqual(result.resource, 'RUNNING')
        self.assertNotIn('retrieve', backend.calls)

    async def test_prepare_failure_no_allocation(self):
        backend = FakeBackend('prepare')
        result = await self.execute(backend)
        self.assertEqual(result.resource, 'NOT_CREATED')
        self.assertNotIn('create', backend.calls)

    async def test_output_failure_still_terminated(self):
        result = await self.execute(FakeBackend('retrieve'))
        self.assertEqual(result.outputs, 'FAILED')
        self.assertEqual(result.cleanup, 'CONFIRMED')

    async def test_settled_over_budget_reported(self):
        result = await self.execute(FakeBackend('settled'))
        self.assertEqual(result.billing, 'OVER_BUDGET')
        self.assertEqual(result.actual_cost_usd, '11')

    async def test_duplicate_never_allocates_again(self):
        await self.execute(FakeBackend())
        backend = FakeBackend()
        with self.assertRaisesRegex(core.Blocked, 'DUPLICATE'):
            await self.execute(backend)
        self.assertEqual(backend.calls, [])

    async def test_missing_authorization_before_backend(self):
        self.auth['approved'] = False
        backend = FakeBackend()
        with self.assertRaisesRegex(core.Blocked, 'EXPLICIT_AUTHORIZATION'):
            await self.execute(backend)
        self.assertEqual(backend.calls, [])

    async def test_missing_runtime_before_backend(self):
        self.plan['runtime_receipt'] = None
        refresh(self.plan)
        backend = FakeBackend()
        with self.assertRaisesRegex(core.Blocked, 'RUNTIME_NOT_VERIFIED'):
            await self.execute(backend)
        self.assertEqual(backend.calls, [])

    async def test_missing_asset_before_backend(self):
        Path(self.plan['assets'][0]['path']).unlink()
        backend = FakeBackend()
        with self.assertRaisesRegex(core.Blocked, 'ASSET_MISSING'):
            await self.execute(backend)
        self.assertEqual(backend.calls, [])

    async def test_credential_sentinel_never_recorded(self):
        with patch.dict(os.environ, {'MODAL_TOKEN_SECRET': 'SECRET_SENTINEL_MUST_NOT_ESCAPE'}):
            await self.execute(FakeBackend('exception'))
        for path in (self.dir / 'outputs').rglob('*.json'):
            self.assertNotIn('SECRET_SENTINEL', path.read_text())


class AsyncCall:
    def __init__(self, function):
        self.function = function

    async def aio(self, *args, **kwargs):
        return self.function(*args, **kwargs)


class CLITests(unittest.TestCase):
    def cli(self, *args):
        import subprocess
        import sys
        result = subprocess.run([sys.executable, '-B', '-m', 'preflight.step3c4', *args],
                                capture_output=True, text=True, timeout=10)
        return result.returncode, json.loads(result.stdout)

    def test_plan_seal_and_inspect_are_nonexecuting(self):
        with tempfile.TemporaryDirectory(prefix='step3c4-cli-') as temporary:
            draft, sealed = [str(Path(temporary) / name) for name in ['draft.local.json', 'sealed.local.json']]
            self.assertEqual(self.cli('plan', '--phase', 'prepare', '--output', draft)[0], 0)
            self.assertEqual(self.cli('seal', '--plan', draft, '--output', sealed)[0], 0)
            self.assertFalse(json.loads(Path(temporary, 'sealed.local.authorization.local.json').read_text())['approved'])
            self.assertEqual(self.cli('validate', '--plan', sealed)[1]['execution'], 'NOT_RUN')
            self.assertEqual(self.cli('inspect')[1]['mode'], 'NO_EXECUTION')

    def test_execute_flag_required_before_reading_inputs(self):
        code, result = self.cli('generate', '--plan', 'ABSENT', '--authorization', 'ABSENT', '--output', 'ABSENT')
        self.assertEqual(code, 2)
        self.assertEqual(result['code'], 'EXECUTE_FLAG_AND_APPROVAL_REQUIRED')


class AdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_exact_sandbox_resources_and_shutdown(self):
        backend = ModalBackend()
        calls = []
        sb = SimpleNamespace(terminate=AsyncCall(lambda **kw: calls.append(('terminate', kw))),
                             poll=AsyncCall(lambda: 137))
        def create(*args, **kwargs):
            calls.append(('create', args, kwargs))
            return sb
        backend.modal = SimpleNamespace(Sandbox=SimpleNamespace(create=AsyncCall(create)))
        backend.app, backend.image, backend.models, backend.outputs = 'app', 'image', 'models', 'outputs'
        await backend.create('f' * 64, core.make_plan())
        kwargs = calls[0][2]
        self.assertEqual(kwargs['gpu'], 'H200')
        self.assertEqual(kwargs['cpu'], (4, 4))
        self.assertEqual(kwargs['memory'], (262144, 262144))
        self.assertEqual(kwargs['timeout'], 2700)
        self.assertTrue(kwargs['block_network'])
        self.assertEqual(kwargs['secrets'], [])
        await backend.terminate('f' * 64)
        self.assertEqual(calls[1], ('terminate', {'wait': True}))

    async def test_lost_handle_recovers_named_resource_without_create(self):
        backend = ModalBackend()
        backend.receipt = {'app_name': 'synthetic'}
        calls = []
        sb = SimpleNamespace(poll=AsyncCall(lambda: None))
        backend.modal = SimpleNamespace(Sandbox=SimpleNamespace(from_name=AsyncCall(
            lambda *args: calls.append(args) or sb)))
        self.assertEqual(await backend.status('f' * 64), 'RUNNING')
        self.assertEqual(calls, [('synthetic', 'longcat-' + 'f' * 40)])

    async def test_retrieved_outputs_verified_and_corruption_rejected(self):
        with tempfile.TemporaryDirectory(prefix='step3c4-retrieval-') as temporary:
            directory = Path(temporary)
            for corrupt in [False, True]:
                target = directory / str(corrupt)
                target.mkdir()
                blobs = {'native.mp4': b'synthetic native', 'delivery.mp4': b'synthetic delivery'}
                receipt = {'technical': 'PASS', 'approval': 'UNREVIEWED', 'files': [
                    {'name': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
                    for name, data in blobs.items()]}
                async def read(path):
                    name = path.split('/')[-1]
                    yield json.dumps(receipt).encode() if name == 'outputs.json' else (
                        b'X' * len(blobs[name]) if corrupt else blobs[name])
                backend = ModalBackend()
                backend.outputs = SimpleNamespace(read_file=SimpleNamespace(aio=read))
                if corrupt:
                    with self.assertRaisesRegex(core.Blocked, 'OUTPUT_CHECKSUM'):
                        await backend.retrieve('key', target)
                    self.assertFalse((target / 'outputs.json').exists())
                    self.assertFalse((target / 'native.mp4').exists())
                else:
                    await backend.retrieve('key', target)
                    self.assertEqual((target / 'native.mp4').read_bytes(), blobs['native.mp4'])

    async def test_workspace_billing_not_presented_as_attempt_cost(self):
        backend = ModalBackend()
        backend.before = {'metered': '0', 'billed': '0'}
        async def summary():
            return {'metered': '4', 'billed': '0'}
        backend._summary = summary
        result = await backend.billing('key')
        self.assertEqual(result['scope'], 'workspace')
        self.assertFalse(result['settled'])
        self.assertEqual(result['attempt_cost'], 'UNKNOWN')


class PackagingTests(unittest.TestCase):
    def test_mdx_provider_gate_with_synthetic_stubs(self):
        import importlib.util
        import sys
        path = core.ROOT / 'runtime/mdx_only/audio_separator/separator/__init__.py'
        spec = importlib.util.spec_from_file_location('synthetic_mdx_facade', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        class Base:
            def __init__(self, common_config, arch_config):
                self.segment_size = arch_config['segment_size']
                self.dim_t = 256
                self.model_path = common_config['model_path']
                self.onnx_execution_provider = common_config['onnx_execution_provider']
                self.load_model()

        for provider in ['CUDAExecutionProvider', 'CPUExecutionProvider']:
            with self.subTest(provider=provider), tempfile.TemporaryDirectory(prefix='mdx-stub-') as temporary:
                directory = Path(temporary)
                data = b'NOT AN ONNX MODEL; synthetic checksum lookup fixture'
                (directory / 'Kim_Vocal_2.onnx').write_bytes(data)
                lookup = hashlib.md5(data, usedforsecurity=False).hexdigest()
                (directory / 'mdx_model_data.json').write_text(json.dumps({lookup: {'primary_stem': 'Vocals'}}))
                disabled = []
                session = SimpleNamespace(get_providers=lambda: [provider],
                                          disable_fallback=lambda: disabled.append(True))
                fake = {'torch': SimpleNamespace(device=lambda name: name),
                        'onnxruntime': SimpleNamespace(SessionOptions=SimpleNamespace,
                            InferenceSession=lambda *a, **kw: session),
                        'synthetic_mdx_facade.architectures.mdx_separator': SimpleNamespace(MDXSeparator=Base)}
                instance = module.Separator.__new__(module.Separator)
                instance.model_file_dir, instance.output_dir = directory, str(directory)
                instance.torch_device = 'cuda'
                instance.onnx_execution_provider = ['CUDAExecutionProvider']
                with patch.dict(sys.modules, fake), patch.object(module, 'checked'):
                    if provider == 'CUDAExecutionProvider':
                        instance.load_model('Kim_Vocal_2.onnx')
                        self.assertEqual(disabled, [True])
                    else:
                        with self.assertRaisesRegex(ValueError, 'MDX_CUDA_INITIALIZATION_FAILED'):
                            instance.load_model('Kim_Vocal_2.onnx')

    def test_mdx_facade_rejects_other_models_before_loading(self):
        import importlib.util
        path = core.ROOT / 'runtime/mdx_only/audio_separator/separator/__init__.py'
        spec = importlib.util.spec_from_file_location('synthetic_mdx_facade', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with self.assertRaisesRegex(ValueError, 'KIM_MDX_ONLY'):
            module.Separator(model_file_dir='unused', output_single_stem='other')
        instance = module.Separator.__new__(module.Separator)
        with self.assertRaisesRegex(ValueError, 'KIM_MDX_ONLY'):
            instance.load_model('different-model.onnx')

    def test_dependency_closure_and_vendor_integrity(self):
        result = audit()
        self.assertEqual(result['offline_audit'], 'PASS')
        self.assertEqual(result['resolved_packages'], 91)
        self.assertEqual(result['heavy_import_probe'], 'NOT_RUN')

    def test_container_immutable_and_no_weight_build(self):
        text = (core.ROOT / 'runtime/Dockerfile').read_text()
        installer = (core.ROOT / 'runtime/prepare_runtime.py').read_text()
        self.assertIn('FROM nvidia/cuda@sha256:', text)
        self.assertIn('prepare_runtime.py --install', text)
        self.assertIn('--require-hashes', installer)
        self.assertIn("CUDA_VISIBLE_DEVICES=''", installer)
        self.assertIn('--only-binary=:all:', installer)
        self.assertNotIn('FLASH_ATTENTION_FORCE_BUILD', installer)
        self.assertNotIn('--no-build-isolation', installer)
        self.assertNotIn('apt-get', text)
        self.assertNotIn('models.populate', text)

    def test_all_python_files_compile_without_importing_heavy_modules(self):
        for path in core.ROOT.rglob('*.py'):
            with self.subTest(path=path.name):
                compile(path.read_bytes(), str(path), 'exec')

    def test_manifest_pins_and_complete_sha256(self):
        value = models.manifest()
        self.assertEqual(len(value['files']), 40)
        self.assertEqual(sum(f['bytes'] for f in value['files']), 63163395226)


if __name__ == '__main__':
    unittest.main()
