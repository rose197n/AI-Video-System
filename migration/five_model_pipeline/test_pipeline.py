import shutil
import struct
import tempfile
import unittest
import wave
from pathlib import Path

from pipeline import budget, manifest, prepare, route, sha256


class FiveModelPipelineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.submission = dict(shot_id='synthetic-shot', character_id='synthetic-character',
                               identity_revision='v1', prompt='Synthetic pose', dialogue='Synthetic speech')

    def audio(self, path, frames, rate=48000):
        with wave.open(str(path), 'wb') as stream:
            stream.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
            stream.writeframes(b'\x00\x00' * frames)
        return self.reference(path)

    def reference(self, path):
        return dict(path=str(path), sha256=sha256(path), approval_id='fixture-approval')

    def test_manifest_and_empty_request(self):
        self.assertEqual(set(manifest()), {'longcat', 'qwen3_tts', 'musetalk', 'taomate_fvsr', 'flashvsr_plus'})
        result = prepare(self.submission)
        self.assertEqual(result['inputs']['timeline'], dict(seconds=15, fps=25, frames=375))
        self.assertIn('LONGCAT_15S_ADAPTER_AND_RUNTIME_UNVERIFIED', result['blockers'])
        self.assertIn('APPROVED_VOICE_REFERENCE_AND_TRANSCRIPT_REQUIRED', result['blockers'])
        self.assertFalse(result['execution_authorized'])

    def test_use_approved_speech_and_bind_portable_fingerprint(self):
        portrait = self.root / 'fixture.png'
        portrait.write_bytes(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' + struct.pack('>II', 936, 1664))
        self.submission['portrait'] = self.reference(portrait)
        self.submission['speech'] = self.audio(self.root / 'speech.wav', 720000)
        result = prepare(self.submission)
        self.assertEqual(result['voice_stage'], 'USE_APPROVED_SPEECH')
        self.assertIsNone(result['voice_model'])
        relocated = self.root / 'copied.wav'
        shutil.copyfile(self.submission['speech']['path'], relocated)
        self.submission['speech']['path'] = str(relocated)
        self.assertEqual(prepare(self.submission)['fingerprint'], result['fingerprint'])
        self.submission['dialogue'] = 'Changed instructions'
        self.assertNotEqual(prepare(self.submission)['fingerprint'], result['fingerprint'])

    def test_reject_12_second_speech_and_changed_bytes(self):
        original = self.root / 'speech.wav'
        self.submission['speech'] = self.audio(original, 576000)
        with self.assertRaisesRegex(ValueError, '720000'):
            prepare(self.submission)
        self.submission['speech'] = self.audio(original, 720000)
        with original.open('ab') as stream:
            stream.write(b'x')
        with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
            prepare(self.submission)

    def test_voice_reference_requires_transcript_and_review(self):
        self.submission['voice_reference'] = self.audio(self.root / 'voice.wav', 72000, 24000)
        with self.assertRaisesRegex(ValueError, 'transcript'):
            prepare(self.submission)
        self.submission['voice_reference']['transcript'] = 'Synthetic voice reference transcript.'
        result = prepare(self.submission)
        self.assertEqual(result['voice_stage'], 'qwen3_tts')
        self.assertIn('OPERATOR_APPROVAL_OF_RESULTING_SPEECH_REQUIRED', result['blockers'])

    def test_correction_requires_bound_review_and_selection(self):
        path = self.root / 'candidate.mp4'
        path.write_bytes(b'synthetic fixture used only for byte binding')
        review = dict(decision='REPAIR_CANDIDATE', review_id='manual-fixture',
                      source_sha256=sha256(path), issues=['LIP_SYNC', 'FACE_TEXTURE', 'RESOLUTION'])
        self.assertEqual(route(path, review)['action'], 'HOLD_FOR_OPERATOR_SELECTION')
        for issue, model in [('LIP_SYNC', 'musetalk'), ('FACE_TEXTURE', 'taomate_fvsr'), ('RESOLUTION', 'flashvsr_plus')]:
            with self.subTest(issue=issue):
                review['correction_issue'] = issue
                if issue == 'RESOLUTION':
                    with self.assertRaisesRegex(ValueError, 'delivery_target'):
                        route(path, review)
                    review['delivery_target'] = {'width': 1080, 'height': 1920}
                result = route(path, review)
                self.assertEqual(result['model_id'], model)
                self.assertTrue(result['preserve_audio_packets_and_timing'])
                self.assertTrue(result['operator_review_required_after_correction'])
                self.assertFalse(result['execution_authorized'])
        review['previous_corrections'] = ['flashvsr_plus']
        self.assertEqual(route(path, review)['action'], 'STOP_ALREADY_TRIED')
        path.write_bytes(b'different fixture')
        with self.assertRaisesRegex(ValueError, 'exact candidate bytes'):
            route(path, review)

    def test_review_of_clean_clip_and_structural_defect(self):
        path = self.root / 'candidate.mp4'
        path.write_bytes(b'synthetic fixture')
        review = dict(decision='APPROVED_RECIPE', review_id='fixture-review', source_sha256=sha256(path))
        self.assertEqual(route(path, review)['action'], 'KEEP_ORIGINAL')
        review.update(decision='REPAIR_CANDIDATE', issues=['IDENTITY_DRIFT', 'LIP_SYNC'], correction_issue='LIP_SYNC')
        self.assertEqual(route(path, review)['action'], 'STOP_FOR_OPERATOR')

    def test_budget_is_all_in_and_distinguishes_attempts(self):
        result = budget('23.24', '2.24878888', '0')
        self.assertEqual(result['maximum_same_cost_attempts'], 10)
        self.assertEqual(result['approved_video_ceiling_usd'],
                         {'20': '1.162000', '30': '0.774666', '40': '0.581000'})
        self.assertEqual(budget('23.24', '2.24878888', '3')['maximum_same_cost_attempts'], 9)
        with self.assertRaises(ValueError):
            budget('23.24', 'NaN', '0')


if __name__ == '__main__':
    unittest.main()
