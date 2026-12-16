"""Baseline tests for hybrid search, metadata filtering, and offline extractive mode."""

from concurrent.futures import ThreadPoolExecutor
from src.search import UUMAssistant, _is_junk_chunk, tidy_display_title


_SHARED_ASSISTANT = None


def _make_offline_assistant(monkeypatch):
    """Return a shared UUMAssistant instance with external LLM API keys disabled."""
    global _SHARED_ASSISTANT
    for key in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    if _SHARED_ASSISTANT is None:
        _SHARED_ASSISTANT = UUMAssistant()
    monkeypatch.setattr(_SHARED_ASSISTANT.ai, "gemini_key", "")
    monkeypatch.setattr(_SHARED_ASSISTANT.ai, "groq_key", "")
    monkeypatch.setattr(_SHARED_ASSISTANT.ai, "openrouter_key", "")
    # A local .env with OLLAMA_FALLBACK=1 would make offline tests wait OLLAMA_TIMEOUT on a stopped Ollama.
    monkeypatch.setattr(_SHARED_ASSISTANT.ai, "ollama_fallback", False)
    monkeypatch.setattr(_SHARED_ASSISTANT.ai, "primary_provider", "gemini")
    monkeypatch.setattr(_SHARED_ASSISTANT.ai, "embedding_provider", "gemini")  # no key -> offline vectors
    return _SHARED_ASSISTANT


def test_rmc_008_hybrid_ranking(monkeypatch):
    """60/40 rank fusion surfaces RMC 008 chunks and computes combined_score."""
    assistant = _make_offline_assistant(monkeypatch)
    results = assistant.hybrid_search("RMC 008", top_k=6, filter_active=True, scope="All")

    assert len(results) > 0
    scores = [r["combined_score"] for r in results]
    assert scores == sorted(scores, reverse=True)

    for r in results:
        assert "vec_score" in r and "bm25_score" in r and "combined_score" in r
        assert 0.0 <= r["combined_score"] <= 1.0

    assert any(
        "RMC 008" in (r.get("chunk_text", "") + " " + r.get("circular_ref_no", ""))
        or "RMC" in r.get("department", "")
        for r in results
    )


def test_filter_active_excludes_superseded_and_respects_scope(monkeypatch):
    """filter_active=True excludes Superseded circulars and scope='RMC' narrows results."""
    assistant = _make_offline_assistant(monkeypatch)

    active_results = assistant.hybrid_search("pekeliling penyelidikan", top_k=10, filter_active=True, scope="All")
    assert all(r.get("status") != "Superseded" for r in active_results)

    rmc_results = assistant.hybrid_search("geran penyelidikan", top_k=6, filter_active=True, scope="RMC")
    assert len(rmc_results) > 0
    assert all(
        "rmc" in (r.get("department") or "").lower()
        or "research management" in (r.get("department") or "").lower()
        for r in rmc_results
    )


def test_tier4_offline_extractive_mode(monkeypatch):
    """With zero API keys, ask() falls back to Offline Extractive Engine and returns snippets."""
    assistant = _make_offline_assistant(monkeypatch)
    res = assistant.ask("Apakah syarat lantikan GRA?", filter_active=True, scope="All", top_k=5)

    assert res["provider"] == "Offline Extractive Engine"
    assert len(res["sources"]) > 0
    assert "Extractive Index Mode" in res["answer"]
    assert res["query"] == "Apakah syarat lantikan GRA?"
    assert 1 <= len(res["follow_up_questions"]) <= 3
    assert all(isinstance(q, str) and len(q) > 10 for q in res["follow_up_questions"])


def test_juu_scope_and_followup_previous_query(monkeypatch):
    """JUU legal statutes are searchable under scope='JUU' and previous_query disambiguates short follow-ups."""
    assistant = _make_offline_assistant(monkeypatch)
    juu_results = assistant.hybrid_search("Statut Senat", top_k=5, filter_active=True, scope="JUU")
    assert len(juu_results) > 0
    assert all("juu" in (r.get("department") or "").lower() or "undang" in (r.get("department") or "").lower() for r in juu_results)

    res = assistant.ask("What are the deadlines for this?", filter_active=True, scope="Bendahari", previous_query="Bursar Circular 15/2015 Visiting Scholars")
    assert len(res["sources"]) > 0


def test_out_of_scope_query_returns_no_sources(monkeypatch):
    """Off-topic queries like 'what is 2+2' must not match stopword chunks or hallucinate answers."""
    assistant = _make_offline_assistant(monkeypatch)
    res = assistant.ask("what is 2+2", filter_active=True, scope="RMC", top_k=6)
    assert res["sources"] == []
    assert res["provider"] == "None"
    assert res["follow_up_questions"] == []
    assert res["language"] == "en"


def test_junk_chunk_filter_preserves_valid_headers():
    """Junk-stub detector filters form punctuation noise while keeping valid short circular refs."""
    assert _is_junk_chunk(":") is True
    assert _is_junk_chunk("e.g/cth :") is True
    assert _is_junk_chunk("1 0 2 0 1 0 4") is True
    assert _is_junk_chunk("Pekeliling Bil. 5/2026") is False
    assert _is_junk_chunk("Borang RMC 008") is False


def test_grant_query_returns_diverse_docs_and_respects_cap(monkeypatch):
    """'how to get a grant' must return diverse documents (max 2 chunks/doc), not 6 chunks of 1 form."""
    assistant = _make_offline_assistant(monkeypatch)
    results = assistant.hybrid_search("how to get a grant", top_k=6, filter_active=True, scope="All")
    assert len(results) >= 4
    unique_docs = {r["doc_id"] for r in results}
    assert len(unique_docs) >= 2
    for doc_id in unique_docs:
        count = sum(1 for r in results if r["doc_id"] == doc_id)
        assert count <= 2
    assert all(not _is_junk_chunk(r.get("chunk_text", "")) for r in results)


def test_thread_safe_concurrent_search(monkeypatch):
    """Concurrent searches across worker threads must succeed safely via thread-local SQLite."""
    assistant = _make_offline_assistant(monkeypatch)
    queries = ["RMC 008", "how to get a grant", "pelupusan aset", "minor course registration"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda q: assistant.hybrid_search(q, top_k=4), queries))
    assert all(len(r) > 0 for r in results)


def test_soc_query_prioritizes_soc_and_handles_multi_school_set(monkeypatch):
    """Queries naming SOC prioritize SOC handbooks over SLCP/SAPSP/SMMTC, and multi-school queries aren't penalized."""
    from src.search import _extract_school_targets

    assert _extract_school_targets("Bachelor of Science in IT at SOC") == {"soc"}
    assert _extract_school_targets("Compare SOC and SMMTC industrial training") == {"soc", "smmtc"}

    assistant = _make_offline_assistant(monkeypatch)
    q = "What are the core course and credit requirements for Bachelor of Science in Information Technology with Honours at SOC?"
    results = assistant.hybrid_search(q, top_k=6, filter_active=True, scope="CAS")
    assert len(results) > 0
    titles = [r.get("title", "") for r in results]
    assert "1.Ucapan Aluan Naib Canselor" not in titles
    assert "5.Yuran Pengajian" not in titles
    assert "SLCP" not in titles
    assert "SAPSP 26 27" not in titles
    assert any("soc" in (r.get("school", "") + " " + r.get("title", "")).lower() for r in results[:3])


def test_asset_disposal_ranks_lupus_first_and_no_prefix_form_collision(monkeypatch):
    """Asset disposal query ranks FORM-BEN-017 at #1 and does not attach procurement forms via 25-char prefix."""
    assistant = _make_offline_assistant(monkeypatch)
    q = "Apakah proses dan borang yang diperlukan untuk pelupusan aset universiti yang rosak?"
    res = assistant.ask(q, filter_active=True, scope="All", top_k=6)
    sources = res["sources"]
    assert len(sources) > 0
    assert sources[0]["doc_id"] == "FORM-BEN-017"
    linked_ids = {f["doc_id"] for f in res["linked_forms"]}
    assert "FORM-BEN-017" in linked_ids
    assert "FORM-BEN-037" not in linked_ids  # Internet procurement form (old 25-char prefix collision)
    assert "FORM-BEN-043" not in linked_ids  # Tanpa PO procurement form (old 25-char prefix collision)


def test_grant_query_pairs_guideline_and_avoids_prefix_form_collision(monkeypatch):
    """'how to get a grant' pairs University Grant form with grant guidelines without false RMC 006/008 prefix collisions."""
    assistant = _make_offline_assistant(monkeypatch)
    res = assistant.ask("how to get a grant", filter_active=True, scope="All", top_k=6)
    doc_ids = {s["doc_id"] for s in res["sources"]}
    assert "FORM-RMC-073" in doc_ids
    assert any(cid in doc_ids for cid in ("CIRC-RMC-165", "CIRC-RMC-156"))
    # FORM-RMC-068 (completion form) must NOT pull in RMC 006 via 25-char 'senarai semak & borang pe' collision
    form68_links = assistant._resolve_linked_forms(
        "RMC-TAMAT - Senarai Semak & Borang Perakuan Tamat Penyelidikan (Pindaan Mei 2025)",
        circular_id="FORM-RMC-068",
    )
    assert [f["doc_id"] for f in form68_links] == ["FORM-RMC-068"]


def test_strip_reasoning_tags_handles_closed_and_unclosed():
    """Reasoning tag stripper removes both closed and unclosed <think> blocks cleanly."""
    from src.ai_provider import _strip_reasoning_tags

    assert _strip_reasoning_tags("<think>internal notes</think>Final answer.") == "Final answer."
    assert _strip_reasoning_tags("Answer prefix <think>unclosed reasoning") == "Answer prefix"
    assert _strip_reasoning_tags("<think>truncated reasoning without closing tag") == ""


def test_cross_lingual_corporate_card_and_cashless_body_chunks(monkeypatch):
    """Corporate credit card English query retrieves CIRC-BEN-012 under scope='All', and cashless policy includes substantive body text."""
    assistant = _make_offline_assistant(monkeypatch)

    card_res = assistant.hybrid_search(
        "What is the corporate credit card cash advance and settlement procedure at UUM Bursar?",
        top_k=6,
        filter_active=True,
        scope="All",
    )
    assert any(r.get("doc_id") == "CIRC-BEN-012" for r in card_res)

    cashless_res = assistant.hybrid_search(
        "Apakah garis panduan pelaksanaan polisi tanpa tunai cashless policy di PTJ UUM?",
        top_k=6,
        filter_active=True,
        scope="All",
    )
    ben10_chunks = [r for r in cashless_res if r.get("doc_id") == "CIRC-BEN-010"]
    assert len(ben10_chunks) > 0
    assert any(
        "julai 2024" in (r.get("chunk_text") or "").lower()
        or "july 2024" in (r.get("chunk_text") or "").lower()
        or "duitnow" in (r.get("chunk_text") or "").lower()
        for r in ben10_chunks
    )


def test_should_carry_previous_query_blocks_topic_switches_and_generic_demonstratives():
    """Only genuine follow-ups carry previous_query; standalone topic switches and 'universiti ini'/'this year' do not bleed."""
    from src.search import _should_carry_previous_query

    # Topic switches -> False
    assert _should_carry_previous_query("RMC 008", "SOC handbooks 26 27") is False
    assert _should_carry_previous_query(
        "pelupusan aset universiti yang rosak",
        "RMC 008 graduate research assistant GRA appointment checklist",
    ) is False
    assert _should_carry_previous_query(
        "Apakah prosedur pelupusan aset di universiti ini?",
        "RMC 008 graduate research assistant GRA appointment checklist",
    ) is False
    assert _should_carry_previous_query(
        "What is the cashless policy at this university this year?",
        "SOC handbooks 26 27",
    ) is False
    assert _should_carry_previous_query(
        "Apakah kadar elaun perjalanan tahun ini?",
        "SOC handbooks 26 27",
    ) is False

    # Genuine follow-ups -> True
    assert _should_carry_previous_query("borang mana?", "RMC 008 GRA appointment") is True
    assert _should_carry_previous_query("what forms for that?", "pelupusan aset universiti") is True
    assert _should_carry_previous_query(
        "What are the deadlines for this?",
        "Bursar Circular 15/2015 Visiting Scholars",
    ) is True
    assert _should_carry_previous_query(
        "How about postgraduate?",
        "What are the graduation credit requirements?",
    ) is True


def test_multiturn_topic_switch_prevents_rmc008_bleed_into_asset_disposal(monkeypatch):
    """Switching from RMC 008 to asset disposal in the same thread retrieves FORM-BEN-017 without RMC 008 bleed."""
    assistant = _make_offline_assistant(monkeypatch)
    res = assistant.ask(
        "Apakah proses dan borang pelupusan aset universiti yang rosak?",
        filter_active=True,
        scope="All",
        top_k=6,
        previous_query="RMC 008 graduate research assistant GRA appointment checklist and allowance",
    )
    doc_ids = [s["doc_id"] for s in res["sources"]]
    assert doc_ids[0] == "FORM-BEN-017"
    assert "FORM-RMC-060" not in doc_ids
    assert all("rmc 008" not in (s.get("circular_ref_no") or "").lower() for s in res["sources"])


def test_abstention_and_uncited_chunks_filter_linked_forms_and_followups(monkeypatch):
    """Abstentions return empty linked_forms and follow_up_questions; grounded answers only use cited sources."""
    assistant = _make_offline_assistant(monkeypatch)

    # 1. Abstention response -> linked_forms == [] and follow_up_questions == []
    monkeypatch.setattr(
        assistant.ai,
        "generate_chat_response",
        lambda q, chunks, **kw: (
            "**Key Takeaway:** No official UUM document or circular in the database covers a staff EV purchase subsidy.",
            "Google Gemini (gemini-2.5-flash)",
        ),
    )
    abstain_res = assistant.ask(
        "How do UUM staff apply for the personal electric vehicle EV purchase subsidy?",
        filter_active=True,
        scope="All",
        top_k=6,
    )
    assert abstain_res["linked_forms"] == []
    assert abstain_res["follow_up_questions"] == []

    # 2. Grounded response citing only [Source 1] -> ignores uncited tangential [Source 2] carrying RMC 008
    fake_chunks = [
        {
            "doc_id": "CDOC-CAS-028",
            "circular_id": "CDOC-CAS-028",
            "circular_ref_no": "SOC handbooks 26 27",
            "title": "SOC handbooks 26 27",
            "department": "UUM CAS",
            "doc_type": "college_doc",
            "page_number": 1,
            "section_heading": "CREDIT HOURS",
            "chunk_text": "Minimum 120 credit hours.",
            "required_forms": "-",
            "combined_score": 0.92,
            "linked_forms": [],
        },
        {
            "doc_id": "CIRC-RMC-170",
            "circular_id": "CIRC-RMC-170",
            "circular_ref_no": "Garis Panduan Satreps Fy2026",
            "title": "Garis Panduan Satreps Fy2026",
            "department": "RMC",
            "doc_type": "circular",
            "page_number": 2,
            "section_heading": "Vot 11000",
            "chunk_text": "GRA allowance.",
            "required_forms": "RMC 008",
            "combined_score": 0.88,
            "linked_forms": [
                {
                    "doc_id": "FORM-RMC-060",
                    "code": "RMC 008",
                    "title": "Senarai Semak & Borang Permohonan Lantikan Baru RA / GRA (RMC 008)",
                    "file_format": "PDF",
                }
            ],
        },
    ]
    monkeypatch.setattr(assistant, "hybrid_search", lambda *args, **kwargs: fake_chunks)
    monkeypatch.setattr(
        assistant.ai,
        "generate_chat_response",
        lambda q, chunks, **kw: (
            "**Key Takeaway:** B.Sc. IT (Hons) at SOC requires 120 credit hours [Source 1].",
            "Google Gemini (gemini-2.5-flash)",
        ),
    )
    cited_res = assistant.ask(
        "How many credit hours do I need to graduate in SOC B.Sc. IT?",
        filter_active=True,
        scope="All",
        top_k=6,
    )
    assert cited_res["linked_forms"] == []
    assert len(cited_res["follow_up_questions"]) > 0
    assert all("satreps" not in q.lower() and "rmc 008" not in q.lower() for q in cited_res["follow_up_questions"])
    assert any("soc handbooks" in q.lower() for q in cited_res["follow_up_questions"])


def test_academic_calendar_bilingual_retrieval_dates_and_zero_id_collisions(monkeypatch):
    """EN & BM Academic Calendar queries rank active 2026/2027 calendar tables with real dates and 0 DB ID collisions."""
    import sqlite3
    from src.db import get_sqlite_path

    # Verify 0 poisoned/colliding circular_id rows in SQLite
    con = sqlite3.connect(get_sqlite_path())
    try:
        collisions = con.execute(
            "SELECT COUNT(*) FROM document_chunks WHERE chunk_id LIKE 'CHK-%' AND instr(chunk_id, circular_id) = 0"
        ).fetchone()[0]
        assert collisions == 0
    finally:
        con.close()

    assistant = _make_offline_assistant(monkeypatch)
    en_res = assistant.hybrid_search(
        "When is the course registration, add/drop week, and final exam period for session 2026/2027?",
        top_k=6,
        filter_active=True,
        scope="All",
    )
    en_top3_ids = [r["doc_id"] for r in en_res[:3]]
    assert any(did in en_top3_ids for did in ("CDOC-UNI-001", "CDOC-UNI-002"))
    en_top_text = " ".join(r.get("chunk_text", "") for r in en_res[:4])
    assert "2026" in en_top_text and "2027" in en_top_text
    assert any(lbl in en_top_text.lower() for lbl in ("final examination", "final assessment", "course registration"))

    bm_res = assistant.hybrid_search(
        "Bilakah tarikh cuti semester dan peperiksaan akhir sesi 2026/2027?",
        top_k=6,
        filter_active=True,
        scope="All",
    )
    assert bm_res[0]["doc_id"] in ("CDOC-UNI-001", "CDOC-UNI-002")
    assert bm_res[0].get("academic_session") == "2026/2027"


def test_system_about_and_greeting_queries_return_bilingual_overview(monkeypatch):
    """Meta-questions about UUM Guide & Forms and bare greetings return live system overview without hijacking RAG queries."""
    from src.search import _is_system_about_query

    assistant = _make_offline_assistant(monkeypatch)

    en_res = assistant.ask("hi what is uum guide n forms ?", filter_active=True, scope="All", top_k=6)
    assert en_res["provider"] == "System Guide"
    assert en_res["is_system_info"] is True
    assert en_res["language"] == "en"
    assert en_res["sources"] == []
    assert "UUM Guide & Forms" in en_res["answer"]
    assert "UUM Experts" in en_res["answer"]
    assert len(en_res["follow_up_questions"]) == 3

    ms_res = assistant.ask("apakah sistem uum guide & forms?", filter_active=True, scope="All", top_k=6)
    assert ms_res["provider"] == "System Guide"
    assert ms_res["is_system_info"] is True
    assert ms_res["language"] == "ms"
    assert "pembantu AI dwibahasa" in ms_res["answer"]
    assert len(ms_res["follow_up_questions"]) == 3

    salam_res = assistant.ask("assalamualaikum", filter_active=True, scope="All", top_k=6)
    assert salam_res["provider"] == "System Guide"
    assert salam_res["language"] == "ms"

    # Must NEVER hijack real domain queries or unrelated off-topic queries
    assert _is_system_about_query("hi") is True
    assert _is_system_about_query("what can you do?") is True
    assert _is_system_about_query("how do I apply for a UUM research grant?") is False
    assert _is_system_about_query("hi how to apply for RMC 008?") is False
    assert _is_system_about_query("what is 2+2") is False


def test_pb10_2026_travel_calculation_retrieval_excludes_superseded(monkeypatch):
    """BM and EN travel queries WITHOUT 'PB 10/2026' rank CIRC-BEN-018 #1, exclude old rates, and route superseded circular questions to p.1-2."""
    assistant = _make_offline_assistant(monkeypatch)
    superseded_ids = {
        "CIRC-BEN-030",
        "CIRC-BEN-050",
        "CIRC-BEN-069",
        "CIRC-BEN-097",
        "CIRC-BEN-100",
        "CIRC-BEN-101",
        "FORM-BEN-050",
        "FORM-BEN-051",
        "FORM-RMC-067",
    }

    # 1. BM car mileage calculation query WITHOUT mentioning 'PB 10/2026' or 'WP1.4'
    q1_res = assistant.hybrid_search(
        "Saya staf UUM yang memandu kereta sendiri dari Sintok ke Kuala Lumpur dan balik sejauh 920 km untuk tugas rasmi. Kira jumlah elaun perjalanan kenderaan mengikut Pekeliling Bendahari terkini langkah demi langkah.",
        top_k=6,
        filter_active=True,
        scope="All",
    )
    assert len(q1_res) > 0
    assert q1_res[0]["doc_id"] == "CIRC-BEN-018"
    assert any(r["doc_id"] == "CIRC-BEN-018" and r["page_number"] in (1, 19) for r in q1_res)
    assert all(r["doc_id"] not in superseded_ids for r in q1_res)
    assert all(not (r["doc_id"] == "CIRC-BEN-095" and r["page_number"] >= 7) for r in q1_res)

    # 2. BM multi-component calculation (meal + lodging + mileage) WITHOUT 'PB 10/2026'
    q4_res = assistant.hybrid_search(
        "Saya pensyarah Gred 9 SSPA (Gred 41 SSM) bertugas rasmi di Pulau Pinang selama 3 hari 2 malam, menginap di rumah saudara (lojing) dan memandu kereta sendiri sejauh 280 km pergi balik. Kira anggaran tuntutan elaun makan, elaun lojing, dan perbatuan.",
        top_k=6,
        filter_active=True,
        scope="All",
    )
    assert q4_res[0]["doc_id"] == "CIRC-BEN-018"
    q4_pb10_pages = {r["page_number"] for r in q4_res if r["doc_id"] == "CIRC-BEN-018"}
    assert len(q4_pb10_pages & {1, 13, 18, 19}) >= 2
    assert all(r["doc_id"] not in superseded_ids for r in q4_res)

    # 2b. EN versions of both calculation queries (gates for RM878.00 and RM615.00 answers)
    en_920 = assistant.hybrid_search(
        "I am UUM staff driving my own car from Sintok to Kuala Lumpur and back, 920 km in total, for official duty. Calculate my vehicle mileage allowance step by step under the latest Bursar circular.",
        top_k=6,
        filter_active=True,
        scope="All",
    )
    assert en_920[0]["doc_id"] == "CIRC-BEN-018"
    assert any(r["doc_id"] == "CIRC-BEN-018" and r["page_number"] == 19 for r in en_920)
    assert all(r["doc_id"] not in superseded_ids for r in en_920)

    en_penang = assistant.hybrid_search(
        "I am a Grade 41 SSM (SSPA Grade 9) lecturer on official duty in Penang for 3 days 2 nights, staying with relatives (lodging allowance) and driving my own car 280 km return. Estimate my meal allowance, lodging allowance and mileage claim.",
        top_k=6,
        filter_active=True,
        scope="All",
    )
    assert en_penang[0]["doc_id"] == "CIRC-BEN-018"
    en_penang_pages = {r["page_number"] for r in en_penang if r["doc_id"] == "CIRC-BEN-018"}
    assert len(en_penang_pages & {13, 18, 19}) >= 2
    assert all(r["doc_id"] not in superseded_ids for r in en_penang)

    # 3. EN comparison query for Sabah/Sarawak vs Peninsular Malaysia (must retrieve p.13, p.16, p.18 and no Lampiran E on domestic chunks)
    q5_res = assistant.hybrid_search(
        "Compare the meal allowance, hotel ceiling, and lodging allowance for a Grade 41/44 (SSPA Grade 9/10) UUM officer travelling on official duty to Sabah or Sarawak versus Peninsular Malaysia",
        top_k=6,
        filter_active=True,
        scope="All",
    )
    assert q5_res[0]["doc_id"] == "CIRC-BEN-018"
    q5_pb10_pages = {r["page_number"] for r in q5_res if r["doc_id"] == "CIRC-BEN-018"}
    assert {13, 16, 18}.issubset(q5_pb10_pages)
    assert all(r["doc_id"] not in superseded_ids for r in q5_res)

    # 4. Supersession query asking whether PB 3/2023 and PB 8/2024 are still applicable -> retrieves CIRC-BEN-018 p.1 & p.2
    q6_res = assistant.hybrid_search(
        "Adakah Pekeliling Bendahari Bil. 3/2023 dan Bil. 8/2024 masih terpakai untuk tuntutan perjalanan staf UUM? Bilakah tarikh kuat kuasa pekeliling baharu dan apakah ringkasan perubahan kadarnya?",
        top_k=6,
        filter_active=True,
        scope="All",
    )
    assert q6_res[0]["doc_id"] == "CIRC-BEN-018"
    q6_pb10_pages = {r["page_number"] for r in q6_res if r["doc_id"] == "CIRC-BEN-018"}
    assert {1, 2}.issubset(q6_pb10_pages)

    # 5. Ambiguous KL trip query must NOT retrieve abolished PB 2/2020 Tambang Gantian RM225/RM450 rates
    q8_res = assistant.hybrid_search(
        "How much travel allowance can I claim for a 3-day official trip to Kuala Lumpur?",
        top_k=6,
        filter_active=True,
        scope="All",
    )
    assert q8_res[0]["doc_id"] == "CIRC-BEN-018"
    assert all(r["doc_id"] not in superseded_ids for r in q8_res)
    assert all("225" not in (r.get("chunk_text") or "") for r in q8_res)



class _EmptyPostgresCursor:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, *args, **kwargs):
        return None

    def fetchall(self):
        return []


class _EmptyPostgresConnection:
    def cursor(self):
        return _EmptyPostgresCursor()


class _StubEmbedder:
    def get_embedding(self, query):
        return [0.1] * 768


def test_postgres_travel_query_does_not_reference_sqlite_connection():
    """A travel-allowance query on the PostgreSQL backend must not touch the SQLite-only connection."""
    assistant = object.__new__(UUMAssistant)
    assistant.use_postgres = True
    assistant.pg_con = _EmptyPostgresConnection()
    assistant.sqlite_con = None
    assistant.ai = _StubEmbedder()
    assistant._ensure_fresh_sqlite = lambda: None

    assert assistant.hybrid_search("mileage claim for official travel") == []


def _two_fake_chunks():
    return [
        {
            "doc_id": "CDOC-CAS-028",
            "circular_id": "CDOC-CAS-028",
            "circular_ref_no": "SOC handbooks 26 27",
            "title": "SOC handbooks 26 27",
            "department": "UUM CAS",
            "doc_type": "college_doc",
            "page_number": 1,
            "section_heading": "CREDIT HOURS",
            "chunk_text": "Minimum 120 credit hours.",
            "required_forms": "-",
            "combined_score": 0.92,
            "linked_forms": [],
        },
        {
            "doc_id": "CIRC-RMC-170",
            "circular_id": "CIRC-RMC-170",
            "circular_ref_no": "Garis Panduan Satreps Fy2026",
            "title": "Garis Panduan Satreps Fy2026",
            "department": "RMC",
            "doc_type": "circular",
            "page_number": 3,
            "section_heading": "Vot 11000",
            "chunk_text": "GRA allowance.",
            "required_forms": "-",
            "combined_score": 0.88,
            "linked_forms": [],
        },
    ]


def _ask_with_stub_answer(monkeypatch, answer_text, provider="Google Gemini (gemini-2.5-flash)"):
    assistant = _make_offline_assistant(monkeypatch)
    monkeypatch.setattr(assistant, "hybrid_search", lambda *args, **kwargs: _two_fake_chunks())
    monkeypatch.setattr(assistant.ai, "generate_chat_response", lambda q, chunks, **kw: (answer_text, provider))
    return assistant.ask("How many credit hours do I need to graduate?", filter_active=True, scope="All", top_k=6)


def test_abstained_answer_reports_status_and_zero_cited_sources(monkeypatch):
    """An 'I don't know' answer must say so, so the UI never presents checked chunks as citations."""
    res = _ask_with_stub_answer(
        monkeypatch, "**Key Takeaway:** No official UUM document in the database covers that topic."
    )
    assert res["status"] == "abstained"
    assert res["citations"] == []
    assert res["cited_count"] == 0
    assert res["checked_count"] == 2
    assert len(res["sources"]) == 2  # positions kept for [Source N] mapping and n8n compatibility
    assert res["degraded"] is False


def test_grounded_answer_lists_citations_with_pages(monkeypatch):
    res = _ask_with_stub_answer(
        monkeypatch,
        "**Key Takeaway:** GRA allowance applies [Source 2, p. 3]. You need 120 credit hours [Source 1] [Source 2, p. 3].",
    )
    assert res["status"] == "answered"
    assert res["citations"] == [
        {"n": 2, "source_index": 1, "page": 3},
        {"n": 1, "source_index": 0, "page": None},
    ]
    assert res["cited_count"] == 2
    assert res["checked_count"] == 2


def test_clarifying_question_is_not_reported_as_abstention(monkeypatch):
    res = _ask_with_stub_answer(
        monkeypatch, "**Key Takeaway:** Which programme and intake cohort are you enrolled in?"
    )
    assert res["status"] == "clarify"
    assert res["cited_count"] == 0
    assert res["follow_up_questions"] == []


def test_offline_engine_answer_is_flagged_degraded(monkeypatch):
    res = _ask_with_stub_answer(
        monkeypatch, "**Key Takeaway:** Excerpts [Source 1] [Source 2].", provider="Offline Extractive Engine"
    )
    assert res["status"] == "offline"
    assert res["degraded"] is True
    assert res["checked_count"] == 2


def test_empty_retrieval_and_system_answers_carry_status(monkeypatch):
    assistant = _make_offline_assistant(monkeypatch)
    monkeypatch.setattr(assistant, "hybrid_search", lambda *args, **kwargs: [])
    empty = assistant.ask("zzqx nonexistent topic", filter_active=True, scope="All", top_k=6)
    assert empty["status"] == "abstained"
    assert (empty["cited_count"], empty["checked_count"], empty["citations"]) == (0, 0, [])

    about = assistant.ask("hello", filter_active=True, scope="All", top_k=6)
    assert about["status"] == "system"
    assert (about["cited_count"], about["checked_count"]) == (0, 0)


def test_cited_page_that_contradicts_the_chunk_is_dropped_from_text_and_citations(monkeypatch):
    res = _ask_with_stub_answer(
        monkeypatch, "**Key Takeaway:** GRA allowance applies [Source 2, p. 9] and needs 120 credits [Source 1, p. 1]."
    )
    assert res["citations"] == [
        {"n": 2, "source_index": 1, "page": None},
        {"n": 1, "source_index": 0, "page": 1},
    ]
    assert "[Source 2]" in res["answer"] and "p. 9" not in res["answer"]
    assert "[Source 1, p. 1]" in res["answer"]


def test_previous_answer_reaches_the_model_only_for_genuine_follow_ups(monkeypatch):
    assistant = _make_offline_assistant(monkeypatch)
    monkeypatch.setattr(assistant, "hybrid_search", lambda *args, **kwargs: _two_fake_chunks())
    seen = []
    monkeypatch.setattr(
        assistant.ai,
        "generate_chat_response",
        lambda q, chunks, conversation=None: (seen.append(conversation) or ("Answer [Source 1].", "Google Gemini (x)")),
    )
    prev_q = "Bursar Circular 15/2015 Visiting Scholars"
    prev_a = "Payment is monthly [Source 1]."

    assistant.ask("What are the deadlines for this?", previous_query=prev_q, previous_answer=prev_a)
    assistant.ask("How many credit hours do I need to graduate?", previous_query=prev_q, previous_answer=prev_a)

    assert seen == [(prev_q, prev_a), None]


def test_form_context_is_capped_and_steers_retrieval_and_prompt(monkeypatch):
    assistant = _make_offline_assistant(monkeypatch)
    queries = []
    monkeypatch.setattr(assistant, "hybrid_search", lambda q, **kw: (queries.append(q) or _two_fake_chunks()))
    seen = []
    monkeypatch.setattr(
        assistant.ai,
        "generate_chat_response",
        lambda q, chunks, conversation=None, form_context=None: (seen.append(form_context) or ("Answer [Source 1].", "Google Gemini (x)")),
    )
    form = {
        "doc_id": "FORM-RMC-073",
        "form_code": "RMC-APP-GU",
        "form_title": "University Grant Application",
        "section_title": "Section F: Detailed Budget Breakdown by Vot",
        "field_labels": ["Vote 35000 — Accessories & Equipment"] * 80,
    }

    assistant.ask("Is there a limit for equipment?", form_context=form)
    assistant.ask("Is there a limit for equipment?")

    assert "RMC-APP-GU" in queries[0] and "Detailed Budget" in queries[0]
    assert queries[1] == "Is there a limit for equipment?"
    assert seen[0].startswith("Form: University Grant Application (RMC-APP-GU)")
    assert "Section: Section F: Detailed Budget Breakdown by Vot" in seen[0]
    assert len(seen[0]) <= 600
    assert seen[1] is None


class _RecordingPostgresConnection:
    def __init__(self):
        self.sql = []

    def cursor(self):
        conn = self

        class _Cur(_EmptyPostgresCursor):
            def execute(self, sql, *args, **kwargs):
                conn.sql.append(sql)

        return _Cur()


class _FailedEmbedder:
    def get_embedding(self, query):
        return None


def test_postgres_search_skips_vector_query_when_query_embedding_failed():
    assistant = object.__new__(UUMAssistant)
    assistant.use_postgres = True
    assistant.pg_con = _RecordingPostgresConnection()
    assistant.sqlite_con = None
    assistant.ai = _FailedEmbedder()
    assistant._ensure_fresh_sqlite = lambda: None

    assert assistant.hybrid_search("GRA allowance") == []
    assert not any("<=>" in sql for sql in assistant.pg_con.sql)


def test_tidy_display_title_fixes_tracker_casing():
    assert tidy_display_title("icc 24 persetujuan pencipta selain uum") == "ICC 24 Persetujuan Pencipta Selain UUM"
    assert tidy_display_title("Icc-24 Persetujuan-Pencipta-Selain-Uum") == "ICC-24 Persetujuan Pencipta Selain UUM"
    assert tidy_display_title("Icc009 Nda Icc Uum 2022") == "ICC009 NDA ICC UUM 2022"
    assert tidy_display_title("merged pekeliling bil 5 2026 dan panduan kkk") == "Merged Pekeliling Bil 5 2026 dan Panduan KKK"
    assert tidy_display_title("Perbendaharaan Wp1.4 Kadar") == "Perbendaharaan WP1.4 Kadar"
    # Codes, all-caps and brand casing are left alone.
    assert tidy_display_title("FORM-RMC-073") == "FORM-RMC-073"
    assert tidy_display_title("PEKELILING BENDAHARI BIL. 8/2023") == "PEKELILING BENDAHARI BIL. 8/2023"
    assert tidy_display_title("Kursus Persijilan CoPED") == "Kursus Persijilan CoPED"
    assert tidy_display_title(None) == ""


def test_doc_registry_points_fillers_at_word_copy_but_keeps_official_source(monkeypatch, tmp_path):
    """A .pdf form with a converted Word copy is filled from the .docx; preview/download keep the PDF."""
    import sqlite3

    import src.search as search_mod

    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute(
        "CREATE TABLE required_documents_forms (id, form_code, form_title, department, related_circular,"
        " project_activity_type, is_mandatory, file_path, file_format)"
    )
    pdf = "circular_forms/RMC/01_Forms/Borang Ujian.pdf"
    con.execute("INSERT INTO required_documents_forms VALUES ('FORM-T-1','T-1','Borang Ujian','RMC','','','',?, 'PDF')", (pdf,))
    con.execute("INSERT INTO required_documents_forms VALUES ('FORM-T-2','T-2','Tiada Salinan','RMC','','','','circular_forms/x.pdf','PDF')")
    converted = tmp_path / search_mod.converted_docx_rel_path(pdf)
    converted.parent.mkdir(parents=True)
    converted.write_bytes(b"docx")
    monkeypatch.setattr(search_mod, "ROOT_DIR", str(tmp_path))

    assistant = object.__new__(UUMAssistant)
    assistant.sqlite_con = con
    registry, _forms = assistant._load_doc_registry()

    assert registry["FORM-T-1"]["file_path"] == "circular_forms/.word_converted/RMC/01_Forms/Borang Ujian.pdf.docx"
    assert registry["FORM-T-1"]["source_file_path"] == pdf
    assert registry["FORM-T-1"]["converted_from"] == "PDF"
    assert registry["FORM-T-2"]["file_path"] == "circular_forms/x.pdf"
    assert "source_file_path" not in registry["FORM-T-2"]


def test_doc_registry_prefers_word_copy_then_overlay_then_fillsheet(monkeypatch, tmp_path):
    """Word conversion > original-layout overlay > re-typed fill-in sheet; each marks converted_kind."""
    import sqlite3

    import src.search as search_mod

    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute(
        "CREATE TABLE required_documents_forms (id, form_code, form_title, department, related_circular,"
        " project_activity_type, is_mandatory, file_path, file_format)"
    )
    both, sheet_only, scan = "circular_forms/A/both.pdf", "circular_forms/A/scan.png", "circular_forms/A/scan2.pdf"
    for i, fp in enumerate((both, sheet_only, scan)):
        con.execute("INSERT INTO required_documents_forms VALUES (?,?,?,'RMC','','','',?,'')", (f"FORM-T-{i}", f"T-{i}", "t", fp))
    for rel in (
        search_mod.converted_docx_rel_path(both),
        search_mod.overlay_json_rel_path(both),
        search_mod.fillsheet_docx_rel_path(both),
        search_mod.fillsheet_docx_rel_path(sheet_only),
        search_mod.overlay_json_rel_path(scan),
        search_mod.fillsheet_docx_rel_path(scan),
    ):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_bytes(b"docx")
    monkeypatch.setattr(search_mod, "ROOT_DIR", str(tmp_path))

    assistant = object.__new__(UUMAssistant)
    assistant.sqlite_con = con
    registry, _forms = assistant._load_doc_registry()

    assert registry["FORM-T-0"]["file_path"].endswith("both.pdf.docx")
    assert registry["FORM-T-0"]["converted_kind"] == "word"
    assert registry["FORM-T-1"]["file_path"].endswith("scan.png.fillsheet.docx")
    assert registry["FORM-T-1"]["converted_kind"] == "fillsheet"
    assert registry["FORM-T-1"]["source_file_path"] == sheet_only
    assert registry["FORM-T-2"]["file_path"].endswith("scan2.pdf.overlay.json")
    assert registry["FORM-T-2"]["converted_kind"] == "overlay"
    assert registry["FORM-T-2"]["source_file_path"] == scan


_CUTI_GANTIAN_COPIES = {"FORM-ADM-091", "CFORM-CAS-071", "CFORM-COB-013", "CFORM-COB-088"}


def test_university_wide_form_copies_collapse_to_one(monkeypatch):
    """Cuti Gantian is filed under 4 folders: All UUM shows only the central office copy."""
    assistant = _make_offline_assistant(monkeypatch)
    res = assistant.ask("saya nak mohon cuti gantian", filter_active=True, scope="All", top_k=6)
    source_copies = {s["doc_id"] for s in res["sources"]} & _CUTI_GANTIAN_COPIES
    form_copies = {f["doc_id"] for f in res["linked_forms"]} & _CUTI_GANTIAN_COPIES
    assert source_copies == {"FORM-ADM-091"}
    assert form_copies == {"FORM-ADM-091"}


def test_named_school_gets_its_own_copy_of_university_wide_form(monkeypatch):
    """Naming TISSA returns TISSA's Cuti Gantian copy instead of the central one."""
    assistant = _make_offline_assistant(monkeypatch)
    results = assistant.hybrid_search("borang cuti gantian TISSA", top_k=6, filter_active=True, scope="All")
    assert {r["doc_id"] for r in results} & _CUTI_GANTIAN_COPIES == {"CFORM-COB-088"}


def test_different_school_forms_with_shared_name_stay_separate():
    """Pinjaman Peralatan (TISSA vs SOG) and thesis forms are different per school, so they are never collapsed."""
    from src.search import _central_form_family

    assert _central_form_family({"doc_type": "college_form", "title": "Borang Pinjaman Peralatan"}) is None
    assert _central_form_family({"doc_type": "college_form", "title": "Submission of Final Thesis"}) is None
    assert _central_form_family({"doc_type": "college_form", "title": "Borang permohonan cuti gantian - pink"}) == "cuti gantian"
    assert _central_form_family({"doc_type": "circular", "title": "Cuti Gantian"}) is None


def test_rate_table_split_across_chunks_is_joined(monkeypatch):
    """CIRC-BEN-080 p.8 cuts the speaker-fee table after its header: the RM rows must reach the answer."""
    from src.search import _ends_with_lead_in, _next_chunk_id

    assert _next_chunk_id("CHK-CIRC-BEN-080-011") == "CHK-CIRC-BEN-080-012"
    assert _next_chunk_id("no-counter") is None
    assert _ends_with_lead_in("... adalah layak dibayar saguhati atas kadar seperti berikut:\nKadar Bayaran Saguhati Had")
    assert not _ends_with_lead_in("Pegawai yang menuntut Bayaran Saguhati tidak layak menuntut Elaun Lebih Masa.")

    assistant = _make_offline_assistant(monkeypatch)
    q = "Berapakah kadar bayaran saguhati pensyarah penceramah dan fasilitator sambilan?"
    results = assistant.hybrid_search(q, top_k=6, filter_active=True, scope="All")
    ben080 = [r for r in results if r["doc_id"] == "CIRC-BEN-080"]
    assert ben080
    assert any("RM300.00" in r["chunk_text"] for r in ben080)
