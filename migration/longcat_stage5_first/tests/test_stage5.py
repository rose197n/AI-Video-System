"""Targeted CPU checks for the new media and Modal transfer paths."""
import asyncio
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import wave

from stage5 import core as c
from stage5.media import CHUNK, OUTPUTS, export_delivery, inspect_video, sha_file
from stage5.retrieve import receive


class ApprovalTests(unittest.TestCase):
    def test_plan_seals_before_crop_approval_and_execution_requires_both_confirmations(self):
        from datetime import datetime, timedelta
        from PIL import Image
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            Image.new('RGB',(900,1600),'black').save(root/'reference.png')
            with wave.open(str(root/'speech.wav'),'wb') as wav:
                wav.setparams((1,2,48000,0,'NONE',''))
                wav.writeframes(b'\0'*576000*2)
            fake={f:'SYNTHETIC ONLY' for f in ('character_id','identity_revision','prompt','dialogue',
                  'reference_approval','speech_approval')}
            fake.update(reference_path=str(root/'reference.png'),speech_path=str(root/'speech.wav'))
            recipe=root/'operator.json'
            recipe.write_text(json.dumps(fake))
            plan,paths=c.make_plan(recipe)
            self.assertEqual(plan['operator_inputs']['assets']['reference.png']['sha256'],sha_file(paths['reference.png']))
            with self.assertRaisesRegex(c.Blocked,'EXACT_STAGE5_APPROVAL_REQUIRED'):
                c.validate_authorization(plan,c.pending(plan))
            approval = c.pending(plan)
            approval.update(approved=True, operator_evidence='synthetic approval',
                            account_evidence='synthetic account', pricing_evidence='synthetic rates',
                            confirmed_available_credits_usd='6.00',confirmed_paid_spend_limit_usd='0.00',
                            confirmed_pricing=plan['pricing'],
                            expires_at_utc='2026-12-18T01:00:00Z')
            approval.update({f'acknowledge_{k}':True for k in c.ACK})
            with self.assertRaisesRegex(c.Blocked,'OPERATOR_ASSET_USE_CONFIRMATION_REQUIRED'):
                c.validate_authorization(plan,approval)
            approved_assets = {name: item['sha256'] for name,item in plan['operator_inputs']['assets'].items()}
            approval['confirmed_asset_sha256'] = approved_assets
            with self.assertRaisesRegex(c.Blocked,'OPERATOR_CROP_APPROVAL_REQUIRED'):
                c.validate_authorization(plan,approval)
            with self.assertRaisesRegex(c.Blocked,'OPERATOR_CROP_APPROVAL_REQUIRED'):
                c.validate_authorization(plan,dict(approval,confirmed_delivery=dict(plan['delivery'],crop_right=16)))
            approval['confirmed_delivery'] = plan['delivery']
            with self.assertRaisesRegex(c.Blocked,'OPERATOR_ASSET_USE_CONFIRMATION_REQUIRED'):
                c.validate_authorization(plan,dict(approval,confirmed_asset_sha256=dict(approved_assets,**{'speech.wav':'0'*64})))
            review = datetime.fromisoformat(plan['storage']['storage_review_due_at_utc'].replace('Z','+00:00'))
            approval['expires_at_utc'] = (review-timedelta(hours=1)).isoformat()
            with patch.object(c,'datetime',wraps=datetime) as clock:
                clock.now.return_value=review-timedelta(hours=2)
                key, expiry = c.validate_authorization(plan,approval)
                self.assertEqual(key,hashlib.sha256(approval['authorization_id'].encode()).hexdigest())
                self.assertEqual(expiry,(review-timedelta(hours=1)).timestamp())


class MediaTests(unittest.TestCase):
    def test_official_mux_and_exact_display_crop(self):
        import imageio_ffmpeg
        ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
        plan,_=c.make_plan()
        self.assertEqual(sha_file(ffmpeg),plan['ffmpeg_sha256'])
        with tempfile.TemporaryDirectory() as folder:
            job=Path(folder)
            with wave.open(str(job/'speech.wav'),'wb') as wav:
                wav.setparams((1,2,48000,0,'NONE',''))
                wav.writeframes(b'\0'*576000*2)
            # Same encoder, preset, quality, format, FPS, frame workload and
            # shortest-track mux rules as the pinned runner.
            subprocess.run([ffmpeg,'-nostdin','-loglevel','error','-n',
                '-f','lavfi','-i','testsrc2=size=736x1248:rate=25','-i',str(job/'speech.wav'),
                '-t','13.32','-map','0:v:0','-map','1:a:0','-c:v','libx264','-crf','16',
                '-preset','medium','-pix_fmt','yuv420p','-c:a','aac','-shortest',
                '-threads','4',str(job/'native.mp4')],check=True,timeout=75)
            native=inspect_video(job/'native.mp4')
            export_delivery(job,ffmpeg)
            delivery=inspect_video(job/'delivery.mp4',delivery=True)
            self.assertGreaterEqual(native['frames'],300)
            self.assertEqual(delivery['frames'],300)
            print('Native fixture:',native,'delivery fixture:',delivery)


class SdkTests(unittest.TestCase):
    def test_real_sdk_generator_and_read_only_mount(self):
        import modal
        from modal._utils.async_utils import synchronizer
        from modal._utils.blob_utils import MAX_OBJECT_SIZE_BYTES
        from modal._serialization import serialize
        from modal_proto import api_pb2 as pb
        from stage5.backend import define
        from stage4.backend import checked_mount
        plan,_=c.make_plan()
        plan['operator_inputs']=dict(assets={'reference.png':{},'speech.wav':{}})
        metadata=pb.VolumeMetadata(name=plan['storage']['volume'],version=pb.VOLUME_FS_VERSION_V2)
        v=modal.Volume._new_hydrated(plan['storage']['volume_id'],SimpleNamespace(),metadata,skip_reload=True)
        models=v.with_mount_options(read_only=True)
        mount=checked_mount(models,plan['storage'])
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            for name,path in c.source_mounts().items():
                dest=root/name
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(path.read_bytes())
            (root/'media').mkdir()
            for name in plan['operator_inputs']['assets']:
                (root/'media'/name).write_bytes(b'fixture')
            app,fn,image=define(modal,plan,'test',root,models)
            f=synchronizer._translate_in(fn)
            self.assertTrue(f._is_generator)
            self.assertIs(f._spec_.volumes['/models'],synchronizer._translate_in(models))
            self.assertTrue(mount.read_only)
            self.assertEqual(f._spec_.gpus,'H200:1')
            self.assertIsInstance(image,modal.Image)
            stream=fn.remote_gen.aio(plan,'a'*64,12345)
            self.assertTrue(hasattr(stream,'aclose'))
            async def close():
                await stream.aclose()
            asyncio.run(close())
        data=serialize(dict(kind='chunk',name='delivery.mp4',bytes=b'x'*CHUNK,offset=0))
        self.assertLess(len(data),MAX_OBJECT_SIZE_BYTES)
        self.assertLess(len(data)-CHUNK,4096)


class TransferTests(unittest.IsolatedAsyncioTestCase):
    async def test_full_stream_checksums_and_atomic_publication(self):
        plan,events,payload=self.fixture()
        with tempfile.TemporaryDirectory() as where:
            directory=Path(where)
            tasks=set()
            result=await receive(self.stream(events),directory,plan,'a'*64,tasks)
            self.assertEqual(tasks,{'ta-Offline'})
            self.assertEqual(result['verification'],'LOCAL_SHA256_AND_REMOTE_DECODE')
            for name in OUTPUTS:
                self.assertEqual((directory/'video'/name).read_bytes(),payload)
            self.assertEqual(json.loads((directory/'video/receipt.json').read_text()),result)

    async def test_bad_offset_hash_or_incomplete_stream_has_no_published_video(self):
        for variant in ['offset','hash','truncate']:
            plan,events,_=self.fixture()
            if variant=='offset':events[2]['offset']=1
            if variant=='hash':events[2]['bytes']=b'Y'+events[2]['bytes'][1:]
            if variant=='truncate':events.pop()
            with self.subTest(variant=variant),tempfile.TemporaryDirectory() as where:
                with self.assertRaises(ValueError):
                    await receive(self.stream(events),Path(where),plan,'a'*64,set())
                self.assertFalse(list(Path(where).iterdir()))

    @staticmethod
    async def stream(events):
        for item in events:
            yield item

    @staticmethod
    def fixture():
        plan=dict(files=40,bytes=63163395226,manifest_fingerprint='1'*64,fingerprint='2'*64,
                  storage=dict(volume_id='vo-Offline'),image_id='im-Offline')
        payload=b'x'*(CHUNK+3)
        v=dict(schema='longcat.models.v1',verified=True,files=plan['files'],bytes=plan['bytes'],
               manifest_fingerprint=plan['manifest_fingerprint'])
        format=dict(height=1248,fps=25,frames=300,audio_decoded=True,audio_seconds=12.0,av_start_delta_seconds=0.0)
        manifest=dict(files={name:dict(bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest()) for name in OUTPUTS},
                      native=dict(format,width=736),delivery=dict(format,width=702),verification=v,
                      technical='PASS',creative_review='UNREVIEWED')
        events=[dict(kind='started',task_id='ta-Offline',claim_key='a'*64,plan_fingerprint=plan['fingerprint']),
                dict(kind='manifest',metrics=manifest)]
        for name in OUTPUTS:
            events.extend(dict(kind='chunk',name=name,offset=i,bytes=payload[i:i+CHUNK]) for i in [0,CHUNK])
        events.append(dict(kind='complete',task_id='ta-Offline'))
        return plan,events,payload
