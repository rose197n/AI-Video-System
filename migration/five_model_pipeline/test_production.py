from datetime import datetime, timedelta, timezone
from itertools import count
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import adapters
import first_quality
import longcat15
import pipeline as p
from production import ApprovedReferences, Catalog, DIRECTIONS, production_budget, repeatability_matrix
from production_memory.store import Library


class ProductionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        library_path = self.tmp / 'library'
        self.evidence = dict(operator='synthetic operator', evidence='test-only fixture')
        data = []
        with Library(library_path) as library:
            for index in range(2):
                entity = library.register_character(dict(name=f'synthetic-{index}', approval=self.evidence))
                character = entity['character']['id']
                revision = entity['identity']['id']
                portrait = self.tmp / f'portrait{index}.png'
                portrait.write_bytes(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' + struct.pack('>II', 936, 1664) + bytes([index]))
                voice = self.wav(f'voice{index}.wav', 144000, index)
                records = []
                for path, kind, role in [(portrait, 'image', 'facial_identity'), (voice, 'audio', 'voice')]:
                    record = library.import_reference(dict(file=str(path), media_type=kind, roles=[role],
                        scope='identity', character_id=character, identity_revision=revision))
                    library.approve_reference(dict(id=record['id'], approval=self.evidence))
                    records.append(record['id'])
                data.append((character, revision, *records))
        self.library_path = library_path
        self.memory = ApprovedReferences(library_path)
        self.addCleanup(self.memory.close)
        self.catalog = Catalog(self.tmp / 'engine.sqlite3')
        self.addCleanup(self.catalog.db.close)
        self.settings_data = dict(name='synthetic', approval=self.evidence, voice_language='English',
                                  directions={key: f'Approved {key} direction.' for key in DIRECTIONS})
        settings = self.catalog.settings(self.settings_data)
        corrections = {}
        for name, options in [('musetalk', {'extra_margin': 10, 'batch_size': 8}),
                              ('taomate_fvsr', {'scale': 1}), ('flashvsr_plus', {'temporal_compression': 2})]:
            corrections[name] = self.catalog.correction(dict(name=name, model=name, options=options,
                                                               approval=self.evidence))['fingerprint']
        self.profile_data = [dict(name=c, character_id=c, identity_revision=r, portrait_reference_id=a,
                                  voice_reference_id=b, settings_fingerprint=settings['fingerprint'],
                                  voice_transcript='This is a synthetic fixture.', approval=self.evidence,
                                  corrections=corrections) for c, r, a, b in data]
        self.profiles = [self.catalog.profile(value, self.memory)['fingerprint'] for value in self.profile_data]

    def wav(self, name, frames, tone=0):
        path = self.tmp / name
        with wave.open(str(path), 'wb') as stream:
            stream.setparams((1, 2, 48000, 0, 'NONE', 'not compressed'))
            stream.writeframes(bytes([tone, 0]) * frames)
        return path

    def shot(self, use_audio=False):
        key = self.profiles[0]
        script = dict(shot_id='first-shot', dialogue='First synthetic script.', scene='A synthetic portrait scene.')
        if use_audio:
            speech = self.wav('speech.wav', 720000)
            profile = self.catalog.require('profile', key)
            script['speech'] = dict(path=str(speech), sha256=p.sha256(speech), approval_id='fixture-take',
                                    approval=self.evidence, dialogue=script['dialogue'],
                                    voice_sha256=profile['voice']['sha256'])
        return self.catalog.shot(key, script, self.memory)

    def test_repeatability_two_characters_two_scripts_two_repeats(self):
        cases = [dict(profile_fingerprint=key, scripts=[dict(shot_id=f'shot-{n}', dialogue=f'Synthetic {n}.',
                    scene='Synthetic portrait scene.') for n in range(2)]) for key in self.profiles]
        rows = repeatability_matrix(self.catalog, self.memory, cases, 2)
        self.assertEqual(len(rows), 8)
        self.assertEqual(len({row['fingerprint'] for row in rows}), 4)
        for key in self.profiles:
            matching = [row for row in rows if row['profile_fingerprint'] == key]
            self.assertEqual(len({row['shot']['voice_sha256'] for row in matching}), 1)
            self.assertEqual(len({row['shot']['inputs']['portrait']['sha256'] for row in matching}), 1)
        self.assertNotEqual(rows[0]['shot']['voice_sha256'], rows[-1]['shot']['voice_sha256'])
        self.assertEqual(rows[0]['fingerprint'], rows[1]['fingerprint'])

    def test_first_quality_never_substitutes_old_speech(self):
        profile = self.catalog.require('profile', self.profiles[0])
        voice = profile['voice']['sha256']
        old = self.wav('old-track.wav', 576000)
        raw = self.wav('new-qwen-track.wav', 700000, 1)
        normalized = self.wav('normalized-new-track.wav', 720000, 1)
        original = dict(portrait_sha256=profile['portrait']['sha256'], excluded_speech_sha256=p.sha256(old),
                        dialogue='The unchanged original script.', scene='The original scene.')
        with patch('first_quality.original', return_value=original):
            voice_job = first_quality.prepare_voice(self.catalog, self.memory, self.profiles[0])
            self.assertEqual(voice_job['model_id'], 'qwen3_tts')
            receipt = dict(provider='qwen3_tts', job_fingerprint=voice_job['fingerprint'],
                           dialogue_sha256=p.fingerprint(original['dialogue']), reference_voice_sha256=voice,
                           sha256=p.sha256(raw))
            normalization = dict(original=p.sha256(raw), sha256=p.sha256(normalized))
            result = first_quality.prepare_video(self.catalog, self.memory, self.profiles[0],
                                                 receipt, raw, normalized, normalization, self.evidence)
            self.assertEqual(result['job']['model_id'], 'longcat')
            self.assertEqual(result['job']['fresh_qwen_speech']['raw_sha256'], p.sha256(raw))
            self.assertEqual(result['job']['inputs']['speech']['sha256'], p.sha256(normalized))
            self.assertEqual(result['job']['inputs']['dialogue'], original['dialogue'])
            adapters.verify_job(result['job'])
            for bad_raw, bad_receipt in ((old, receipt), (raw, dict(receipt, provider='elevenlabs')),
                                         (raw, dict(receipt, reference_voice_sha256='other'))):
                with self.subTest(provider=bad_receipt['provider'], raw=bad_raw.name):
                    with self.assertRaisesRegex(ValueError, 'excluded|provenance'):
                        first_quality.prepare_video(self.catalog, self.memory, self.profiles[0],
                                                    bad_receipt, bad_raw, normalized, normalization, self.evidence)

    def test_locked_identity_and_new_settings_revision(self):
        data = {**self.profile_data[0], 'voice_reference_id': self.profile_data[1]['voice_reference_id']}
        with self.assertRaisesRegex(ValueError, 'different identity'):
            self.catalog.profile(data, self.memory)
        with self.assertRaisesRegex(ValueError, 'override'):
            self.catalog.shot(self.profiles[0], {'voice_reference': {'path': 'another.wav'}}, self.memory)
        changed = {**self.settings_data, 'directions': {**self.settings_data['directions'], 'background': 'Other approved direction.'}}
        rev = self.catalog.settings(changed)
        self.assertEqual(rev['version'], 2)
        self.assertNotEqual(self.shot()['settings_fingerprint'], rev['fingerprint'])
        original = self.catalog.require('profile', self.profiles[0]); self.assertEqual(original['version'], 1)

    def test_voice_handoff_and_longcat_recipe(self):
        qwen = adapters.next_job(self.shot())
        longcat = adapters.next_job(self.shot(use_audio=True))
        self.assertEqual(qwen['model_id'], 'qwen3_tts')
        self.assertEqual(longcat['model_id'], 'longcat')
        self.assertTrue(longcat['runtime']['storage']['read_only'])
        self.assertIn('Approved background direction.', longcat['inputs']['prompt'])
        self.assertFalse(longcat['execution_authorized'])
        self.assertEqual(longcat15.NATIVE_MAX, 413)
        self.assertEqual(longcat15.JOIN_FRAMES, (93, 173, 253, 333))
        command = longcat15.command(self.tmp, sys.executable)
        self.assertEqual(command[command.index('--num_segments') + 1], '5')
        self.assertEqual(command[command.index('--num_inference_steps') + 1], '8')
        self.assertEqual(command[command.index('--context_parallel_size') + 1], '2')

    def test_correction_requires_persisted_review_and_is_routed_once(self):
        shot = self.shot(use_audio=True)
        job = adapters.next_job(shot)
        media = self.tmp / 'candidate.mp4'
        media.write_bytes(b'synthetic artifact')
        key = p.sha256(media)
        tech = dict(sha256=key, frames=375, fps=25, audio_seconds=15)
        evidence = dict(job_fingerprint=job['fingerprint'], source_sha256=key, decision='REPAIR_CANDIDATE',
                        issues=['LIP_SYNC'], approval=self.evidence)
        reviewed = adapters.admit_review(self.catalog, job, media, tech, evidence)
        selection = dict(evidence, review_id='fixture-review', review_fingerprint=reviewed['fingerprint'],
                         correction_issue='LIP_SYNC', shot_fingerprint=shot['fingerprint'])
        selected = adapters.next_job(shot, catalog=self.catalog, candidate=media, review=selection)
        self.assertEqual(selected['model_id'], 'musetalk')
        self.assertEqual(selected['options']['extra_margin'], 10)
        with self.assertRaisesRegex(ValueError, 'persisted operator'):
            adapters.next_job(shot, catalog=self.catalog, candidate=media,
                              review=dict(selection, previous_corrections=['taomate_fvsr']))
        rejected = {**evidence, 'decision': 'APPROVED_RECIPE'}
        with self.assertRaisesRegex(ValueError, 'creative checks'):
            adapters.admit_review(self.catalog, job, media, tech, rejected)

    def test_four_isolated_commands_no_inference(self):
        qwen_job = adapters.next_job(self.shot())
        shot = self.shot(use_audio=True)
        generator_job = adapters.next_job(shot)
        candidate = self.tmp / 'candidate.mp4'
        candidate.write_bytes(b'unique synthetic bytes')
        digest = p.sha256(candidate)
        base = dict(job_fingerprint=generator_job['fingerprint'], source_sha256=digest,
                    approval=self.evidence, decision='REPAIR_CANDIDATE', review_id='synthetic')
        targets = [('qwen3_tts', '', ['checkpoint/config.json'], 'qwen_worker.py'),
                   ('musetalk', 'LIP_SYNC', ['scripts/inference.py', 'models/musetalkV15/unet.pth', 'models/musetalkV15/musetalk.json'], 'v15'),
                   ('taomate_fvsr', 'FACE_TEXTURE', ['infer.py', 'models/TaoMate-FVSR.safetensors'], '--offline'),
                   ('flashvsr_plus', 'RESOLUTION', ['inference/run_stream.py'], 'turbo')]
        for model, issue, artifacts, expected in targets:
            with self.subTest(model=model):
                runtime_root = self.tmp / model
                scratch = self.tmp / f'{model}-scratch'
                scratch.mkdir()
                files = {}
                for name in artifacts:
                    fixture = runtime_root / name
                    fixture.parent.mkdir(parents=True, exist_ok=True)
                    fixture.write_text('synthetic, never executed', encoding='utf-8')
                    files[name] = p.sha256(fixture)
                runtime = dict(root=str(runtime_root), python=sys.executable, files=files)
                if issue:
                    review = dict(base, issues=[issue], correction_issue=issue, shot_fingerprint=shot['fingerprint'])
                    if issue == 'RESOLUTION':
                        review['delivery_target'] = dict(width=1080, height=1920)
                    elif issue == 'FACE_TEXTURE':
                        face = self.tmp / 'face.png'
                        face.write_bytes(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' + struct.pack('>II', 512, 512))
                        review['restoration_reference'] = dict(path=str(face), sha256=p.sha256(face),
                                                              approval_id='test-face-approval', approval=self.evidence,
                                                              original_portrait_sha256=shot['inputs']['portrait']['sha256'])
                    record = adapters.admit_review(self.catalog, generator_job, candidate, dict(sha256=digest), review)
                    job = adapters.next_job(shot, catalog=self.catalog, candidate=candidate,
                                            review=dict(review, review_fingerprint=record['fingerprint']))
                    if issue == 'RESOLUTION':
                        with self.assertRaisesRegex(ValueError, '2x crop/scale'):
                            adapters.next_job(shot, catalog=self.catalog, candidate=candidate,
                                review=dict(review, review_fingerprint=record['fingerprint'],
                                            delivery_target=dict(width=2160, height=3840)))
                else:
                    job = qwen_job
                invocation = adapters.model_command(job, runtime, scratch, padded=scratch / 'padded.mkv')
                self.assertTrue(any(expected in arg for arg in invocation.command))
                self.assertTrue(invocation.output.is_relative_to(scratch))
                self.assertFalse(invocation.output.exists())
                (runtime_root / artifacts[0]).write_text('tampered', encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'file failed verification'):
                    adapters.model_command(job, runtime, scratch, padded=scratch / 'padded.mkv')

    def test_approval_budget_reserve_then_no_runtime_without_authorization(self):
        job = adapters.next_job(self.shot(use_audio=True))
        runtime = job['runtime']
        consent = dict(approval=self.evidence, expires_at=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
                       purpose='QUALIFICATION', attempts=1, job_fingerprint=job['fingerprint'],
                       authorization_id='synthetic-qualification',
                       runtime_fingerprint=p.fingerprint(runtime), runtime_and_license_reviewed=True,
                       deadline_seconds=700, max_gross_usd='3.00', projected_gross_usd='2.95',
                       available_credits_usd='23.24', storage_allowance_usd='0.10')
        self.assertEqual(adapters.authorize_worker(job, runtime, consent), 700)
        with self.assertRaisesRegex(ValueError, 'reserve'):
            adapters.authorize_worker(job, runtime, dict(consent, storage_allowance_usd='0.50'))
        with patch('longcat15.generate') as generate:
            with self.assertRaisesRegex(ValueError, 'authorization'):
                adapters.execute_worker(job, runtime, self.tmp, 'ffmpeg', dict(consent, attempts=2),
                                        catalog=self.catalog, bounded=None)
            generate.assert_not_called()
        first, second = self.tmp / 'first-attempt', self.tmp / 'second-attempt'
        first.mkdir()
        second.mkdir()
        with patch('longcat15.generate', return_value={'status': 'SIMULATED'}) as generate:
            self.assertEqual(adapters.execute_worker(job, runtime, first, 'ffmpeg', consent,
                                                     catalog=self.catalog)['status'], 'SIMULATED')
            with self.assertRaisesRegex(ValueError, 'already consumed'):
                adapters.execute_worker(job, runtime, second, 'ffmpeg', consent, catalog=self.catalog)
            generate.assert_called_once()
        self.assertFalse(production_budget('2.24878888', '.20', '0', '0')['cost_gate_pass'])

    def test_qualification_reserve_is_shared_across_authorizations(self):
        from decimal import Decimal

        margin = Decimal('3.14')
        self.catalog.claim_worker('voice', 'first-worker', max_gross=Decimal('.05'), qualification_limit=margin)
        with self.assertRaisesRegex(ValueError, 'combined qualification'):
            self.catalog.claim_worker('video', 'second-worker', max_gross=Decimal('3.10'), qualification_limit=margin)
        # A rejected budget check does not consume that authorization.
        self.catalog.claim_worker('video', 'second-worker', max_gross=Decimal('3.09'), qualification_limit=margin)

    def test_cpu_delivery_real_decode(self):
        import imageio_ffmpeg

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        native, delivery = self.tmp / 'native.mp4', self.tmp / 'delivery.mp4'
        speech = self.wav('timeline.wav', 720000)
        subprocess.run([ffmpeg, '-v', 'error', '-nostdin', '-n', '-f', 'lavfi', '-i', 'testsrc2=s=736x1248:r=25',
                        '-i', str(speech), '-frames:v', '413', '-map', '0:v:0', '-map', '1:a:0',
                        '-c:v', 'libx264', '-preset', 'veryfast', '-threads', '2', '-c:a', 'aac', str(native)],
                       check=True, timeout=45)
        self.assertEqual(longcat15.inspect_video(native, (736, 1248), frames=(413, 413))['frames'], 413)
        subprocess.run(longcat15.delivery_command(ffmpeg, native, speech, delivery), check=True, timeout=20)
        receipt = longcat15.inspect_video(delivery, (702, 1248), crop=True)
        self.assertEqual((receipt['frames'], receipt['audio_seconds']), (375, 15))
        import av
        import numpy as np
        with av.open(str(native)) as a, av.open(str(delivery)) as b:
            first = next(a.decode(video=0)).to_ndarray(format='yuv420p')
            second = next(b.decode(video=0)).to_ndarray(format='yuv420p')
            self.assertTrue(np.array_equal(first[:1248, 16:718], second[:1248]))

    def test_fifth_segment_timing_and_locked_step_count(self):
        class Event:
            def __init__(self, enable_timing):
                pass

            def record(self, stream):
                pass

            def elapsed_time(self, end):
                return 1.0

        class Cuda:
            def current_stream(self):
                return 'fixture stream'

            def synchronize(self):
                pass

        cuda = Cuda()
        cuda.Event = Event
        timer = longcat15.FiveSegmentTimer(cuda=cuda, clock=count().__next__, shared=('model_load',))
        timer.begin('model_load')
        timer.end('model_load')
        for n in range(1, 6):
            timer.start_segment(n)
            timer.end('conditioning')
            timer.begin('denoising')
            for _ in range(8):
                timer.step_completed()
            timer.end('denoising')
            timer.begin('vae_decode')
            timer.end('vae_decode')
        receipt = timer.finish()
        self.assertEqual([(s['index'], s['denoising_steps']) for s in receipt['segments']], [(x, 8) for x in range(1, 6)])
        with self.assertRaisesRegex(ValueError, 'ORDER'):
            timer.start_segment(6)

    def test_normalize_take_explicit_padding_no_truncation(self):
        import imageio_ffmpeg

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        short = self.wav('short.wav', 14 * 48000)
        dest = self.tmp / 'take.wav'
        with self.assertRaisesRegex(ValueError, 'explicit quiet-tail'):
            adapters.normalize_take(ffmpeg, short, dest)
        out = adapters.normalize_take(ffmpeg, short, dest, allow_tail_padding=True)
        self.assertEqual((out['samples'], out['tail_padding_seconds'], out['creative_review']),
                         (720000, 1, 'UNREVIEWED'))
        with self.assertRaisesRegex(ValueError, 'take duration'):
            adapters.normalize_take(ffmpeg, self.wav('long.wav', 16 * 48000), self.tmp / 'long-out.wav',
                                    allow_tail_padding=True)


if __name__ == '__main__':
    unittest.main()
