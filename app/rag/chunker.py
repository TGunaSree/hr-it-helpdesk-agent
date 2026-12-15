"""Markdown section-aware chunker for HR and IT policy documents."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re


@dataclass(frozen=True)
class PolicyChunk:
    """Single policy text chunk with source metadata."""

    doc_name: str
    section_title: str
    chunk_index: int
    content: str


def _split_long_text(text: str, max_chars: int = 900, overlap: int = 120) -> list[str]:
    """Split a long section into overlapping paragraph-aware windows."""
    cleaned = text.strip()
    if len(cleaned) <= max_chars:
        return [cleaned] if cleaned else []

    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(start + max_chars, len(cleaned))
        if end < len(cleaned):
            # Prefer breaking on a newline or sentence boundary when possible
            split_at = max(cleaned.rfind("\n", start, end), cleaned.rfind(". ", start, end))
            if split_at > start + max_chars // 3:
                end = split_at + 1
        part = cleaned[start:end].strip()
        if part:
            chunks.append(part)
        if end >= len(cleaned):
            break
        start = max(end - overlap, start + 1)
    return chunks


def chunk_markdown_file(file_path: Path, max_chars: int = 900, overlap: int = 120) -> list[PolicyChunk]:
    """Split a markdown policy document into section-tagged PolicyChunk items."""
    raw = file_path.read_text(encoding="utf-8")
    doc_name = file_path.name

    # Extract document title if present
    title_match = re.search(r"^#\s+(.+)$", raw, flags=re.MULTILINE)
    doc_title = title_match.group(1).strip() if title_match else doc_name

    # Split on ## headings while keeping heading names
    sections = re.split(r"(?m)^##\s+", raw)
    chunks: list[PolicyChunk] = []
    chunk_idx = 0

    for i, section in enumerate(sections):
        section = section.strip()
        if not section:
            continue

        if i == 0 and not raw.lstrip().startswith("## "):
            section_title = "Overview"
            body = section
        else:
            lines = section.splitlines()
            section_title = lines[0].strip()
            body = "\n".join(lines[1:]).strip()

        if not body:
            continue

        for part in _split_long_text(body, max_chars=max_chars, overlap=overlap):
            enriched = f"{doc_title} — {section_title}\n{part}"
            chunks.append(
                PolicyChunk(
                    doc_name=doc_name,
                    section_title=section_title,
                    chunk_index=chunk_idx,
                    content=enriched,
                )
            )
            chunk_idx += 1

    return chunks


def load_all_policy_chunks(policy_dir: Path) -> list[PolicyChunk]:
    """Load and chunk all markdown policy files in policy_dir sorted by filename."""
    if not policy_dir.exists():
        return []
    all_chunks: list[PolicyChunk] = []
    for path in sorted(policy_dir.glob("*.md")):
        all_chunks.extend(chunk_markdown_file(path))
    return all_chunks
