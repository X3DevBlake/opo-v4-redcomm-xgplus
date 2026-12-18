"""
Pure-Python Local RAG Index (v0.3.0)

Zero-dependency TF-IDF / keyword retriever over local workspace markdown docs,
changelogs, specs, and SKILL.md files so Omni stays grounded in the OPO stack.
"""

from __future__ import annotations

import dataclasses
import math
import re
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_TOKEN_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.\-]{1,}")
_STOPWORDS = frozenset(
    {
        "the", "and", "for", "that", "with", "this", "from", "are", "was",
        "were", "will", "have", "has", "not", "but", "you", "your", "into",
        "its", "can", "all", "any", "use", "using", "when", "then", "also",
    }
)


def tokenize(text: str) -> List[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text) if t.lower() not in _STOPWORDS]


@dataclasses.dataclass
class RagChunk:
    doc_path: str
    chunk_id: int
    text: str
    tokens: List[str]


class LocalRagIndex:
    """Lightweight pure-Python TF-IDF search index over local workspace files."""

    def __init__(self, chunk_chars: int = 800):
        self.chunk_chars = chunk_chars
        self.chunks: List[RagChunk] = []
        self._idf: Dict[str, float] = {}

    def build_from_dirs(self, dirs: List[Path]) -> int:
        self.chunks.clear()
        seen: set[Path] = set()
        for base in dirs:
            if not base.is_dir():
                continue
            for pattern in ("*.md", "skills/*/SKILL.md", "**/*.md"):
                for path in sorted(base.glob(pattern)):
                    resolved = path.resolve()
                    if resolved in seen or not path.is_file():
                        continue
                    # Skip huge directories or hidden caches
                    if any(part.startswith(".") or part == "__pycache__" for part in path.parts):
                        continue
                    seen.add(resolved)
                    try:
                        text = path.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        continue
                    self._add_document(str(path), text)
        self._recompute_idf()
        return len(self.chunks)

    def _add_document(self, doc_path: str, text: str) -> None:
        cleaned = text.strip()
        if not cleaned:
            return
        paragraphs = re.split(r"\n\s*\n", cleaned)
        buf = ""
        cid = 0
        for para in paragraphs:
            if len(buf) + len(para) + 2 <= self.chunk_chars:
                buf = f"{buf}\n\n{para}".strip()
            else:
                if buf:
                    self.chunks.append(RagChunk(doc_path, cid, buf, tokenize(buf)))
                    cid += 1
                buf = para[: self.chunk_chars]
        if buf:
            self.chunks.append(RagChunk(doc_path, cid, buf, tokenize(buf)))

    def _recompute_idf(self) -> None:
        n = len(self.chunks)
        if n == 0:
            self._idf = {}
            return
        df: Counter[str] = Counter()
        for ch in self.chunks:
            for tok in set(ch.tokens):
                df[tok] += 1
        self._idf = {tok: math.log((n + 1) / (count + 1)) + 1.0 for tok, count in df.items()}

    def search(self, query: str, top_k: int = 3) -> List[Dict[str, object]]:
        q_tokens = tokenize(query)
        if not q_tokens or not self.chunks:
            return []
        q_counts = Counter(q_tokens)
        scored: List[Tuple[float, RagChunk]] = []
        for ch in self.chunks:
            if not ch.tokens:
                continue
            c_counts = Counter(ch.tokens)
            score = 0.0
            for tok, qf in q_counts.items():
                if tok in c_counts:
                    idf = self._idf.get(tok, 1.0)
                    score += (1.0 + math.log(c_counts[tok])) * qf * idf
            if score > 0.0:
                scored.append((score, ch))
        scored.sort(key=lambda item: item[0], reverse=True)
        results: List[Dict[str, object]] = []
        for score, ch in scored[:top_k]:
            snippet = ch.text.replace("\n", " ")[:220]
            results.append(
                {
                    "path": ch.doc_path,
                    "chunk_id": ch.chunk_id,
                    "score": round(score, 3),
                    "snippet": snippet,
                }
            )
        return results

    def ingest_verified_datasets(self, catalog: object) -> int:
        """Index metadata of provenance-verified open datasets/benchmarks/recipes.

        Strictly indexes structured metadata only (never bulk prose of non-OSI
        standards tagged metadata_link_only).
        """
        added = 0
        entries_fn = getattr(catalog, "entries", None)
        if not callable(entries_fn):
            return 0
        for entry in entries_fn():
            if not getattr(entry, "license_verified", False):
                continue
            text = entry.searchable_text()
            self._add_document(f"dataset://{entry.id}", text)
            added += 1
        if added:
            self._recompute_idf()
        return added
