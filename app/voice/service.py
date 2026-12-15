"""Speech-to-Text (Whisper) and Text-to-Speech (OpenAI TTS) helpers."""

from __future__ import annotations

import io
import re

from openai import OpenAI

from app.config import get_settings


def _clean_for_speech(text: str) -> str:
    """Strip markdown symbols so TTS sounds natural when spoken aloud."""
    cleaned = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
    cleaned = re.sub(r"[`*_#>]+", "", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned[:4000]


def transcribe_audio(audio_bytes: bytes, filename: str = "recording.webm") -> str:
    """Transcribe spoken employee audio into text using OpenAI Whisper."""
    settings = get_settings()
    if not settings.has_openai_key:
        raise RuntimeError("OPENAI_API_KEY is required for speech-to-text.")
    if not audio_bytes:
        raise ValueError("Uploaded audio is empty.")

    client = OpenAI(api_key=settings.openai_api_key)
    audio_file = io.BytesIO(audio_bytes)
    audio_file.name = filename or "recording.webm"

    transcript = client.audio.transcriptions.create(
        model=settings.openai_stt_model,
        file=audio_file,
    )
    return (getattr(transcript, "text", "") or "").strip()


def synthesize_speech(text: str) -> bytes:
    """Convert the guarded, PII-redacted response text into MP3 audio via OpenAI TTS."""
    settings = get_settings()
    if not settings.has_openai_key:
        raise RuntimeError("OPENAI_API_KEY is required for text-to-speech.")

    spoken_text = _clean_for_speech(text)
    if not spoken_text:
        spoken_text = "I'm sorry, I don't have a response to speak right now."

    client = OpenAI(api_key=settings.openai_api_key)
    response = client.audio.speech.create(
        model=settings.openai_tts_model,
        voice=settings.openai_tts_voice,
        input=spoken_text,
        response_format="mp3",
    )
    return response.read()
