"""Migration-only CPU regression, with synthetic bytes and no network/GPU."""
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from preflight.step3c4 import core
from preflight.longcat_cost import config
from preflight.step3c4.runtime import prepare_runtime as prep
from preflight.step3c4.runtime import gpu_numerics

CANDIDATE=Path(__file__).resolve().parents[1]

def versions(path):return dict(re.findall(r'^([\w.-]+)==([^\s\\]+)',path.read_text(),re.M))

class MigrationTests(unittest.TestCase):
    def test_original_91_lock_byte_identity(self):
        before=json.loads((CANDIDATE/'evidence/workspace-baseline.json').read_text())
        self.assertEqual(prep.sha(prep.ROOT/'requirements.lock'),before['preflight/step3c4/runtime/requirements.lock']['sha256'])
        self.assertEqual(len(versions(prep.ROOT/'requirements.lock')),91)

    def test_combined_sdk_does_not_change_any_original_version(self):
        old=versions(prep.ROOT/'requirements.lock');new=versions(prep.ROOT/'runtime-requirements.lock')
        self.assertEqual(len(new),116);self.assertEqual(new['modal'],'1.7.0')
        self.assertTrue(all(new[n]==v for n,v in old.items()))

    def test_116_exact_versions_checked(self):
        pinned=versions(prep.ROOT/'runtime-requirements.lock')
        with patch.object(prep.metadata,'version',side_effect=lambda n:pinned[n]):self.assertEqual(prep.verify_versions(),116)
        with patch.object(prep.metadata,'version',return_value='0'):
            with self.assertRaisesRegex(ValueError,'VERSION_CHANGED'):prep.verify_versions()

    def test_accepted_system_closure_byte_identity(self):
        before=json.loads((CANDIDATE/'evidence/workspace-baseline.json').read_text())
        self.assertEqual(prep.sha(prep.ROOT/'system-packages.json'),before['validation/native_gates/evidence/ubuntu-package-manifest.json']['sha256'])
        _,packages=prep.specs();self.assertEqual(len(packages),42)
        self.assertTrue(all(len(p['SHA256'])==64 and p['Version'] and isinstance(p.get('Depends',''),str) for p in packages))

    def test_publisher_integrity_absence_explicit(self):
        m,_=prep.specs();fa=m['flash_attention']
        self.assertIsNone(fa['publisher_digest']);self.assertFalse(fa['publisher_signature_verified'])
        self.assertEqual(fa['attestation_http_status'],404)
        self.assertEqual(fa['sha256'],'58853b28a5a926cae14402bfd8d4d93a45ebf8f9e79533f37ab09d0d77a99c05')

    def test_model_and_runner_preserved(self):
        before=json.loads((CANDIDATE/'evidence/workspace-baseline.json').read_text())
        for name in ['models.json','runtime/execute.py','runtime/probe.py']:
            self.assertEqual(prep.sha(core.ROOT/name),before['preflight/step3c4/'+name]['sha256'])
        self.assertEqual(core.BASELINE['precision'],'bf16');self.assertEqual(core.BASELINE['steps'],8)
        self.assertEqual(core.BASELINE,prep.specs()[0]['generation_baseline'])
        self.assertEqual((core.BASELINE['native_width'],core.BASELINE['native_height']),(736,1248))

    def test_hash_verified_download_and_reuse(self):
        data=b'SYNTHETIC RUNTIME ONLY';digest=hashlib.sha256(data).hexdigest();calls=[]
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'artifact';opener=lambda *a,**k:calls.append(1) or io.BytesIO(data)
            prep.fetch('https://archive.ubuntu.com/ubuntu/pool/main/synthetic',path,digest,len(data),time.monotonic()+10,opener)
            prep.fetch('https://archive.ubuntu.com/ubuntu/pool/main/synthetic',path,digest,len(data),time.monotonic()+10,opener)
            self.assertEqual(calls,[1]);self.assertEqual(path.read_bytes(),data)

    def test_hash_failure_is_atomic_no_ready_artifact(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'artifact'
            with self.assertRaisesRegex(ValueError,'INTEGRITY'):
                prep.fetch('https://archive.ubuntu.com/ubuntu/pool/main/synthetic',path,'0'*64,3,time.monotonic()+10,lambda *a,**k:io.BytesIO(b'bad'))
            self.assertFalse(path.exists());self.assertFalse(list(Path(t).iterdir()))

    def test_cached_corruption_never_silently_redownloads(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'artifact';path.write_bytes(b'bad')
            with self.assertRaisesRegex(ValueError,'CACHED_ARTIFACT'):
                prep.fetch('https://archive.ubuntu.com/ubuntu/pool/main/synthetic',path,'0'*64,3,time.monotonic()+10,lambda *a,**k:self.fail('NO RETRY'))

    def test_unofficial_origin_and_expired_deadline_block(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaisesRegex(ValueError,'ORIGIN'):
                prep.fetch('https://third-party.invalid/wheel',Path(t)/'a','0'*64,3,time.monotonic()+10)
            with self.assertRaises(TimeoutError):
                prep.fetch('https://archive.ubuntu.com/ubuntu/pool/main/synthetic',Path(t)/'a','0'*64,3,time.monotonic()-1)

    def test_wheel_install_cannot_resolve_or_compile(self):
        command=prep.wheel_command('synthetic.whl')
        for flag in ['--no-index','--no-deps','--only-binary=:all:','--no-cache-dir']:self.assertIn(flag,command)
        self.assertNotIn('--no-build-isolation',command)

    def test_preparation_flow_checks_artifacts_before_install_and_emits_bound_receipt(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'runtime';root.mkdir();calls=[];verified=[]
            manifest={'flash_attention':{'url':'https://github.com/Dao-AILab/flash-attention/releases/download/v2.7.4.post1/synthetic.whl',
                'name':'synthetic.whl','sha256':'b'*64,'bytes':3}}
            system=[dict(Package='SYNTHETIC',Filename='pool/main/synthetic.deb',SHA256='a'*64,Size='3')]
            def fetched(url,target,*args):verified.append(str(target));return Path(target)
            def executed(command,**kwargs):
                self.assertGreater(kwargs['timeout'],0);calls.append(command)
                if command[0]=='dpkg':self.assertEqual(len(verified),1)
                if 'synthetic.whl' in str(command):self.assertEqual(len(verified),2)
                return SimpleNamespace(stdout='{"imports_passed":true,"commercial_mdx_only":true,"no_gpu_build":true}\n')
            with patch.object(prep,'ROOT',root),patch.object(prep,'specs',return_value=(manifest,system)),\
                 patch.object(prep,'fetch',side_effect=fetched),patch.object(prep,'verify_versions',return_value=116),\
                 patch.object(prep,'runtime_fingerprint',return_value='SYNTHETIC'),patch.object(prep.metadata,'version',return_value='1.7.0'),\
                 patch.object(prep.subprocess,'run',side_effect=executed),patch.dict('os.environ',{},clear=False):
                prep.install(Path(t)/'cache')
            receipt=json.loads((Path(t)/'runtime-imports.json').read_text())
            self.assertEqual(receipt['runtime_fingerprint'],'SYNTHETIC');self.assertEqual(receipt['flash_wheel_sha256'],'b'*64)
            self.assertTrue(any('--require-hashes' in command for command in calls))
            self.assertFalse(any('nvcc' in str(command) or '--no-build-isolation' in command for command in calls))

    def test_bad_preparation_artifact_cannot_install_or_publish_receipt(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'runtime';root.mkdir()
            system=[dict(Filename='pool/main/synthetic',SHA256='0'*64,Size='3')]
            with patch.object(prep,'ROOT',root),patch.object(prep,'specs',return_value=({},system)),\
                 patch.object(prep,'fetch',side_effect=ValueError('ARTIFACT_INTEGRITY_FAILED')),\
                 patch.object(prep.subprocess,'run') as execute,patch.dict('os.environ',{},clear=False):
                with self.assertRaisesRegex(ValueError,'INTEGRITY'):prep.install(Path(t)/'cache')
            execute.assert_not_called();self.assertFalse((Path(t)/'runtime-imports.json').exists())

    def test_runtime_and_fresh_namespace_bound_to_plan(self):
        p=config.make_plan();self.assertEqual(p['runtime_fingerprint'],prep.runtime_fingerprint())
        self.assertEqual(p['storage']['claims'],'longcat-migration-claims-v1')
        p['runtime_fingerprint']='0'*64;p['fingerprint']=config.fingerprint(p)
        with self.assertRaisesRegex(config.Blocked,'RUNTIME_CHANGED'):config.validate(p)

    def test_active_old_plan_rejected(self):
        p=config.make_plan();p['schema']='longcat.cost.v1';p['fingerprint']=config.fingerprint(p)
        with self.assertRaisesRegex(config.Blocked,'INVALID_COST_PLAN'):config.validate(p)

    def test_review_templates_are_never_approved(self):
        for phase in config.PROFILES:
            p=config.make_plan(phase);a=config.auth_template(p)
            self.assertFalse(a['approved']);self.assertIsNone(a['operator_evidence']);self.assertEqual(a['authorization_id'],'UNRESOLVED')

    def test_semantic_fingerprint_portable_and_sensitive(self):
        p=config.make_plan();p['assets']=[dict(path='C:/fixture',sha256='a'*64)]
        other=deepcopy(p);other['assets'][0]['path']='/other-machine/fixture'
        self.assertEqual(config.fingerprint(p),config.fingerprint(other))
        other['runtime_fingerprint']='b'*64;self.assertNotEqual(config.fingerprint(p),config.fingerprint(other))

    def test_candidate_cli_refuses_even_explicit_execute(self):
        from preflight.longcat_cost.__main__ import main
        with patch.object(sys,'argv',['candidate','run','--execute','--plan','not-read','--authorization','not-read']):
            with self.assertRaisesRegex(config.Blocked,'NOT_PROMOTED'):main()

    def test_gpu_numerical_gate_rejects_nonfinite_and_large_error(self):
        self.assertTrue(gpu_numerics.acceptable(dict(finite=True,allclose=True,relative_rms=.001)))
        self.assertFalse(gpu_numerics.acceptable(dict(finite=False,allclose=True,relative_rms=.001)))
        self.assertFalse(gpu_numerics.acceptable(dict(finite=True,allclose=True,relative_rms=.02)))

    def test_stage_budget_math_and_no_authorization(self):
        from decimal import Decimal as D
        data=json.loads((CANDIDATE/'validation-stages.json').read_text())
        for stage in data['stages']:
            self.assertFalse(stage['approved']);self.assertLess(D(stage['calculated_full_resource_scenario_usd']),D(stage['max_gross_usd']))
        self.assertEqual(sum(D(s['max_gross_usd']) for s in data['stages']),D('10.00'))
        self.assertEqual(data['proposed_entire_validation_envelope_usd'],'12.00')

if __name__=='__main__':unittest.main()
