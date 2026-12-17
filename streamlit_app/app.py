"""JanSetu AI - Streamlit app: 3D state map, scheme browser, document Q&A, eligibility check.

Run locally from project root:
    .venv/bin/streamlit run streamlit_app/app.py --server.address 127.0.0.1
UI only: logic lives in backend/. Model output is rendered as plain markdown (never
as HTML). The only HTML we inject is our own static theme/markup with escaped values.
Chat history and eligibility answers stay in this browser session only; eligibility
answers are evaluated locally by rules and are never sent to the language model.
"""

from __future__ import annotations

import html
import sys
import time
import traceback
from datetime import date
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
UI_DIR = Path(__file__).resolve().parent / "ui"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.eligibility.engine import CANNOT_DECIDE, LIKELY_ELIGIBLE, evaluate  # noqa: E402
from backend.eligibility.schema import RULES_DIR, load_rules  # noqa: E402
from backend.ingestion.catalog import JURISDICTION_LABELS, STATE_CODES, scheme_directory, title_for  # noqa: E402
from backend.rag.naive.pipeline import MAX_QUESTION_CHARS, RagAnswer, answer_question  # noqa: E402
from backend.security.rate_limit import DailyLimiter, SessionLimiter  # noqa: E402

NAV = ["Ask a question", "Browse schemes", "Check eligibility"]
SUGGESTIONS = [
    "Who is not eligible for PM-KISAN?",
    "What is the monthly pension under PM-KMY?",
    "NTR Bharosa pension amount entha?",
    "What is the income limit for EWS under PMAY-U 2.0?",
]
CATEGORY_LABELS = {"agriculture": "Farmers", "housing": "Housing", "health": "Health", "pension": "Pension"}

st.set_page_config(page_title="JanSetu AI", page_icon="🌾", layout="centered",
                   initial_sidebar_state="collapsed")


# ---------- Resources ----------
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


@st.cache_resource
def map_component():
    return st.components.v2.component(
        "jansetu_map3d",
        css=(UI_DIR / "map3d.css").read_text(encoding="utf-8"),
        js=(UI_DIR / "map3d.js").read_text(encoding="utf-8"),
    )


@st.cache_data
def directory() -> list[dict]:
    return scheme_directory()


def schemes_with_rules() -> dict[str, str]:
    names = {s["scheme_id"]: s["name"] for s in directory()}
    return {p.stem: names.get(p.stem, p.stem) for p in sorted(RULES_DIR.glob("*.json"))}


# ---------- Helpers ----------
def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def pdf_link(url: str, page: int | None = None, label: str = "Open the official PDF") -> str:
    if not url.startswith("https://"):
        return ""
    target = f"{url}#page={page}" if page else url
    return f'<a href="{esc(target)}" target="_blank" rel="noopener noreferrer">{esc(label)}</a>'


def pages_label(start: int, end: int) -> str:
    return f"page {start}" if start == end else f"pages {start}–{end}"


def scheme_name(scheme_id: str) -> str:
    return next((s["name"] for s in directory() if s["scheme_id"] == scheme_id), scheme_id)


# ---------- Ask ----------
def map_jurisdictions() -> list[str] | None:
    """State picked on the map -> search Central + that state's documents."""
    state = st.session_state.get("map_state")
    return ["central", STATE_CODES[state]] if state in STATE_CODES else None


def render_answer(result: RagAnswer) -> None:
    if result.abstained:
        st.info(result.answer)
        return
    st.markdown(result.answer)
    rows = [
        f"<p><b>[{esc(c.source_id)}]</b> {esc(title_for(c.doc_id))}, "
        f"{pages_label(c.page_start, c.page_end)}. {pdf_link(c.source_url, c.page_start, 'Open this page')}</p>"
        for c in result.citations
    ]
    st.markdown(f'<div class="js-sources">{"".join(rows)}</div>', unsafe_allow_html=True)
    if result.latency_s is not None:
        st.caption(f"Answered in {result.latency_s} seconds")


def ask(question: str) -> None:
    """Record the question (shown at once); the answer is produced on the next run."""
    reason = st.session_state.limiter.check(time.monotonic()) or daily_limiter().check(date.today())
    st.session_state.messages.append({"role": "user", "content": question})
    if reason:
        st.session_state.messages.append({"role": "error", "content": reason})
    else:
        st.session_state.pending = question


def log_failure(exc: Exception) -> None:
    """Server log gets the error type and where it happened: no message text, which could
    hold the user's question or an API response, and no secrets."""
    tb = traceback.extract_tb(exc.__traceback__)
    where = f"{Path(tb[-1].filename).name}:{tb[-1].lineno}" if tb else "unknown"
    print(f"answer failed: {type(exc).__name__} at {where}", file=sys.stderr, flush=True)


def answer_pending() -> None:
    question = st.session_state.pop("pending")
    focus = st.session_state.get("focus")
    try:
        with st.chat_message("assistant", avatar="🌾"), st.spinner("Reading the official documents..."):
            result = answer_question(
                question, scheme_ids=[focus] if focus else None, jurisdictions=map_jurisdictions()
            )
        st.session_state.messages.append({"role": "assistant", "result": result})
    except ValueError as exc:  # input validation
        st.session_state.messages.append({"role": "error", "content": str(exc)})
    except Exception as exc:  # never show stack traces or secrets to users
        log_failure(exc)
        st.session_state.messages.append(
            {"role": "error", "content": "The answer service did not respond. Ask again in a minute."}
        )


def focus_on(scheme_id: str) -> None:
    st.session_state.focus = scheme_id
    st.session_state.nav = NAV[0]


def check_scheme(scheme_id: str) -> None:
    st.session_state.elig_scheme = scheme_id
    st.session_state.nav = NAV[2]


def clear_focus() -> None:
    st.session_state.focus = None


def view_ask() -> None:
    focus = st.session_state.get("focus")
    if focus:
        c1, c2 = st.columns([5, 1.4], vertical_alignment="center")
        c1.markdown(f'<p class="js-focus">Answering from <b>{esc(scheme_name(focus))}</b> documents only.</p>',
                    unsafe_allow_html=True)
        c2.button("Search all schemes", on_click=clear_focus, key="clear_focus")
    elif map_jurisdictions():
        state_label = JURISDICTION_LABELS[STATE_CODES[st.session_state.map_state]]
        st.markdown(f'<p class="js-focus">Searching Central and <b>{esc(state_label)}</b> documents. '
                    "Naming a scheme in your question searches that scheme.</p>", unsafe_allow_html=True)

    if not st.session_state.messages:
        st.markdown('<p class="js-lead">Ask in English, Telugu or Tenglish. Every answer shows the page it came from.</p>',
                    unsafe_allow_html=True)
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

    if st.session_state.messages and st.button("Start a new conversation"):
        st.session_state.messages = []
        st.session_state.pop("pending", None)
        st.rerun()

    if question := st.chat_input("Ask about a scheme, e.g. who can apply, how much, documents",
                                 max_chars=MAX_QUESTION_CHARS):
        ask(question)
        st.rerun()


# ---------- Browse ----------
def view_browse(state: str | None) -> None:
    allowed = {"central", STATE_CODES[state]} if state else set(JURISDICTION_LABELS)
    label = f"Central and {JURISDICTION_LABELS[STATE_CODES[state]]}" if state else "all states"
    st.markdown(f'<p class="js-lead">Showing schemes for {esc(label)}. Pick a state on the map to narrow this list.</p>',
                unsafe_allow_html=True)
    rules = schemes_with_rules()
    for jur in ("andhra_pradesh", "telangana", "central"):
        if jur not in allowed:
            continue
        schemes = [s for s in directory() if s["jurisdiction"] == jur]
        if not schemes:
            continue
        st.markdown(f'<h3 class="js-group">{esc(JURISDICTION_LABELS[jur])}</h3>', unsafe_allow_html=True)
        for s in schemes:
            docs = "".join(f"<li>{pdf_link(d['url'], label=d['title'])}</li>" for d in s["documents"])
            docs_html = f"<ul>{docs}</ul>" if docs else '<p class="js-muted">Official document not added yet.</p>'
            st.markdown(
                f'<div class="js-scheme"><p class="js-cat">{esc(CATEGORY_LABELS.get(s["category"], s["category"]))}</p>'
                f'<h4>{esc(s["name"])}</h4><p class="js-muted">{esc(s["authority"])}</p>{docs_html}</div>',
                unsafe_allow_html=True,
            )
            if s["documents"]:
                b1, b2, _ = st.columns([1.3, 1.5, 2])
                b1.button("Ask about this", key=f"ask_{s['scheme_id']}", on_click=focus_on, args=(s["scheme_id"],))
                if s["scheme_id"] in rules:
                    b2.button("Check if I qualify", key=f"chk_{s['scheme_id']}", on_click=check_scheme,
                              args=(s["scheme_id"],))


# ---------- Eligibility ----------
ANSWER_CHOICES = {"Yes": True, "No": False, "Don't know": None}


def view_eligibility() -> None:
    options = schemes_with_rules()
    if not options:
        st.info("No eligibility rules are available yet.")
        return
    ids = list(options)
    default = st.session_state.get("elig_scheme")
    scheme_id = st.selectbox("Scheme", ids, index=ids.index(default) if default in ids else 0,
                             format_func=options.get)
    rules = load_rules(scheme_id)
    source = rules["source"]
    st.markdown(
        '<div class="js-draft"><b>Draft rules.</b> These checks were copied from the official guidelines '
        "but have not been reviewed by an official yet. The result is guidance, not a decision. "
        "Your answers stay in this page and are not sent to any AI model.</div>",
        unsafe_allow_html=True,
    )
    with st.form(f"elig_{scheme_id}"):
        answers: dict = {}
        for name, spec in rules["attributes"].items():
            if spec["type"] == "bool":
                choice = st.radio(spec["question"], list(ANSWER_CHOICES), index=2, horizontal=True, key=f"{scheme_id}_{name}")
                answers[name] = ANSWER_CHOICES[choice]
            else:
                answers[name] = st.number_input(spec["question"], min_value=0, step=500, value=0, key=f"{scheme_id}_{name}")
        submitted = st.form_submit_button("Check")
    if not submitted:
        return
    result = evaluate(rules, answers)
    if result.outcome == LIKELY_ELIGIBLE:
        st.success("Based on your answers, you appear to meet the conditions in the guidelines.")
    elif result.outcome == CANNOT_DECIDE:
        st.info("Some answers are 'Don't know', so this cannot be decided yet. These conditions still matter:")
    else:
        st.warning("Based on your answers, these conditions in the guidelines rule it out:")
    findings = result.blocking or result.unknown
    if findings:
        rows = "".join(
            f"<li>{esc(f.description)} <span class='js-muted'>Clause {esc(f.clause)}, "
            f"{pdf_link(source['source_url'], f.page, f'page {f.page}')}</span></li>"
            for f in findings
        )
        st.markdown(f'<ul class="js-findings">{rows}</ul>', unsafe_allow_html=True)


# ---------- Page ----------
st.markdown(f"<style>{(UI_DIR / 'theme.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)
warm_up()
for key, value in {"messages": [], "limiter": SessionLimiter(), "focus": None, "nav": NAV[0]}.items():
    st.session_state.setdefault(key, value)

st.markdown(
    '<header class="js-head"><p class="js-mark">JanSetu AI</p>'
    "<h1>Government schemes for Andhra Pradesh and Telangana, answered from the official documents.</h1>"
    '<p class="js-te" lang="te">అధికారిక పత్రాల నుంచి ప్రభుత్వ పథకాల సమాచారం</p></header>',
    unsafe_allow_html=True,
)

picked = map_component()(
    key="map3d",
    data={
        "selected": st.session_state.get("map_state"),
        "threeUrl": "app/static/vendor/three/three.module.js",
        "controlsUrl": "app/static/vendor/three/OrbitControls.js",
        "mapUrl": "app/static/map/ap_ts_districts.json",
    },
    default={"state": None},
    on_state_change=lambda: None,
)
state = picked.state if picked and picked.state in STATE_CODES else None
st.session_state.map_state = state

view = st.segmented_control("Section", NAV, key="nav", label_visibility="collapsed") or NAV[0]
if view == NAV[0]:
    view_ask()
elif view == NAV[1]:
    view_browse(state)
else:
    view_eligibility()

st.markdown(
    '<p class="js-foot">Guidance from official documents, not an official decision. '
    "Please do not type Aadhaar, bank or phone numbers. Conversations are not saved.</p>",
    unsafe_allow_html=True,
)
