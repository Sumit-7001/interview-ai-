"""Optional delivery estimates based on the recording and its transcript."""
import asyncio
import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)


def _measure(file_path: str, transcript: str) -> Optional[dict]:
    try:
        import soundfile as sf
        duration = sf.info(file_path).duration
    except (ImportError, OSError, RuntimeError, ValueError):
        logger.info("Recording duration unavailable, skipping delivery estimates")
        return None

    words = transcript.split()
    if not words or duration <= 0:
        return None
    # Count only hesitations actually present in the transcript. Short pauses
    # and the size of a compressed audio file are not reliable substitutes.
    fillers = re.findall(r"\b(?:um+|uh+|erm+|er+)\b", transcript, flags=re.IGNORECASE)
    return {
        "duration_seconds": round(duration, 2),
        "speaking_speed": round(len(words) * 60 / duration),
        "filler_words_count": len(fillers),
    }


async def analyze_voice(file_path: str, transcript: str) -> Optional[dict]:
    return await asyncio.to_thread(_measure, file_path, transcript)
