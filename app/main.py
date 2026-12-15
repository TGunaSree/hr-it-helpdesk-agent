"""FastAPI entrypoint serving the chat/voice APIs and single-page Helpdesk UI."""

from __future__ import annotations

import asyncio
import base64
from contextlib import asynccontextmanager
import json
import logging
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

from app.agent.graph import run_helpdesk_agent
from app.config import PROJECT_ROOT, get_settings
from app.rag.ingest import ingest_policies
from app.voice.service import synthesize_speech, transcribe_audio

settings = get_settings()
logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
logger = logging.getLogger(__name__)

UI_INDEX_PATH = PROJECT_ROOT / "ui" / "index.html"


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Best-effort policy ingestion into pgvector on server startup."""
    try:
        count = await asyncio.to_thread(ingest_policies, False)
        logger.info("Startup policy chunk count: %d", count)
    except Exception as exc:
        logger.warning("Startup policy ingestion skipped/failed: %s", exc)
    yield


app = FastAPI(
    title="Acme Corp HR & IT Helpdesk Agent",
    version="0.1.0",
    lifespan=lifespan,
)


class ChatRequest(BaseModel):
    """Text chat payload."""

    query: str = Field(..., min_length=1, max_length=4000)
    history: list[dict[str, str]] = Field(default_factory=list)


class AgentResponse(BaseModel):
    """Unified response for text and voice turns."""

    transcript: str | None = None
    answer: str
    guardrail_status: str
    guardrail_reason: str
    sources: list[dict[str, Any]] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)
    redactions: list[str] = Field(default_factory=list)
    audio_base64: str | None = None
    audio_mime: str | None = None


@app.get("/", include_in_schema=False)
async def serve_ui() -> FileResponse:
    """Serve the single-page chat and voice helpdesk UI."""
    if not UI_INDEX_PATH.exists():
        raise HTTPException(status_code=404, detail="UI file not found.")
    return FileResponse(UI_INDEX_PATH)


@app.get("/health")
async def health_check() -> dict[str, Any]:
    """Return live dependency status for Postgres, pgvector policy chunks, OpenAI, and ticketing."""
    db_ok = False
    policy_chunks = 0
    db_error = None
    try:
        def _probe_db() -> int:
            with psycopg.connect(settings.database_url) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT COUNT(*) FROM policy_chunks")
                    return int(cur.fetchone()[0])

        policy_chunks = await asyncio.to_thread(_probe_db)
        db_ok = True
    except Exception as exc:
        db_error = str(exc)

    return {
        "status": "ok" if (db_ok and settings.has_llm_key) else "degraded",
        "postgres_connected": db_ok,
        "postgres_error": db_error,
        "policy_chunks_indexed": policy_chunks,
        "llm_provider": settings.active_llm_provider,
        "llm_configured": settings.has_llm_key,
        "tts_provider": settings.active_tts_provider,
        "ticket_mode": "monday.com" if settings.has_monday_config else "mock_postgres",
    }


@app.get("/api/tickets")
async def list_recent_tickets() -> dict[str, Any]:
    """Return recent HR/IT tickets from Postgres for sidebar visibility."""
    try:
        def _query() -> list[dict[str, Any]]:
            with psycopg.connect(settings.database_url, row_factory=dict_row) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT ticket_id, employee_id, category, priority, title,
                               status, external_url, created_at::text AS created_at
                        FROM tickets
                        ORDER BY created_at DESC
                        LIMIT 20
                        """
                    )
                    return [dict(r) for r in cur.fetchall()]

        tickets = await asyncio.to_thread(_query)
        return {"tickets": tickets}
    except Exception as exc:
        return {"tickets": [], "error": str(exc)}


@app.post("/api/chat", response_model=AgentResponse)
async def chat_endpoint(payload: ChatRequest) -> AgentResponse:
    """Process a text question through input guardrails, LangGraph agent, and PII redactor."""
    try:
        result = await run_helpdesk_agent(
            query=payload.query,
            channel="text",
            history=payload.history,
        )
    except Exception as exc:
        logger.exception("Chat endpoint failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return AgentResponse(
        answer=result.answer,
        guardrail_status=result.guardrail_status,
        guardrail_reason=result.guardrail_reason,
        sources=result.sources,
        tools_used=result.tools_used,
        redactions=result.redactions,
    )


@app.post("/api/voice", response_model=AgentResponse)
async def voice_endpoint(
    audio: UploadFile = File(...),
    history: str = Form("[]"),
) -> AgentResponse:
    """Transcribe spoken audio, apply identical guardrails + agent, and return TTS MP3."""
    try:
        parsed_history = json.loads(history) if history else []
        if not isinstance(parsed_history, list):
            parsed_history = []
    except json.JSONDecodeError:
        parsed_history = []

    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio upload.")

    try:
        transcript = await asyncio.to_thread(
            transcribe_audio, audio_bytes, audio.filename or "recording.webm"
        )
        if not transcript:
            raise HTTPException(status_code=400, detail="Could not transcribe any speech from audio.")

        result = await run_helpdesk_agent(
            query=transcript,
            channel="voice",
            history=parsed_history,
        )

        audio_mp3 = await asyncio.to_thread(synthesize_speech, result.answer)
        audio_b64 = base64.b64encode(audio_mp3).decode("ascii")
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Voice endpoint failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return AgentResponse(
        transcript=transcript,
        answer=result.answer,
        guardrail_status=result.guardrail_status,
        guardrail_reason=result.guardrail_reason,
        sources=result.sources,
        tools_used=result.tools_used,
        redactions=result.redactions,
        audio_base64=audio_b64,
        audio_mime="audio/mpeg",
    )
