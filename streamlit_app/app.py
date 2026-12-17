"""JanSetu AI - Streamlit MVP chatbot (Naive RAG V1).

Run locally from project root:
    .venv/bin/streamlit run streamlit_app/app.py --server.address 127.0.0.1
UI only: RAG logic lives in backend/. Model output is rendered as plain markdown
(never as HTML). The only HTML we inject is our own static theme, hero, and the
escaped source list. Chat history stays in this browser session only.
"""

from __future__ import annotations

import html
import sys
import time
from datetime import date
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parents[1]
UI_DIR = Path(__file__).resolve().parent / "ui"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.ingestion.catalog import title_for  # noqa: E402
from backend.rag.naive.pipeline import MAX_QUESTION_CHARS, RagAnswer, answer_question  # noqa: E402
from backend.security.rate_limit import DailyLimiter, SessionLimiter  # noqa: E402

SUGGESTIONS = [
    "Who is not eligible for PM-KISAN?",
    "How much money does a farmer family get in a year?",
    "How do I complete eKYC for PM-KISAN?",
    "PM-KISAN lo samvatsaraniki entha dabbu istaru?",
]

st.set_page_config(page_title="JanSetu AI", page_icon="🌾", layout="centered",
                   initial_sidebar_state="collapsed")


@st.cache_resource
def daily_limiter() -> DailyLimiter:
    return DailyLimiter()  # one shared counter for the whole app


@st.cache_resource(show_spinner="Getting the document search ready...")
def warm_up() -> bool:
    from backend.embeddings.embedder import embed_query
    from backend.rag.naive.bootstrap import ensure_index

    ensure_index()  # builds from the committed official PDFs on a fresh deploy
    embed_query("warm up")
    return True


def pages_label(start: int, end: int) -> str:
    return f"page {start}" if start == end else f"pages {start}–{end}"


def render_answer(result: RagAnswer) -> None:
    if result.abstained:
        st.info(result.answer)
        return
    st.markdown(result.answer)
    lines = []
    for c in result.citations:
        title = html.escape(title_for(c.doc_id))
        url = html.escape(c.source_url, quote=True)
        link = f' <a href="{url}" target="_blank" rel="noopener noreferrer">Open the official PDF</a>' if url.startswith("https://") else ""
        lines.append(f"<p><b>[{c.source_id}]</b> {title}, {pages_label(c.page_start, c.page_end)}.{link}</p>")
    st.markdown(f'<div class="js-sources">{"".join(lines)}</div>', unsafe_allow_html=True)
    if result.latency_s is not None:
        st.caption(f"Answered in {result.latency_s} seconds")


def ask(question: str) -> None:
    """Record the question (shown immediately); the answer is produced on the next run."""
    reason = st.session_state.limiter.check(time.monotonic()) or daily_limiter().check(date.today())
    st.session_state.messages.append({"role": "user", "content": question})
    if reason:
        st.session_state.messages.append({"role": "error", "content": reason})
    else:
        st.session_state.pending = question


def answer_pending() -> None:
    question = st.session_state.pop("pending")
    try:
        with st.chat_message("assistant", avatar="🌾"), st.spinner("Reading the official documents..."):
            result = answer_question(question)
        st.session_state.messages.append({"role": "assistant", "result": result})
    except ValueError as exc:  # input validation
        st.session_state.messages.append({"role": "error", "content": str(exc)})
    except Exception:  # never show stack traces or secrets to users
        st.session_state.messages.append(
            {"role": "error", "content": "The answer service did not respond. Ask again in a minute."}
        )


# ---------- Page ----------
st.markdown(f"<style>{(UI_DIR / 'theme.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)
components.html((UI_DIR / "hero.html").read_text(encoding="utf-8"), height=410)

warm_up()
st.session_state.setdefault("messages", [])
st.session_state.setdefault("limiter", SessionLimiter())

if not st.session_state.messages:
    st.markdown("**Try one of these, or type your own question below.**")
    cols = st.columns(2)
    for i, suggestion in enumerate(SUGGESTIONS):
        if cols[i % 2].button(suggestion, key=f"sugg{i}", use_container_width=True):
            ask(suggestion)
            st.rerun()

for msg in st.session_state.messages:
    if msg["role"] == "user":
        with st.chat_message("user", avatar="🧑‍🌾"):
            st.markdown(msg["content"])
    elif msg["role"] == "assistant":
        with st.chat_message("assistant", avatar="🌾"):
            render_answer(msg["result"])
    else:
        st.warning(msg["content"])

if st.session_state.get("pending"):
    answer_pending()
    st.rerun()

if question := st.chat_input("Ask about PM-KISAN in English or Telugu", max_chars=MAX_QUESTION_CHARS):
    ask(question)
    st.rerun()

if st.session_state.messages and st.button("Start a new conversation"):
    st.session_state.messages = []
    st.session_state.pop("pending", None)
    st.rerun()

st.markdown(
    '<p class="js-foot">This is guidance from official documents, not an eligibility decision. '
    "Please do not type Aadhaar, bank or phone numbers. Conversations are not saved.</p>",
    unsafe_allow_html=True,
)
