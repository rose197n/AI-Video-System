"""Static local ranks that inherit the controller's bounded POSIX process group."""

from contextlib import ExitStack
from pathlib import Path
import re
import subprocess
import time


def cp_command(command):
    args = command[:]
    index = args.index('--context_parallel_size') + 1
    if args[index] != '1' or args.count('--context_parallel_size') != 1:
        raise ValueError('CP_LOCKED_BASE_COMMAND_REQUIRED')
    args[index] = '2'
    return args


def rank_command(command, timing_path):
    return [*command[:3], '-m', 'stage5.cp_runner', str(timing_path), *command[4:]]


def failure_code(rank, returncode, log):
    with log.open('rb') as stream:
        stream.seek(max(0, log.stat().st_size - 65536))
        tail = stream.read().decode('utf8', 'replace')
    segments = re.findall(r'Generating segment ([1-4])/4', tail)
    kinds = re.findall(r'^([\w.]+(?:Error|Exception)):', tail, re.M)
    segment = segments[-1] if segments else 'UNKNOWN'
    kind = kinds[-1].split('.')[-1][:50] if kinds else 'UNKNOWN'
    return f'RUNNER_FAILED_EXIT_{returncode}_RANK_{rank}_SEGMENT_{segment}_ERROR_{kind}'


def stop_ranks(processes):
    for process in processes:
        if process.poll() is None:
            process.terminate()
    for process in processes:
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=3)


def run_ranks(command, env, job, timeout):
    """Launch ranks once; stop the peer if either fails or the deadline expires."""
    job = Path(job)
    rendezvous = job/'nccl-rendezvous'
    if rendezvous.exists():
        raise ValueError('CP_RENDEZVOUS_ALREADY_EXISTS')
    timing_paths = [job/f'rank{n}-timings.json' for n in (0, 1)]
    logs = [job/f'process-rank{n}.log' for n in (0, 1)]
    processes = []
    stop_at = time.monotonic() + timeout
    with ExitStack() as stack:
        try:
            for rank, (timing, log) in enumerate(zip(timing_paths, logs)):
                stream = stack.enter_context(log.open('xb'))
                rank_env = dict(env, RANK=str(rank), LOCAL_RANK=str(rank), WORLD_SIZE='2',
                                LONGCAT_CP_RENDEZVOUS=str(rendezvous))
                processes.append(subprocess.Popen(rank_command(command, timing), cwd=job,
                    env=rank_env, stdout=stream, stderr=subprocess.STDOUT, start_new_session=False))
            while True:
                statuses = [process.poll() for process in processes]
                for rank, code in enumerate(statuses):
                    if code is not None and code != 0:
                        raise ValueError(failure_code(rank, code, logs[rank]))
                if all(code == 0 for code in statuses):
                    return timing_paths
                if time.monotonic() >= stop_at:
                    raise ValueError('CP_RANK_DEADLINE_EXCEEDED')
                time.sleep(0.10)
        finally:
            stop_ranks(processes)
