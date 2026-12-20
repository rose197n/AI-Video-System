"""Bounded POSIX child helper with sanitized, bounded failure diagnostics."""
import json
import os
import re
import signal
import subprocess

MAX_DIAGNOSTIC_CHARS = 2048


def _sanitize(text):
    if isinstance(text, bytes):
        text = text.decode('utf-8', 'replace')
    text = str(text or '')
    text = re.sub(r'https?://\S+', '[URL omitted]', text)
    text = re.sub(r'(?i)\bauthorization\s*:\s*(?:bearer\s+)?\S+', 'Authorization=[REDACTED]', text)
    text = re.sub(r'(?i)\bbearer\s+\S+', 'Bearer [REDACTED]', text)
    text = re.sub(r'(?i)\b(token|secret|password|api[_-]?key)\s*[:=]\s*\S+', r'\1=[REDACTED]', text)
    text = re.sub(r'\b(?:hf|sk|modal)[-_][A-Za-z0-9_-]{8,}\b', '[REDACTED]', text)
    text = ''.join(ch if ch.isprintable() else ' ' for ch in text)
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text) > MAX_DIAGNOSTIC_CHARS:
        marker = '...[truncated] '
        text = marker + text[-(MAX_DIAGNOSTIC_CHARS - len(marker)):]
    return text


class DiagnosticChildError(ValueError):
    """Fixed failure code plus bounded, sanitized child output summaries."""

    def __init__(self, code, returncode, stdout, stderr):
        self.code = code
        self.returncode = returncode
        self.stdout_summary = _sanitize(stdout)
        self.stderr_summary = _sanitize(stderr)
        super().__init__(
            f'{code} exit_code={returncode} stderr={self.stderr_summary!r} '
            f'stdout={self.stdout_summary!r}'
        )


def bounded(command, seconds):
    """POSIX child group cleanup even on timeout; raw output never leaves worker."""
    with subprocess.Popen(command, start_new_session=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, errors='replace') as process:
        try:
            try:
                stdout, stderr = process.communicate(timeout=seconds)
            except subprocess.TimeoutExpired as exc:
                raise DiagnosticChildError('DIAGNOSTIC_CHILD_TIMEOUT', process.returncode,
                                           exc.stdout or '', exc.stderr or '') from None
            if process.returncode:
                raise DiagnosticChildError('DIAGNOSTIC_CHILD_FAILED', process.returncode,
                                           stdout, stderr)
            if len(stdout) > 65536:
                raise ValueError('DIAGNOSTIC_OUTPUT_TOO_LARGE')
            return json.loads(stdout.splitlines()[-1])
        finally:
            try: os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError: pass
            try: process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try: os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError: pass
                process.wait(timeout=3)
