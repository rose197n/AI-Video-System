import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import adapters
from musetalk_worker import require_complete_track
import runtime_gate as gate


class AuxiliaryGateTests(unittest.TestCase):
    def test_license_gate_records_private_noncommercial_scope_without_clearing_commercial_use(self):
        spec = gate.specification('musetalk')
        evidence = {
            name: dict(decision='APPROVED_FOR_PRIVATE_NONCOMMERCIAL_EVALUATION',
                       scope='PRIVATE_NONCOMMERCIAL_TECHNICAL_EVALUATION',
                       commercial_clearance='DEFERRED', reviewer='operator',
                       source_evidence='User-authorized private evaluation; publisher terms recorded separately.')
            for name in spec['license_gate']
        }
        self.assertEqual(gate.guard_licenses(spec, evidence), 'PRIVATE_NONCOMMERCIAL_EVALUATION')

    def test_license_gate_rejects_evaluation_evidence_that_claims_commercial_clearance(self):
        spec = gate.specification('musetalk')
        evidence = {
            name: dict(decision='APPROVED_FOR_PRIVATE_NONCOMMERCIAL_EVALUATION',
                       scope='PRIVATE_NONCOMMERCIAL_TECHNICAL_EVALUATION',
                       commercial_clearance='APPROVED', reviewer='operator',
                       source_evidence='User-authorized private evaluation.')
            for name in spec['license_gate']
        }
        with self.assertRaisesRegex(ValueError, 'must not imply commercial clearance'):
            gate.guard_licenses(spec, evidence)

    def test_manifest_excludes_unused_weight_paths(self):
        qwen = gate.specification('qwen3_tts')
        names = {r['path'] for r in gate.artifact_rows(qwen)}
        self.assertIn('checkpoint/speech_tokenizer/model.safetensors', names)
        flash = gate.specification('flashvsr_plus')
        names = {r['path'] for r in gate.artifact_rows(flash)}
        self.assertIn('prompt_tensor/posi_prompt.pth', names)
        self.assertNotIn('ckpts/Wan2.1_VAE.pth', names)
        tao = gate.specification('taomate_fvsr')
        self.assertFalse(any('GPEN' in r['path'] for r in gate.artifact_rows(tao)))
        self.assertIn('pose', tao)

    def test_publisher_digest_and_unverified_asset_rejection(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            data = b'synthetic, no weights'
            file = root / 'fixture.bin'
            file.write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            entry = dict(path=file.name, bytes=len(data), publisher_sha256=digest)
            self.assertEqual(gate.artifact(root, entry, {}), digest)
            self.assertEqual(gate.artifact(root, dict(entry, git_blob_sha1=gate.git_blob_sha1(file)), {}), digest)
            with self.assertRaisesRegex(ValueError, 'full SHA-256'):
                gate.artifact(root, dict(entry, integrity='trusted_full_sha256_required'), {})
            with self.assertRaisesRegex(ValueError, 'size differs'):
                gate.artifact(root, dict(entry, bytes=len(data) + 1), {})
            file.write_bytes(b'X' * len(data))
            with self.assertRaisesRegex(ValueError, 'publisher SHA-256'):
                gate.artifact(root, entry, {})

    def test_cpu_runtime_checks_exact_pins(self):
        spec = gate.specification('qwen3_tts')
        report = dict(python='3.11.18', cuda_build='12.4', modules={}, versions=spec['packages'], isolated_venv=True)
        def fake_run(command, **kwargs):
            self.assertEqual(kwargs['env']['CUDA_VISIBLE_DEVICES'], '')
            self.assertEqual(kwargs['env']['HF_HUB_OFFLINE'], '1')
            return subprocess.CompletedProcess(command, 0, json.dumps(report), '')
        with patch('runtime_gate.subprocess.run', side_effect=fake_run):
            self.assertEqual(gate.probe('test-python', spec, Path.cwd()), report)
            report['cuda_build'] = '12.6'
            with self.assertRaisesRegex(ValueError, 'CUDA build mismatch'):
                gate.probe('test-python', spec, Path.cwd())

    def test_musetalk_does_not_shift_indices_after_a_missing_face(self):
        complete = [(1, 2, 16, 17)] * 375
        frames = [object()] * 375
        sentinel = (0, 0, 0, 0)
        self.assertEqual(require_complete_track(complete, frames, sentinel)[0], complete)
        complete[140] = sentinel
        with self.assertRaisesRegex(ValueError, 'FRAME_140'):
            require_complete_track(complete, frames, sentinel)
        with self.assertRaisesRegex(ValueError, '375'):
            require_complete_track(complete[:-1], frames, sentinel)

    def test_receipt_rejects_copied_venv_with_changed_dependency_closure(self):
        spec = gate.specification('qwen3_tts')
        with tempfile.TemporaryDirectory() as temp:
            actual = Path(temp) / 'python'
            actual.write_bytes(b'test-only interpreter fixture')
            evidence = {name: dict(decision='APPROVED_FOR_TEST_AND_COMMERCIAL_USE', reviewer='fixture',
                                  source_evidence='fixture') for name in spec['license_gate']}
            cpu = dict(versions=spec['packages'])
            body = dict(schema='auxiliary-runtime-receipt.v1', model_id='qwen3_tts',
                        lock_sha256=gate.sha256(gate.LOCK), source_commit=spec['commit'],
                        root=temp, python=str(actual), python_sha256=gate.sha256(actual),
                        license_evidence=evidence, cpu_probe=cpu,
                        files=dict.fromkeys([x['path'] for x in gate.artifact_rows(spec)] + [spec['entry']], 'fixture'))
            runtime = dict(body, fingerprint=gate.fingerprint(body))
            with patch('runtime_gate.verify_checkout'), patch('runtime_gate.probe', return_value=cpu) as probe:
                gate.require_receipt(runtime, 'qwen3_tts')
                probe.return_value = dict(versions={**spec['packages'], 'transformers': 'changed'})
                with self.assertRaisesRegex(ValueError, 'closure changed'):
                    gate.require_receipt(runtime, 'qwen3_tts')

    def test_real_cpu_correction_mux_keeps_pts_and_original_aac(self):
        import imageio_ffmpeg
        from longcat15 import inspect_video
        from stage5.evaluate import audio_fingerprint

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            original, corrected, wrong, output = [root / name for name in ('original.mp4', 'corrected.mp4', 'wrong.mp4', 'delivery.mp4')]
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
            common = [ffmpeg, '-nostdin', '-loglevel', 'error', '-n']
            subprocess.run([*common, '-f', 'lavfi', '-i', 'color=s=702x1248:r=25', '-f', 'lavfi', '-i',
                            'sine=frequency=370:sample_rate=48000', '-t', '15', '-c:v', 'libx264',
                            '-preset', 'ultrafast', '-c:a', 'aac', str(original)], check=True, timeout=30)
            subprocess.run([*common, '-i', str(original), '-c:v', 'copy', '-an', str(corrected)], check=True, timeout=20)
            subprocess.run([*common, '-i', str(corrected), '-c:v', 'copy', '-frames:v', '374', str(wrong)],
                           check=True, timeout=20)
            job = dict(model_id='musetalk')
            with self.assertRaisesRegex(ValueError, '375 frames'):
                adapters.mux_correction(ffmpeg, job, original, wrong, output)
            self.assertFalse(output.exists())
            receipt = adapters.mux_correction(ffmpeg, job, original, corrected, output)
            self.assertEqual((receipt['frames'], receipt['audio_seconds']), (375, 15))
            self.assertEqual(audio_fingerprint(original), audio_fingerprint(output))
            self.assertEqual(inspect_video(output, (702, 1248))['frames'], 375)


if __name__ == '__main__':
    unittest.main()
