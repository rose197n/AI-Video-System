"""Receive the two MP4 files and publish them together after integrity checks."""
from contextlib import aclosing
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

from .media import CHUNK, OUTPUT_LIMIT, OUTPUTS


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


async def receive(stream, directory, plan, key, task_ids):
    """Read one remote_gen to exhaustion. Discard partial media on failure."""
    task=None
    metrics=None
    done=False
    n=0
    offsets={name:0 for name in OUTPUTS}
    digests={name:hashlib.sha256() for name in OUTPUTS}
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
                    name=OUTPUTS[n]
                    payload=event['bytes']
                    size=metrics['files'][name]['bytes']
                    if (event['name']!=name or event['offset']!=offsets[name] or not isinstance(payload,bytes)
                        or not 0<len(payload)<=CHUNK or offsets[name]+len(payload)>size):
                        raise ValueError('OUTPUT_CHUNK_ORDER_OR_SIZE_INVALID')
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
                        n+=1
                elif kind=='complete' and n==len(OUTPUTS) and event['task_id']==task:
                    done=True
                else:
                    raise ValueError('UNEXPECTED_OUTPUT_EVENT')
        if not done:
            raise ValueError('OUTPUT_STREAM_TRUNCATED')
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
        return receipt
