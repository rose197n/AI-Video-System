"""CPU-only admission checks. These checks never approve creative quality."""
from pathlib import Path
import struct
import wave
from .core import Blocked


def check_image(path: Path) -> dict:
    try:
        with path.open("rb") as stream:
            header = stream.read(33)
        if len(header) != 33 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
            raise Blocked("APPROVED_PNG_REQUIRED")
        width, height = struct.unpack(">II", header[16:24])
        if width < 736 or height < 1248 or width * 16 != height * 9:
            raise Blocked("REFERENCE_SIZE_OR_ASPECT")
        return {"width": width, "height": height}
    except OSError:
        raise Blocked("IMAGE_UNREADABLE") from None


def check_speech(path: Path) -> dict:
    try:
        with wave.open(str(path), "rb") as stream:
            if (stream.getnchannels(), stream.getframerate(), stream.getnframes(), stream.getcomptype()) != (1, 48000, 576000, "NONE"):
                raise Blocked("EXACT_12S_PCM_SPEECH_REQUIRED")
            if stream.getsampwidth() not in {2, 3}:
                raise Blocked("PCM_16_OR_24_BIT_REQUIRED")
            expected = 576000 * stream.getsampwidth()
            if len(stream.readframes(576001)) != expected:
                raise Blocked("TRUNCATED_SPEECH")
        return {"samples": 576000, "sample_rate": 48000, "seconds": 12}
    except (OSError, wave.Error, EOFError):
        raise Blocked("SPEECH_UNREADABLE") from None
