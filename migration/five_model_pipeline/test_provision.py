import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import provision


class ProvisionTests(unittest.TestCase):
    def test_plan_pins_revisions_and_leaves_unresolved_assets_blocked(self):
        for model in provision.MODELS:
            with self.subTest(model=model):
                result = provision.artifact_plan(model, Path('/opt/runtime source'), Path('/tmp/incoming'))
                spec = provision.specification(model)
                self.assertIn(spec['commit'], result['source_commands'][1])
                self.assertNotIn('/resolve/main/', str(result['artifacts']))
                self.assertEqual(len(result['artifacts']), len(provision.artifact_rows(spec)))
                for record in result['artifacts']:
                    if record.get('integrity') == 'trusted_full_sha256_required':
                        self.assertNotIn('command', record)
                        self.assertEqual(record['status'], 'REVIEW_AND_FULL_SHA256_REQUIRED_BEFORE_STAGING')

    def test_wheel_lock_rejects_remote_sources_and_version_ranges(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'deps.lock'
            ok = 'torch==2.6.0+cu124 --hash=sha256:' + 'a' * 64
            path.write_text(ok, encoding='utf-8')
            self.assertEqual(provision.safe_lock(path), {'torch': '2.6.0+cu124'})
            for line in ('--extra-index-url https://example.test', 'torch>=2.6',
                         'torch @ https://example.test/torch.whl', ok + '\n' + ok):
                path.write_text(line, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'lock|duplicate'):
                    provision.safe_lock(path)

    def test_staging_preflights_all_artifacts_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as root:
            checkout, inbox = (Path(root) / child for child in ('checkout', 'inbox'))
            checkout.mkdir()
            inbox.mkdir()
            paths = ['models/a', 'models/b']
            data = b'test-only artifact'
            digest = hashlib.sha256(data).hexdigest()
            spec = dict(weights=[dict(files=[dict(path=name, bytes=len(data), publisher_sha256=digest)
                                             for name in paths])], extras=[])
            (inbox / 'models').mkdir()
            (inbox / paths[0]).write_bytes(data)
            with patch('provision.verify_checkout'), patch('provision.specification', return_value=spec):
                with self.assertRaisesRegex(ValueError, 'missing'):
                    provision.stage_artifacts('qwen3_tts', checkout, inbox, {})
                self.assertFalse((checkout / paths[0]).exists())
                (inbox / paths[1]).write_bytes(data)
                output = provision.stage_artifacts('qwen3_tts', checkout, inbox, {})
                self.assertEqual(output['files'], dict.fromkeys(paths, digest))
                (checkout / paths[0]).write_bytes(b'changed locally')
                with self.assertRaises(ValueError):
                    provision.stage_artifacts('qwen3_tts', checkout, inbox, {})
                self.assertEqual((checkout / paths[0]).read_bytes(), b'changed locally')


if __name__ == '__main__':
    unittest.main()
