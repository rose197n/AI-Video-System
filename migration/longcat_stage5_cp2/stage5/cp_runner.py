"""Run the unchanged LongCat recipe across two ranks with full-frame decode."""

import ast
from datetime import timedelta
import os
from pathlib import Path
import sys

from .policy import PARALLEL
from .profile_runner import PhaseTimer, SHARED, run, timed_sources


def replace_lines(source, replacements):
    lines = source.splitlines(keepends=True)
    for start, end, replacement in sorted(replacements, reverse=True):
        lines[start - 1:end] = [replacement]
    return ''.join(lines)


def cp_sources(runner_bytes, pipeline_bytes):
    """Apply three narrowly scoped edits after verifying both upstream sources."""
    runner, pipeline = timed_sources(runner_bytes, pipeline_bytes)
    generate, = (n for n in ast.parse(runner).body
                 if isinstance(n, ast.FunctionDef) and n.name == 'generate')
    init, = (n for n in generate.body if isinstance(n, ast.Expr)
             and ast.unparse(n.value).startswith("dist.init_process_group("))
    speech, = (n for n in generate.body if isinstance(n, ast.If)
               and any(isinstance(x, ast.Call) and isinstance(x.func, ast.Name)
                       and x.func.id == 'separate_vocals' for x in ast.walk(n)))
    send = speech.body[-1]
    receive, = speech.orelse
    if (ast.unparse(send.test) != 'context_parallel_util.get_cp_size() > 1'
            or ast.unparse(receive.test) != ast.unparse(send.test)
            or len(send.body) != 4 or len(receive.body) != 5 or receive.orelse):
        raise ValueError('CP_AUDIO_OVERLAY_MISMATCH')
    runner = replace_lines(runner, [
        (init.lineno, init.end_lineno, '    _stage5_cp.initialize()\n'),
        (send.lineno, receive.end_lineno,
         '        full_audio_emb = _stage5_cp.share_audio(full_audio_emb)\n'
         '    else:\n'
         '        full_audio_emb = _stage5_cp.share_audio(None)\n'),
    ])
    decoder, = (n for n in ast.walk(ast.parse(pipeline)) if isinstance(n, ast.FunctionDef)
                and n.name == '_decode_video_latents')
    pipeline = replace_lines(pipeline, [
        (decoder.body[0].lineno, decoder.end_lineno,
         '        return _stage5_cp.decode(self, latents)\n'),
    ])
    return runner, pipeline


class ContextParallel:
    def __init__(self, torch, rank, rendezvous, collectives=None):
        self.torch = torch
        self.dist = collectives if collectives is not None else torch.distributed
        self.rank = rank
        self.rendezvous = rendezvous
        self.device = f'cuda:{rank}' if collectives is None else 'cpu'
        self.dtypes = (torch.bfloat16, torch.float32, torch.float16)
        self.decodes = []

    def initialize(self):
        cuda = self.torch.cuda
        if (cuda.device_count() != PARALLEL['ranks']
                or not all(cuda.can_device_access_peer(i, 1 - i) for i in (0, 1))):
            raise ValueError('CP_REQUIRES_TWO_PEER_ACCESSIBLE_GPUS')
        self.dist.init_process_group(backend='nccl', init_method=self.rendezvous.as_uri(),
                                     rank=self.rank, world_size=PARALLEL['ranks'],
                                     timeout=timedelta(seconds=480))

    def broadcast_tensor(self, source, dimensions):
        """Carry exact shape and dtype without converting either rank's payload."""
        torch = self.torch
        if self.rank == 0:
            if source is None or source.ndim != dimensions or source.dtype not in self.dtypes:
                raise ValueError('CP_TENSOR_CONTRACT_INVALID')
            tensor = source.contiguous()
            header = torch.tensor([*tensor.shape, self.dtypes.index(tensor.dtype)],
                                  dtype=torch.int64, device=self.device)
        else:
            if source is not None:
                raise ValueError('CP_NONROOT_TENSOR_SUPPLIED')
            header = torch.empty(dimensions + 1, dtype=torch.int64, device=self.device)
        self.dist.broadcast(header, src=0)
        if self.rank != 0:
            *shape, dtype = header.tolist()
            if not all(0 < n <= 16384 for n in shape) or not 0 <= dtype < len(self.dtypes):
                raise ValueError('CP_INVALID_TENSOR_HEADER')
            tensor = torch.empty(shape, dtype=self.dtypes[dtype], device=self.device)
        self.dist.broadcast(tensor, src=0)
        return tensor

    def share_audio(self, embeddings):
        return self.broadcast_tensor(embeddings, dimensions=3)

    def decode(self, pipeline, latents):
        # This is the profile A decoder call, on the entire frame and rank 0.
        source = pipeline.vae.decode(latents, return_dict=False)[0] if self.rank == 0 else None
        decoded = self.broadcast_tensor(source, dimensions=5)
        width, height = PARALLEL['native_geometry']
        if tuple(decoded.shape) != (1, 3, 93, height, width):
            raise ValueError('CP_NATIVE_DECODE_SHAPE_MISMATCH')
        self.decodes.append(dict(shape=list(decoded.shape), dtype=str(decoded.dtype),
                                 decoded_here=self.rank == 0))
        return decoded


def main():
    import torch

    rank = int(os.environ['RANK'])
    if (rank not in (0, 1) or os.environ.get('LOCAL_RANK') != str(rank)
            or os.environ.get('WORLD_SIZE') != '2'):
        raise ValueError('CP_RANK_CONTRACT_INVALID')
    cp = ContextParallel(torch, rank, Path(os.environ['LONGCAT_CP_RENDEZVOUS']))
    shared = SHARED if rank == 0 else ('model_load',)
    metadata = {'rank': rank, 'world_size': PARALLEL['ranks'],
                'decoder': PARALLEL['vae_decode'], 'decodes': cp.decodes}
    try:
        run(Path(sys.argv[1]), sources=cp_sources, timing=PhaseTimer(shared=shared),
            bindings={'_stage5_cp': cp}, receipt_extra={'context_parallel': metadata})
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()


if __name__ == '__main__':
    main()
