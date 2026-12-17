"""BM25 keyword retrieval (Stage 3, Advanced RAG).

Why: vector search matches *meaning* but can miss exact tokens such as
"Rs.10,000", "eKYC", "4.1(b)" or scheme names. BM25 scores exact word overlap,
weighted so rare words count more than common ones.

Written here (about 40 lines) instead of adding a dependency: easy to read,
explain in an interview, and nothing third-party to vet.
"""

from __future__ import annotations

import math
import re
from collections import Counter

TOKEN_RE = re.compile(r"[a-z0-9]+|[ఀ-౿]+")  # English/digits + Telugu script
STOPWORDS = {
    "the", "a", "an", "of", "to", "in", "and", "or", "for", "is", "are", "be", "on", "by",
    "with", "as", "at", "this", "that", "under", "what", "who", "how", "can", "do", "does",
}


def tokenize(text: str) -> list[str]:
    text = text.lower().replace(",", "")  # "10,000" -> "10000"
    return [t for t in TOKEN_RE.findall(text) if t not in STOPWORDS]


class BM25Index:
    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.doc_tokens = [Counter(tokenize(d)) for d in docs]
        self.doc_len = [sum(c.values()) for c in self.doc_tokens]
        self.avg_len = (sum(self.doc_len) / len(docs)) if docs else 0.0
        df = Counter(term for counts in self.doc_tokens for term in counts)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query: str) -> list[float]:
        terms = tokenize(query)
        out = []
        for counts, length in zip(self.doc_tokens, self.doc_len):
            score = 0.0
            for t in terms:
                tf = counts.get(t, 0)
                if tf:
                    norm = tf + self.k1 * (1 - self.b + self.b * length / self.avg_len)
                    score += self.idf[t] * tf * (self.k1 + 1) / norm
            out.append(score)
        return out

    def top_k(self, query: str, k: int) -> list[tuple[int, float]]:
        """(doc_index, score) for the k best docs with score > 0."""
        ranked = sorted(enumerate(self.scores(query)), key=lambda x: x[1], reverse=True)
        return [(i, s) for i, s in ranked[:k] if s > 0]
