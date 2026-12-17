"""Minimal Gemini adapter. Reads GEMINI_API_KEY from .env; never logs the key.

Only send public government text + the user's question. Free-tier prompts may be
used by Google to improve its products, so no personal profile data goes here.

Reliability: per-request timeout and a small, bounded retry with backoff for
temporary failures (HTTP 429 rate limit, 5xx server errors). Other errors
(bad key, bad request) fail immediately - retrying them would not help.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL = "gemini-3.5-flash-lite"  # free tier verified on official pricing page 2026-12-17
TIMEOUT_MS = 30_000
MAX_ATTEMPTS = 3  # 1 try + 2 retries
BACKOFF_S = (2, 5)  # wait before retry 1, retry 2


@dataclass(frozen=True)
class GenerationResult:
    text: str
    model: str
    latency_s: float
    prompt_tokens: int | None
    output_tokens: int | None
    attempts: int = 1


def is_retryable(exc: Exception) -> bool:
    if isinstance(exc, errors.ServerError):
        return True
    return isinstance(exc, errors.ClientError) and getattr(exc, "code", None) == 429


def call_with_retry(fn: Callable[[], object], sleep: Callable[[float], None] = time.sleep):
    """Run fn; retry only temporary errors. Returns (result, attempts)."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return fn(), attempt
        except Exception as exc:
            if attempt == MAX_ATTEMPTS or not is_retryable(exc):
                raise
            sleep(BACKOFF_S[attempt - 1])
    raise AssertionError("unreachable")


def _client() -> genai.Client:
    load_dotenv(ROOT / ".env")
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key or key == "your_gemini_key_here":
        raise RuntimeError("GEMINI_API_KEY is not set in .env")
    return genai.Client(api_key=key, http_options=types.HttpOptions(timeout=TIMEOUT_MS))


def generate(prompt: str, model: str = DEFAULT_MODEL) -> GenerationResult:
    start = time.perf_counter()
    client = _client()  # keep a reference: the SDK closes an unreferenced client
    response, attempts = call_with_retry(
        lambda: client.models.generate_content(model=model, contents=prompt)
    )
    usage = response.usage_metadata
    return GenerationResult(
        text=response.text or "",
        model=model,
        latency_s=round(time.perf_counter() - start, 2),
        prompt_tokens=getattr(usage, "prompt_token_count", None),
        output_tokens=getattr(usage, "candidates_token_count", None),
        attempts=attempts,
    )
