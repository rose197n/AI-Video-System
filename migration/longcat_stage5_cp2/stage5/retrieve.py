"""Receive the two MP4 files and publish them together after integrity checks."""
from contextlib import aclosing
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
from time import perf_counter

from .media import CHUNK, OUTPUT_LIMIT, OUTPUTS
from .policy import PARALLEL
from .profile_runner import PER_SEGMENT, PIPELINE_SHA, RUNNER_SHA, SHARED, TIMING_SCHEMA


def seconds(value):
    return type(value) in (float, int) and math.isfinite(value) and value >= 0


def timing_span(value, *, cuda=False):
    keys = {'wall_seconds', 'cuda_seconds'} if cuda else {'wall_seconds'}
    return isinstance(value, dict) and value.keys() == keys and all(seconds(x) for x in value.values())


def check_rank_receipt(profile, rank):
    topology = profile.get('context_parallel',{})
    shared = SHARED if rank == 0 else ('model_load',)
    width,height = PARALLEL['native_geometry']
    decodes = topology.get('decodes',[])
    if (topology.get('rank')!=rank or topology.get('world_size')!=2
        or topology.get('decoder')!=PARALLEL['vae_decode'] or len(decodes)!=4
        or any(x.get('shape')!=[1,3,93,height,width] or x.get('decoded_here') is not (rank==0)
               or x.get('dtype') not in ('torch.bfloat16','torch.float32','torch.float16') for x in decodes)
        or profile.get('schema')!=TIMING_SCHEMA or profile.get('runner_sha256')!=RUNNER_SHA
        or profile.get('pipeline_sha256')!=PIPELINE_SHA or set(profile.get('shared',{}))!=set(shared)
        or len(profile.get('segments',[]))!=4
        or not all(timing_span(span) for span in profile['shared'].values())
        or not all(re.fullmatch(r'[a-f0-9]{64}', profile.get(key, ''))
                   for key in ('timed_runner_sha256', 'timed_pipeline_sha256'))
        or not seconds(profile.get('final_cuda_sync_seconds'))
        or any(s.get('index')!=index or s.get('denoising_steps')!=8
               or not all(timing_span(s.get(name), cuda=True) for name in PER_SEGMENT)
               for index,s in enumerate(profile['segments'],1))):
        raise ValueError('INCOMPLETE_OR_UNBOUND_PROFILE_RECEIPT')


def check_manifest(metrics, plan):
    if (metrics.get('technical')!='PASS' or metrics.get('creative_review')!='UNREVIEWED'
            or set(metrics.get('files',{}))!=set(OUTPUTS)):
        raise ValueError('INVALID_VIDEO_MANIFEST')
    total = 0
    for f in metrics['files'].values():
        if type(f['bytes']) is not int or f['bytes']<=0 or not re.fullmatch(r'[a-f0-9]{64}',f['sha256']):
            raise ValueError('INVALID_VIDEO_MANIFEST')
        total+=f['bytes']
    if total>OUTPUT_LIMIT:
        raise ValueError('OUTPUT_TRANSFER_SIZE_EXCEEDED')
    for side,width in [('native',736),('delivery',702)]:
        m=metrics[side]
        if (m['width'],m['height'],m['fps'])!=(width,1248,25) or not 300<=m['frames']<=333 or (
            side=='delivery' and m['frames']!=300) or m['audio_decoded'] is not True or not (
            abs(m['audio_seconds']-12)<=.05 and abs(m['av_start_delta_seconds'])<=.05):
            raise ValueError('UNVERIFIED_VIDEO_METADATA')
    if metrics['verification']!=dict(schema='longcat.models.v1',verified=True,files=plan['files'],
        bytes=plan['bytes'],manifest_fingerprint=plan['manifest_fingerprint']):
        raise ValueError('MODEL_RECEIPT_MISMATCH')
    profile = metrics.get('profile',{})
    peer = profile.get('peer_rank',{})
    check_rank_receipt(profile,0)
    check_rank_receipt(peer,1)
    if (any(profile[k]!=peer[k] for k in ('timed_runner_sha256','timed_pipeline_sha256'))
        or any(left['dtype']!=right['dtype'] for left,right in
               zip(profile['context_parallel']['decodes'],peer['context_parallel']['decodes']))
        or not all(seconds(profile.get(key)) for key in (
            'unattributed_runner_wall_seconds','native_validation_seconds','delivery_remux_seconds',
            'delivery_validation_and_output_hash_seconds'))):
        raise ValueError('CP_RANK_RECEIPT_MISMATCH')


async def receive(stream, directory, plan, key, task_ids):
    """Read one remote_gen to exhaustion. Discard partial media on failure."""
    task=None
    metrics=None
    done=False
    n=0
    offsets={name:0 for name in OUTPUTS}
    digests={name:hashlib.sha256() for name in OUTPUTS}
    arrivals={name:[] for name in OUTPUTS}
    local_seconds={name:0.0 for name in OUTPUTS}
    with tempfile.TemporaryDirectory(prefix='.incoming-',dir=directory) as scratch:
        staged=Path(scratch)/'video'
        staged.mkdir()
        async with aclosing(stream) as source:
            async for event in source:
                kind=event['kind']
                if done:
                    raise ValueError('EXTRA_OUTPUT_EVENT')
                if kind=='started' and task is None:
                    task=event['task_id']
                    if not re.fullmatch(r'ta-[A-Za-z0-9]+',task) or event['claim_key']!=key or event['plan_fingerprint']!=plan['fingerprint']:
                        raise ValueError('WORKER_IDENTITY_MISMATCH')
                    task_ids.add(task)
                elif kind=='manifest' and task and metrics is None:
                    metrics=event['metrics']
                    check_manifest(metrics,plan)
                elif kind=='chunk' and metrics and n<len(OUTPUTS):
                    arrived=perf_counter()
                    name=OUTPUTS[n]
                    payload=event['bytes']
                    size=metrics['files'][name]['bytes']
                    if (event['name']!=name or event['offset']!=offsets[name] or not isinstance(payload,bytes)
                        or not 0<len(payload)<=CHUNK or offsets[name]+len(payload)>size):
                        raise ValueError('OUTPUT_CHUNK_ORDER_OR_SIZE_INVALID')
                    if not arrivals[name]:
                        arrivals[name].append(arrived)
                    with (staged/name).open('ab') as file:
                        file.write(payload)
                        if offsets[name]+len(payload)==size:
                            file.flush()
                            os.fsync(file.fileno())
                    offsets[name]+=len(payload)
                    digests[name].update(payload)
                    if offsets[name]==size:
                        if digests[name].hexdigest()!=metrics['files'][name]['sha256']:
                            raise ValueError('OUTPUT_CHECKSUM_MISMATCH')
                        arrivals[name].append(arrived)
                        n+=1
                    local_seconds[name]+=perf_counter()-arrived
                elif kind=='complete' and n==len(OUTPUTS) and event['task_id']==task:
                    done=True
                else:
                    raise ValueError('UNEXPECTED_OUTPUT_EVENT')
        if not done:
            raise ValueError('OUTPUT_STREAM_TRUNCATED')
        publication_start=perf_counter()
        receipt=dict(task_id=task,claim_key=key,plan_fingerprint=plan['fingerprint'],
                     image_id=plan['image_id'],volume_id=plan['storage']['volume_id'],
                     verification='LOCAL_SHA256_AND_REMOTE_DECODE',metrics=metrics)
        with (staged/'receipt.json').open('x',encoding='utf8') as file:
            json.dump(receipt,file,indent=2,sort_keys=True,allow_nan=False)
            file.flush()
            os.fsync(file.fileno())
        dest=Path(directory)/'video'
        if dest.exists():
            raise ValueError('VIDEO_OUTPUT_ALREADY_PRESENT')
        staged.rename(dest)
        published=perf_counter()
        from .core import atomic
        atomic(Path(directory)/'transfer-timings.json',dict(
            claim_key=key, plan_fingerprint=plan['fingerprint'], task_id=task,
            first_to_last_chunk_seconds=arrivals[OUTPUTS[-1]][1]-arrivals[OUTPUTS[0]][0],
            complete_stream_to_publish_seconds=published-publication_start,
            files={name:dict(bytes=offsets[name],first_to_last_chunk_seconds=arrivals[name][1]-arrivals[name][0],
                             local_write_and_verify_seconds=local_seconds[name]) for name in OUTPUTS}))
        return receipt
