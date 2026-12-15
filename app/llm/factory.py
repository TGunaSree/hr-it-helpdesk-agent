"""Unified chat model and 1536-dim embedding helpers for Gemini and OpenAI."""

from __future__ import annotations

from typing import Any

from google import genai
from google.genai import types
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from openai import OpenAI

from app.config import get_settings

EMBEDDING_DIM = 1536


def get_chat_model(temperature: float = 0.0) -> Any:
    """Return a LangChain chat model for the active provider (Gemini or OpenAI)."""
    settings = get_settings()
    provider = settings.active_llm_provider

    if provider == "gemini":
        return ChatGoogleGenerativeAI(
            model=settings.gemini_chat_model,
            google_api_key=settings.gemini_api_key,
            temperature=temperature,
        )
    if provider == "openai":
        return ChatOpenAI(
            model=settings.openai_chat_model,
            api_key=settings.openai_api_key,
            temperature=temperature,
        )
    raise RuntimeError("No LLM API key configured. Set GEMINI_API_KEY or OPENAI_API_KEY in .env.")


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Compute 1536-dimensional embeddings for a batch of texts."""
    if not texts:
        return []
    settings = get_settings()
    provider = settings.active_llm_provider

    if provider == "gemini":
        client = genai.Client(api_key=settings.gemini_api_key)
        resp = client.models.embed_content(
            model=settings.gemini_embedding_model,
            contents=texts,
            config=types.EmbedContentConfig(output_dimensionality=EMBEDDING_DIM),
        )
        return [list(item.values) for item in resp.embeddings]

    if provider == "openai":
        client = OpenAI(api_key=settings.openai_api_key)
        resp = client.embeddings.create(
            model=settings.openai_embedding_model,
            input=texts,
        )
        return [list(item.embedding) for item in resp.data]

    raise RuntimeError("No LLM API key configured for embeddings. Set GEMINI_API_KEY or OPENAI_API_KEY.")


def embed_query(text: str) -> list[float]:
    """Compute a 1536-dimensional embedding for a single search query."""
    return embed_texts([text.strip()])[0]
