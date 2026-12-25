"""Transcribe an actual recording. An empty result asks the candidate for a transcript."""
from pathlib import Path

from app.ai.hf_client import hf_client
from app.config import settings


async def transcribe_audio_hf(audio_path: str, question_text=None, browser_transcript=None) -> str:
    if browser_transcript and browser_transcript.strip():
        return browser_transcript.strip()
    path = Path(audio_path)
    if settings.AI_MOCK_MODE or not path.is_file() or path.stat().st_size < 100:
        return ""
    content_type = "audio/" + path.suffix.lstrip(".")
    audio_bytes = path.read_bytes()
    if settings.GROQ_API_KEY and settings.GROQ_API_KEY.strip():
        from app.ai.groq_client import groq_client
        transcript = await groq_client.transcribe_audio(
            settings.GROQ_WHISPER_MODEL, audio_bytes, "answer" + path.suffix, content_type
        )
        if transcript and transcript.strip():
            return transcript.strip()
    if settings.HF_TOKEN and settings.HF_TOKEN.strip():
        transcript = await hf_client.transcribe_audio(settings.HF_WHISPER_MODEL, audio_bytes, content_type)
        if transcript and transcript.strip():
            return transcript.strip()
    return ""
