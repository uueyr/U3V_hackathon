"""Guide passages from data/knowledge.csv (used by explain.py and verify.py, never by main.py).

Job:     passages by topic first; if fewer than k, fill up by meaning (bge-small embeddings, built
         in memory once).
Output:  list[Source] (passage id, source, page) + passage text
"""
from __future__ import annotations

from .models import Source


def by_topic(topic: str, k: int = 3) -> list[tuple[Source, str]]:
    raise NotImplementedError("retrieve.by_topic: knowledge.csv rows for a topic")
