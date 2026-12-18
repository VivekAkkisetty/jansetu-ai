# JanSetu AI - Progress log

## Stage 0 - Environment setup
- [x] 0.1 Machine inventory (macOS arm64, 16 GB RAM, Homebrew, Git 2.56.1, Node v26.14.0, Claude Code 2.1.340)
- [x] 0.2 Python 3.11.18 `.venv` created in project root (verified: `python --version` -> 3.11.18, pip 26.3.1)
- [x] 0.3 Claude Code running from project root; CLAUDE.md created
- [x] 0.4 Minimal files: README.md, .gitignore, .env.example, requirements.txt, docs/progress.md
- [x] 0.5 Git: local repo, first commit 4ba1aad (PDF intentionally not committed); no remote/push without approval
- [ ] 0.6 API keys - DEFERRED by user; ask only when a stage needs them (Gemini ~Stage 2, NVIDIA ~Stage 4)
- [ ] 0.7 Minimal API call test - DEFERRED with 0.6

- [x] 1.1 Folder structure (commit 89f445f)
- [~] 1.2 Source manifest: data/metadata/sources.json has PM-KISAN + Telangana Rythu Bima; AP scheme pending (myscheme returned 429, wait and retry slowly)

- [x] 1.3 Raw docs downloaded (data/raw/central): PM-KISAN operational guidelines (12 pages), PM-KISAN eKYC note (2 pages); checksums in data/metadata/sources.json. Telangana PDF URL dead; AP scheme pending.
- [x] 1.4 Page-aware extraction: backend/ingestion/pdf_extractor.py + extract_all.py -> data/processed/*.pages.jsonl (gitignored). 4 pytest tests pass. Verified: 14 pages, 0 empty.
- Installed: pymupdf==2.2, pytest==9.2.0

- [x] 1.5 Chunking: backend/ingestion/chunker.py (200-word window, 40 overlap, sentence-end preference, page range per chunk) + build_chunks.py (attaches manifest metadata). 10 pytest tests pass. Output: 32 chunks (guidelines 29, eKYC 3), data/processed/chunks/ (gitignored).
  Known limitation: not yet heading/section-aware (sections not detected); revisit in Stage 3 if retrieval needs it.

- [x] 1.6 Versioning + dedup: backend/ingestion/versioning.py (register_document -> new/unchanged/new_version/duplicate), sync_registry.py, registry in data/metadata/registry.json; build_chunks only indexes active versions. 15 pytest tests. Verified: 1st sync 'new' x2, 2nd sync 'unchanged' x2.
  Limitation: superseded file bytes are not archived yet (new download would overwrite same path) - handle when first real update happens.

- [x] 1.7 Stage 1 gate verifier: backend/ingestion/verify_stage1.py (16/16 checks pass: checksums, registry, URLs, reproducible runs, unique chunk ids, metadata complete, page ranges, chunk text found on cited page). Run: python -m backend.ingestion.verify_stage1

Stage 1 status: PASSED for the 2-document farmer sample (Central only). Scope not yet met: AP + Telangana sources missing, 30-scheme target far away, eligibility rule schema not started.
Next: (a) find Telangana/AP official sources, (b) eligibility schema for PM-KISAN, or (c) Stage 2 Naive RAG (needs Gemini key then).

## Source hunt (2026-12-17)
- AP: official portal annadathasukhibhava.ap.gov.in found; no guideline/eligibility doc. (A web-search hit used a spam-like URL slug - ignored.)
- TS: official Rythu Bharosa portal (overview only), district pages (thin, conflicting), budget speech 2025-26 PDF. No official G.O./guidelines found yet.
- Decision needed from user: how to proceed (see chat).

## Stage 2 - Naive RAG (in progress)
- [x] 2.1 Embeddings: backend/embeddings/embedder.py, local intfloat/multilingual-e5-small ("query: "/"passage: " prefixes). Installed: torch 2.15.0, sentence-transformers 6.3.0, chromadb 1.5.9.
- [x] 2.2 ChromaDB index + search: backend/rag/naive/vector_store.py, index_cli.py. 32 chunks indexed in .chroma/ (gitignored). 16 pytest tests pass.
  Real retrieval checks: tax-exclusion question -> guidelines p.2-3 (0.88); income-amount question -> p.1-2, p.10; OFF-TOPIC question ('weather in Hyderabad') still scored 0.76 -> raw similarity alone cannot decide abstention. Plan: abstain via evidence-only prompt + tuned threshold, evaluate later.
- [x] 0.6/0.7 Gemini key added by user in .env (never printed). Model gemini-3.5-flash-lite: free tier 'Free of charge' per official pricing page (checked 2026-12-17); NOTE free tier prompts 'Used to improve our products: Yes' -> send only public scheme text + question, never personal profile data. Minimal call OK (13.5s cold).
- [x] 2.3 backend/models/gemini_client.py + backend/rag/naive/pipeline.py: evidence-only prompt, sources wrapped as untrusted data, [S#] citations validated against provided sources, abstain on INSUFFICIENT_EVIDENCE or no valid citation, disclaimer added. 22 pytest tests.
  Live smoke (5 questions): exclusions -> answered, cited p.2-3 & p.4-5 (1.95s); amount/installments -> Rs 6000, 3 x Rs 2000, cited p.10 (2.23s); weather -> abstained; prompt-injection -> abstained; Tenglish 'PM-KISAN lo samvatsaraniki entha dabbu istaru?' -> wrongly abstained. ROOT CAUSE (found in 2.5): not retrieval - model cited '[S1, S4]' and the old parser ignored grouped citations, so 'no valid citation' -> abstain. After parser fix: 4/4 runs answered correctly with p.10 + p.1-2 citations.
  Bug found+fixed: model wrote '[S1, S2]', parser only read '[S1]' -> now handles grouped citations (test added).
- [x] 2.4 Streamlit MVP: streamlit_app/app.py (UI only, logic in backend), .streamlit/config.toml (bind 127.0.0.1, usage stats off). Run: .venv/bin/streamlit run streamlit_app/app.py
  Verified in browser: example question -> cited answer (Sources (2): pp.2-3, pp.4-5, official links, 1.68s); off-topic 'cricket match' -> abstained (4.64s). Security: no unsafe HTML, generic error message (no stack traces), max 1000-char input, privacy notice, session-only history.
- [x] 2.5 Stage 2 gate: evaluation/smoke_v1.json (13 questions: 7 answerable incl. 1 Tenglish, 3 unanswerable, 2 prompt-injection) + evaluation/run_smoke.py (checks abstention, keywords, citation to expected doc/pages; writes report with model/embedding/top_k/chunk settings/latency to evaluation/benchmark_results/). 26 pytest tests.
  Result 2026-12-17: 13/13 PASS, gate_passed=True, median latency 1.75s (max 10.0s). Report: evaluation/benchmark_results/smoke_v1_v1_20261217_202109.json
  Caveats: 13 questions is a smoke test, not the 100-question evaluation (Stage 7); LLM output is non-deterministic, so re-run after every change.

STAGE 2 GATE: PASSED (persisted index, cited answers on smoke tests, explicit abstention for out-of-scope + injection).
Next: Stage 3 Advanced RAG (BM25 + hybrid, Qdrant + PostgreSQL, metadata filters, query rewriting, reranking) - and grow corpus (AP/TS sources).

## Full re-verification of Stages 1-2 (2026-12-17, before Stage 3)
- pytest: 26 -> 35 tests, all pass. Stage 1 pipeline re-run: extract (14 pages, 0 empty), registry 'unchanged' x2, 32 chunks, verify_stage1 18/18 (added 2 eligibility-schema checks). No key values in project files; .env, raw PDFs, processed data, .chroma all git-ignored.
- Bugs/gaps found and fixed:
  1. Gemini transient ServerError (5xx) failed a whole request -> gemini_client: 30s timeout + bounded retry (3 attempts, backoff 2s/5s) only for 429/5xx; 4 tests.
  2. Stale data risk: Chroma upsert never deleted old chunk ids, and old .chunks.jsonl files stayed -> build_index now deletes ids not in the current set; build_chunks removes chunk files of inactive docs; 1 test + manual check.
  3. Faithfulness: answer attached the Rs 15 CSC fee to face-auth eKYC; Tenglish question answered in Telugu script -> prompt rules 6-7 (attach facts only to their item; same script as question). Re-test: 2/2 correct (Tenglish, no misattributed fee).
  4. UI: question was hidden while waiting -> now shown immediately, answer rendered on next run.
  5. Stage 1 deliverable missing: eligibility schema -> backend/eligibility/schema.py (validator) + data/metadata/rules/central-pm-kisan.json (10 conditions from clauses 3, 4.1, 5.1 with page evidence, status 'draft' until human review); 4 tests.
- Smoke re-runs: 13/13 pass on content; separate runs hit Gemini ServerError even after retries (S02 once) and latency 1-34s. Gemini free tier is currently slow/flaky -> Stage 4 fallback provider + latency monitoring needed. Spec latency target (<5s) NOT met consistently.
- Not done / open: AP + TS documents; Telugu-script documents; chatbot language toggle + feedback controls (Stage 6); rules need human verification; Docker Desktop installed but daemon not running (needed for Qdrant/PostgreSQL in Stage 3).

## Stage 3 - Advanced RAG (in progress)
Plan: 3.1 BM25 + hybrid (RRF) [done] -> 3.2 query rewriting [done] (Tenglish/Telugu -> English search query) -> 3.3 reranker (BGE reranker, local) -> 3.4 metadata filters (jurisdiction, active version) -> 3.5 Qdrant + PostgreSQL via Docker -> 3.6 V2 pipeline + V1 vs V2 benchmark (retrieval + smoke).
- [x] 3.2 Query rewriting (2026-12-18). backend/retrieval/query_rewriter.py: non-English questions only -> Gemini writes one short English search query (validated: one line, <=200 chars; errors -> no rewrite; only successes cached). retrieve() searches with original + rewrite and fuses with RRF; scheme router also runs on the rewrite (Telugu-script scheme names). The answer prompt keeps the original question. pipeline.retrieve() split out of answer_question so benchmarks measure the app's exact path.
  New dev set evaluation/retrieval_multilingual_v1.json: 10 needs x (English, Tenglish, Telugu script), pages checked in chunk text. Correction: M07 pages [10] -> [10,17] (page 17 clause 3.3 also states the limit).
  Result hit@5 / MRR (k=5): English 1.0/0.74 -> 1.0/0.74; Tenglish 1.0/0.673 -> 1.0/0.665; Telugu script 0.5/0.253 -> 0.8/0.608. Remaining misses: M01-te (top 5 = PIB 2025 PM-KISAN doc, which also states Rs 6,000/year; expected doc reached rank 4 on a re-run, rewrites vary run to run), M10-te (right doc, not page 1). Dev set written while building: not a held-out result.
  Cost: +1 Gemini call per non-English question (~1 s). Smoke 14/14. Telugu-script end-to-end: PM-KMY Rs 3000, eKYC Rs 15, AB-PMJAY Rs 5,00,000 answered in Telugu with correct citations. 66 tests.
- [x] 3.4 (done before 3.2/3.3: no model download or Docker needed) backend/retrieval/filters.py: one RetrievalFilter used by vector (Chroma where) and BM25. Always: chunk sha256 must be an active registry version (query-time guard on top of ingestion-time removal). Named scheme -> that scheme only; else map state -> Central + that state. 7 new tests incl. a stale old version left in the index. Real index: TS map excludes AP chunks; 'NTR Bharosa' with TS map still finds the AP G.O. Smoke run 1: 13/14 (S07 one-off LLM abstain, retrieval rank 1 correct, 2 re-asks correct); run 2: 14/14. LLM abstain is not fully deterministic.
  Deploy note: Streamlit Cloud pulls code but only reloads streamlit_app/, not backend/ -> after backend changes, Reboot app (first try failed with old answer_question signature). App now logs failure type + file:line only (no message text).
  S07 abstain rate measured (10 runs each, same prompt): default 1/10, temperature 0 1/10 -> temperature not changed (Gemini 3 guidance keeps default). PM-KMY control: 0/10. Left for Stage 7 with a larger question set.
- [x] 3.1 backend/retrieval/bm25.py (own BM25, no new dependency; handles Telugu script tokens, '10,000'->'10000') + backend/retrieval/hybrid.py (vector top-20 + BM25 top-20, Reciprocal Rank Fusion k=60). evaluation/retrieval_bench.py: retrieval-only, no LLM calls. 38 pytest tests.
  Result (8 answerable smoke questions, k=5): vector_v1 hit@5=1.0 MRR=0.754 | bm25 hit@5=1.0 MRR=0.900 | hybrid hit@5=1.0 MRR=0.875.
  Per question: vector weak on S02 installments (rank 5), BM25 weak on Tenglish S13 (rank 5); hybrid worst rank = 2. Caveat: 8 questions, 2 documents, and these questions were also used while building - NOT a held-out result. Hybrid not yet wired into the answer pipeline.

## UI redesign (2026-12-17)
- New light theme (mist / paddy green / canal blue / turmeric / ink), Anek Telugu font, CSS-only 3D isometric "fields + canal + bridge to office" hero (streamlit_app/ui/).
- Readable source titles from sources.json (backend/ingestion/catalog.py); rate limits for a public demo (backend/security/rate_limit.py: 4s gap, 25/session, 300/day).
- Bug found in Chrome: Chrome flattens preserve-3d while an opacity animation runs on children; removed those animations.
- Retrieval gap found: "Who cannot get PM-KISAN?" misses the exclusion pages in vector, BM25 and hybrid -> logged as smoke S14 known_gap; fix planned with query rewriting (Stage 3.2). Suggestion text changed to "Who is not eligible for PM-KISAN?" (verified: correct answer, pages 2-3 and 4-5).
- Verified in Chrome (desktop) and the app's own browser (mobile 375px). Tests: 41 passed.

## Deploy (2026-12-17)
- Public repo: https://github.com/VivekAkkisetty/jansetu-ai ; live app: https://jansetu-ai.streamlit.app (Streamlit Community Cloud, Python 3.11, GEMINI_API_KEY entered by the owner in Secrets).
- Cloud start: checksum-verified PDFs -> extract -> 32 chunks -> Chroma index (backend/rag/naive/bootstrap.py).
- Verified live: Tenglish question "PM-KISAN lo samvatsaraniki entha dabbu istaru?" -> Rs.6000, cited guidelines p.10, 1.2s.
- Open: uv fails to resolve with the extra PyTorch CPU index (Streamlit falls back to pip, which works); st.components.v1.html is deprecated in favour of st.iframe.

## More schemes + 3D map UI (2026-12-17)
- Documents: 12 official PDFs across 9 schemes (Central: PM-KISAN + PIB 2025 update, PM-KMY guidelines + FAQs, PMAY-U 2.0 guidelines, PMAY-G PIB, Soil Health Card PIB, AB-PMJAY 2018 guidelines; AP: NTR Bharosa pension G.O.Ms.43, Annadata Sukhibhava NIC report; TS: Rythu Bharosa NIC note). 596 chunks.
- Not added: RBI KCC Directions 2026 (download behind a bot check), PMFBY (only insurer-hosted copies), Rythu Bima (no official PDF). Listed in sources.json "pending".
- Retrieval: scheme router (aliases, spelling-variant safe) -> scheme-filtered hybrid (vector + BM25, RRF); rule-based query expansion ("cannot get" -> "exclusion criteria"). Answer language decided in code (English / Tenglish / Telugu script) after an English question got a Telugu/Hindi answer.
- Smoke: 14/14 (S14 "Who cannot get PM-KISAN?" fixed). Some new-doc questions correctly abstain (e.g. Rythu Bharosa per-acre amount is not in the NIC note).
- Eligibility: deterministic engine (backend/eligibility/engine.py), PM-KISAN draft rules shown with a "draft" banner; answers never sent to the LLM.
- UI: three.js 0.187.0 (npm tarball sha512 verified, vendored under streamlit_app/static) 3D map of AP (13 districts, older layout in dataset) + TS (33) from geoBoundaries ADM2 (ODbL); click a state to filter; sections: Ask / Browse schemes / Check eligibility; "Ask about this" focuses retrieval on one scheme.
- Deploy: bootstrap now rebuilds the index when the active document set changes (fingerprint file); tested old 29-chunk index -> 596.
- Tests: 53 passed.
