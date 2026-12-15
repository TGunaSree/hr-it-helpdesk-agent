"""Speech-to-Text (Gemini Audio / Whisper) and Text-to-Speech (Edge TTS / OpenAI TTS)."""

from __future__ import annotations

import asyncio
import io
import mimetypes
import re

import edge_tts
from google import genai
from google.genai import types
from openai import OpenAI

from app.config import get_settings


def _clean_for_speech(text: str) -> str:
    """Strip markdown symbols so TTS sounds natural when spoken aloud."""
    cleaned = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
    cleaned = re.sub(r"[`*_#>]+", "", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned[:4000]


def _guess_audio_mime(filename: str) -> str:
    ext = (filename or "").lower().rsplit(".", 1)[-1] if "." in (filename or "") else "webm"
    mapping = {
        "webm": "audio/webm",
        "wav": "audio/wav",
        "mp3": "audio/mp3",
        "ogg": "audio/ogg",
        "m4a": "audio/mp4",
        "mp4": "audio/mp4",
        "flac": "audio/flac",
    }
    if ext in mapping:
        return mapping[ext]
    guessed, _ = mimetypes.guess_type(filename)
    return guessed or "audio/webm"


def transcribe_audio(audio_bytes: bytes, filename: str = "recording.webm") -> str:
    """Transcribe spoken employee audio into text using Gemini Audio or OpenAI Whisper."""
    settings = get_settings()
    if not audio_bytes:
        raise ValueError("Uploaded audio is empty.")

    provider = settings.active_llm_provider
    if provider == "gemini":
        client = genai.Client(api_key=settings.gemini_api_key)
        mime_type = _guess_audio_mime(filename)
        resp = client.models.generate_content(
            model=settings.gemini_chat_model,
            contents=[
                "Transcribe the spoken audio verbatim into plain text. Return only the exact spoken words without quotes or commentary.",
                types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
            ],
        )
        return (resp.text or "").strip()

    if provider == "openai":
        client = OpenAI(api_key=settings.openai_api_key)
        audio_file = io.BytesIO(audio_bytes)
        audio_file.name = filename or "recording.webm"
        transcript = client.audio.transcriptions.create(
            model=settings.openai_stt_model,
            file=audio_file,
        )
        return (getattr(transcript, "text", "") or "").strip()

    raise RuntimeError("No LLM API key configured for speech-to-text.")


async def synthesize_speech_async(text: str) -> bytes:
    """Convert guarded, PII-redacted response text into MP3 audio (Edge Neural TTS or OpenAI TTS)."""
    settings = get_settings()
    spoken_text = _clean_for_speech(text)
    if not spoken_text:
        spoken_text = "I'm sorry, I don't have a response to speak right now."

    if settings.active_tts_provider == "openai":
        def _openai_tts() -> bytes:
            client = OpenAI(api_key=settings.openai_api_key)
            response = client.audio.speech.create(
                model=settings.openai_tts_model,
                voice=settings.openai_tts_voice,
                input=spoken_text,
                response_format="mp3",
            )
            return response.read()

        return await asyncio.to_thread(_openai_tts)

    communicate = edge_tts.Communicate(spoken_text, settings.edge_tts_voice)
    buf = io.BytesIO()
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio":
            buf.write(chunk["data"])
    return buf.getvalue()


def synthesize_speech(text: str) -> bytes:
    """Synchronous wrapper around synthesize_speech_async."""
    return asyncio.run(synthesize_speech_async(text))
