"""Single-connection upload to the empty, already allocated model cache. No compute."""
import asyncio
import json
import time
from pathlib import PurePosixPath
import aiohttp
from modal.client import _Client
from modal._utils.blob_utils import FileUploadSpec2
from modal_proto import api_pb2 as pb
from correction_run import CACHE, OUT, RUN, STAGES, note


async def transfer(stub,session,cache,src):
    # Modal SDK 1.7.0 Volume v2 protocol. Request absent blocks, upload each
    # once, then atomically publish the file with the returned block receipts.
    spec = await FileUploadSpec2.from_path(src,PurePosixPath('/staged/'+src.name),asyncio.Semaphore(1),0o600)
    req=pb.VolumePutFiles2Request
    responses={}
    async def publish():
        blocks=[req.Block(contents_sha256=b.contents_sha256,put_response=responses.get(b.contents_sha256))
                for b in spec.blocks]
        f=req.File(path=spec.path,mode=spec.mode,size=spec.size,blocks=blocks)
        reply=await stub.VolumePutFiles2(req(volume_id=cache,files=[f],disallow_overwrite_existing_files=True),
                                         retry=None,timeout=45)
        return reply.missing_blocks
    todo=await publish()
    print(src.name,len(todo),'missing blocks',flush=True)
    with src.open('rb') as stream:
        for i,needed in enumerate(todo):
            block=spec.blocks[needed.block_index]
            if block.contents_sha256 in responses:
                continue
            stream.seek(block.start)
            data=stream.read(block.end-block.start)
            try:
                async with session.put(needed.put_url,data=data,allow_redirects=False) as reply:
                    if not 200<=reply.status<300:
                        raise RuntimeError('status '+str(reply.status))
                    responses[block.contents_sha256]=await reply.read()
            except Exception as exc:
                raise RuntimeError(f'{src.name} block {i} failed {type(exc).__name__}') from None
            if i%10==0:
                print('Uploaded',i+1,'of',len(todo),flush=True)
    if todo and await publish():
        raise RuntimeError('missing block after single upload')


async def main():
    client=await _Client.from_env()
    s=client._stub
    cache_id=(RUN/(CACHE+'.id')).read_text()
    vs=await s.VolumeList(pb.VolumeListRequest(environment_name='main'),retry=None,timeout=20)
    assert any(v.volume_id==cache_id and v.label==CACHE for v in vs.items)
    assert '"call":' not in (RUN/'run.jsonl').read_text()
    with (RUN/'direct-transfer.claim').open('x') as record:
        record.write('Authorize one corrected transfer and CPU staging within the existing ceiling')
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=180),connector=aiohttp.TCPConnector(limit=1)) as session:
        for name in STAGES:
            src=OUT/(name+'.tgz')
            t=time.monotonic()
            await transfer(s,session,cache_id,src)
            note(staged=name,bytes=src.stat().st_size,upload_s=round(time.monotonic()-t,2))


if __name__=='__main__':
    asyncio.run(asyncio.wait_for(main(),1800))
