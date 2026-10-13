"""Keyword search (BM25) over the exported chunks. Finds exact codes such as Z29 or 55001."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from rank_bm25 import BM25Okapi

_TOKEN = re.compile(r"\w+")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


@dataclass(frozen=True)
class BM25Hit:
    chunk_id: str
    text: str
    metadata: dict
    score: float


class BM25Index:
    def __init__(self, records: list[dict]):
        self._records = records
        self._bm25 = BM25Okapi([tokenize(r["text"]) for r in records]) if records else None

    @classmethod
    def load(cls, path: Path) -> "BM25Index":
        if not Path(path).exists():
            return cls([])
        with Path(path).open(encoding="utf-8") as f:
            return cls([json.loads(line) for line in f if line.strip()])

    def search(self, query: str, k: int, where: dict[str, str] | None = None) -> list[BM25Hit]:
        tokens = tokenize(query)
        if self._bm25 is None or not tokens:
            return []
        scores = self._bm25.get_scores(tokens)
        hits = [
            BM25Hit(r["id"], r["text"], r["metadata"], float(s))
            for r, s in zip(self._records, scores)
            if s > 0 and all(r["metadata"].get(key) == value for key, value in (where or {}).items())
        ]
        return sorted(hits, key=lambda h: h.score, reverse=True)[:k]
