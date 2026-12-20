"""Timing-only source overlay for the fixed Stage 5 benchmark."""
import ast
from dataclasses import dataclass
import hashlib
from importlib.machinery import SourceFileLoader
import importlib.util
import json
import math
from pathlib import Path
import sys
import time
from types import ModuleType

from .media import RUNNER, RUNNER_SHA

PIPELINE = 'longcat_video.pipeline_longcat_video_avatar'
PIPELINE_SHA = '99046f994d722bd7289a2abedc39d34518969369f268f2ac4833b9e1e3e0e63d'
TIMING_SCHEMA = 'longcat.stage5.phase-timings.v1'
SHARED = ('model_load', 'audio_conditioning', 'native_encode')
PER_SEGMENT = ('conditioning', 'denoising', 'vae_decode')


@dataclass
class Span:
    start_ns: int
    start_event: object | None = None
    stop_ns: int | None = None
    stop_event: object | None = None


class PhaseTimer:
    """CPU wall spans and CUDA event spans use their own clocks."""

    def __init__(self, cuda=None, clock=time.perf_counter_ns, shared=SHARED):
        self.cuda = cuda
        self.clock = clock
        self.shared = shared
        self.segment = 0
        self.steps = {}
        self.spans = {}
        self.open_key = None
        self.stream = None

    def _event(self):
        if self.cuda is None:
            from torch import cuda
            self.cuda = cuda
        stream = self.cuda.current_stream()
        if self.stream is None:
            self.stream = stream
        if stream != self.stream:
            raise ValueError('PROFILE_CUDA_STREAM_CHANGED')
        event = self.cuda.Event(enable_timing=True)
        event.record(stream)
        return event

    def start_segment(self, segment):
        if self.open_key is not None or segment != self.segment + 1 or segment > 4:
            raise ValueError('PROFILE_SEGMENT_ORDER')
        self.segment = segment
        self.steps[segment] = 0
        self.begin('conditioning')

    def begin(self, name):
        gpu = name in PER_SEGMENT
        key = (self.segment if gpu else 0, name)
        if self.open_key is not None or key in self.spans or (gpu and not self.segment) or (
            not gpu and name not in self.shared
        ):
            raise ValueError('PROFILE_PHASE_ORDER')
        event = self._event() if gpu else None
        self.spans[key] = Span(self.clock(), event)
        self.open_key = key

    def end(self, name):
        key = (self.segment if name in PER_SEGMENT else 0, name)
        if key != self.open_key:
            raise ValueError('PROFILE_PHASE_ORDER')
        span = self.spans[key]
        span.stop_ns = self.clock()
        if span.stop_ns < span.start_ns:
            raise ValueError('PROFILE_CLOCK_REVERSED')
        if span.start_event is not None:
            span.stop_event = self._event()
        self.open_key = None

    def step_completed(self):
        if self.open_key != (self.segment, 'denoising'):
            raise ValueError('PROFILE_STEP_OUTSIDE_DENOISING')
        self.steps[self.segment] += 1

    def finish(self):
        expected = {(0, name) for name in self.shared} | {
            (n, name) for n in range(1, 5) for name in PER_SEGMENT
        }
        if self.open_key is not None or self.spans.keys() != expected or self.steps != dict.fromkeys(range(1, 5), 8):
            raise ValueError('PROFILE_INCOMPLETE')
        # The native encoder has already finished. Resolve all CUDA events
        # with one barrier, outside every measured generation phase.
        start = self.clock()
        self.cuda.synchronize()
        sync_seconds = (self.clock() - start) / 1e9
        def collect(key):
            span = self.spans[key]
            wall = (span.stop_ns - span.start_ns) / 1e9
            result = {'wall_seconds': wall}
            if span.start_event is not None:
                result['cuda_seconds'] = span.start_event.elapsed_time(span.stop_event) / 1000
            if any(not math.isfinite(value) or value < 0 for value in result.values()):
                raise ValueError('PROFILE_TIMING_INVALID')
            return result

        result = dict(schema=TIMING_SCHEMA, final_cuda_sync_seconds=sync_seconds,
                      shared={name: collect((0, name)) for name in self.shared}, segments=[])
        for n in range(1, 5):
            result['segments'].append(dict(index=n, denoising_steps=self.steps[n],
                **{name: collect((n, name)) for name in PER_SEGMENT}))
        return result


class Overlay:
    """Only insert calls at unique anchors in verified original bytes."""

    def __init__(self, raw, expected_hash):
        if hashlib.sha256(raw).hexdigest() != expected_hash:
            raise ValueError('PROFILE_SOURCE_CHECKSUM_MISMATCH')
        self.source = raw.decode('utf8')
        self.lines = self.source.splitlines(keepends=True)
        self.insertions = {}

    def anchor(self, scope, prefix, *statements, after=False):
        matches = [i for i in range(scope.lineno - 1, scope.end_lineno)
                   if self.lines[i].lstrip().startswith(prefix)]
        if len(matches) != 1:
            raise ValueError('PROFILE_SOURCE_ANCHOR_MISMATCH')
        i, = matches
        line = self.lines[i]
        indent = line[:len(line) - len(line.lstrip())]
        self.insert(i + int(after), indent, *statements)

    def insert(self, index, indent, *statements):
        lines = self.insertions.setdefault(index, [])
        lines.extend(indent + '_stage5_timing.' + statement + '\n' for statement in statements)

    def method(self, name):
        methods = [node for node in ast.walk(ast.parse(self.source))
                   if isinstance(node, ast.FunctionDef) and node.name == name]
        if len(methods) != 1:
            raise ValueError('PROFILE_SOURCE_METHOD_MISMATCH')
        return methods[0]

    def build(self):
        return ''.join(line for i, original in enumerate(self.lines)
                       for line in [*self.insertions.get(i, ()), original])


def timed_sources(runner_bytes, pipeline_bytes):
    runner = Overlay(runner_bytes, RUNNER_SHA)
    body = runner.method('generate')
    runner.anchor(body, 'tokenizer = AutoTokenizer.from_pretrained(', "begin('model_load')")
    runner.anchor(body, 'pipe.to(local_rank)', "end('model_load')", after=True)
    runner.anchor(body, 'speech_array, sr = separate_vocals(', "begin('audio_conditioning')")
    runner.anchor(body, 'if torch.isnan(full_audio_emb).any():', "end('audio_conditioning')")
    runner.anchor(body, 'indices = torch.arange(2 * 2 + 1)', 'start_segment(1)')
    runner.anchor(body, 'audio_start_idx = audio_start_idx + ', 'start_segment(segment_idx + 1)')
    mux_call = 'save_video_ffmpeg(output_tensor, os.path.join(output_dir, f"video_continue_'
    runner.anchor(body, mux_call, "begin('native_encode')")
    runner.anchor(body, mux_call, "end('native_encode')", after=True)

    pipeline = Overlay(pipeline_bytes, PIPELINE_SHA)
    for name in ('generate_ai2v', 'generate_avc'):
        method = pipeline.method(name)
        header = 'with tqdm(total=len(timesteps), desc="Denoising")'
        pipeline.anchor(method, header, "end('conditioning')", "begin('denoising')")
        loops = [node for node in ast.walk(method) if isinstance(node, ast.For)
                 and ast.unparse(node.iter) == 'enumerate(timesteps)']
        if len(loops) != 1:
            raise ValueError('PROFILE_DENOISING_LOOP_MISMATCH')
        loop, = loops
        pipeline.anchor(loop, 'if i == len(timesteps) - 1 or ', 'step_completed()')
        indent = ' ' * loop.col_offset
        pipeline.insert(loop.end_lineno, indent, "end('denoising')")
        decode = 'output_video = self._decode_video_latents(latents)'
        pipeline.anchor(method, decode, "begin('vae_decode')")
        pipeline.anchor(method, decode, "end('vae_decode')", after=True)
    return runner.build(), pipeline.build()


class PipelineOverlayLoader(SourceFileLoader):
    """Supply the timed code only when the runner imports the pinned pipeline."""

    def __init__(self, spec, code, bindings):
        super().__init__(spec.name, spec.origin)
        self.spec = spec
        self.code = code
        self.bindings = bindings

    def find_spec(self, fullname, path, target=None):
        if fullname == self.name:
            return self.spec
        return None

    def exec_module(self, module):
        module.__dict__.update(self.bindings)
        exec(self.code, module.__dict__)


def run(timings_path, *, sources=timed_sources, timing=None, bindings=None, receipt_extra=None):
    expected = Path(RUNNER).parent / (PIPELINE.replace('.', '/') + '.py')
    runner, pipeline = sources(Path(RUNNER).read_bytes(), expected.read_bytes())
    timing = PhaseTimer() if timing is None else timing
    bindings = dict(bindings or {}, _stage5_timing=timing)
    argv, path, previous_main = sys.argv, sys.path[:], sys.modules['__main__']
    sys.argv = [RUNNER, *argv[2:]]
    sys.path[0] = str(Path(RUNNER).parent)
    try:
        spec = importlib.util.find_spec(PIPELINE)
        if spec is None or not spec.origin or Path(spec.origin) != expected or PIPELINE in sys.modules:
            raise ValueError('PROFILE_PIPELINE_ORIGIN_MISMATCH')
        loader = PipelineOverlayLoader(spec, compile(pipeline, str(expected), 'exec'), bindings)
        spec.loader = loader
        main = ModuleType('__main__')
        main.__dict__.update(__file__=RUNNER, **bindings)
        sys.modules['__main__'] = main
        sys.meta_path.insert(0, loader)
        try:
            exec(compile(runner, RUNNER, 'exec'), main.__dict__)
        finally:
            sys.meta_path.remove(loader)
    finally:
        sys.argv, sys.path[:], sys.modules['__main__'] = argv, path, previous_main
    value = timing.finish()
    value.update(runner_sha256=RUNNER_SHA, pipeline_sha256=PIPELINE_SHA,
                 timed_runner_sha256=hashlib.sha256(runner.encode()).hexdigest(),
                 timed_pipeline_sha256=hashlib.sha256(pipeline.encode()).hexdigest())
    value.update(receipt_extra or {})
    with timings_path.open('x', encoding='utf8') as output:
        json.dump(value, output, allow_nan=False)


if __name__ == '__main__':
    run(Path(sys.argv[1]))
