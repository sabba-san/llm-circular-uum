"""Unit tests for dynamic Gemini/Groq model discovery, ranking, TTL cache, and 404 self-healing."""

import pytest
from unittest.mock import MagicMock
import requests
from src.ai_provider import (
    AIProvider,
    OFFLINE_PROVIDER_NAME,
    _rank_gemini_models,
    _rank_groq_models,
    extract_cited_source_indices,
    is_abstention_response,
    is_english_query,
    normalize_citation_tags,
)


def test_rank_gemini_models_filters_non_chat_and_prefers_latest_stable():
    payload = [
        {"name": "models/gemini-2.5-flash-preview-tts", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-2.5-flash-image", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-embedding-001", "supportedGenerationMethods": ["embedContent"]},
        {"name": "models/gemini-flash-latest", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-2.5-flash", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-3.1-flash-lite", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-2.5-flash-lite", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-3-flash-preview", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-4.0-flash", "supportedGenerationMethods": ["generateContent"]},
    ]
    ranked = _rank_gemini_models(payload, max_models=3)
    assert len(ranked) == 3
    assert ranked[0] == "gemini-4.0-flash"
    assert ranked[1] == "gemini-3.1-flash-lite"
    assert all("tts" not in m and "image" not in m and "embedding" not in m for m in ranked)


def test_rank_groq_models_excludes_non_chat_and_ranks_by_scale_and_recency():
    payload = [
        {"id": "whisper-large-v3", "created": 9999999999},
        {"id": "meta-llama/llama-prompt-guard-2-86m", "created": 9999999999},
        {"id": "canopylabs/orpheus-v1-english", "created": 9999999999},
        {"id": "openai/gpt-oss-safeguard-20b", "created": 9999999999},
        {"id": "openai/gpt-oss-20b", "created": 100},
        {"id": "qwen/qwen3.8-27b", "created": 200},
        {"id": "openai/gpt-oss-120b", "created": 150},
        {"id": "meta-llama/llama-4-70b-instruct", "created": 300},
    ]
    ranked = _rank_groq_models(payload, max_models=3)
    assert ranked == [
        "openai/gpt-oss-120b",
        "meta-llama/llama-4-70b-instruct",
        "qwen/qwen3.8-27b",
    ]


def test_groq_404_triggers_discovery_refresh_and_recovers(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key")
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    provider = AIProvider()
    # Seed stale cached model that will 404
    provider._groq_models_cache = (9999999999.0, ["retired-model-70b"])

    def fake_get(url, **kwargs):
        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = {
            "data": [
                {"id": "new-latest-120b", "created": 500},
            ]
        }
        return resp

    post_calls = []

    def fake_post(url, json=None, **kwargs):
        model = (json or {}).get("model")
        post_calls.append(model)
        resp = MagicMock()
        if model == "retired-model-70b":
            resp.status_code = 404
            resp.text = "model not found"
        else:
            resp.status_code = 200
            resp.json.return_value = {
                "choices": [
                    {
                        "message": {
                            "content": "<think>internal thought</think>This is a verified grounded UUM answer from the refreshed model."
                        }
                    }
                ]
            }
        return resp

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(requests, "post", fake_post)

    text, model_used = provider._call_groq("sys", "user")
    assert post_calls == ["retired-model-70b", "new-latest-120b"]
    assert model_used == "new-latest-120b"
    assert text == "This is a verified grounded UUM answer from the refreshed model."


def test_is_english_query_handles_noun_phrase_english_and_bm_symmetrically():
    assert is_english_query("Visiting Scholars emolument payment dates Bursar Circular No 15/2015") is True
    assert is_english_query("Bachelor of Science in Information Technology with Honours SOC curriculum and credit requirements") is True
    assert is_english_query("Postgraduate Academic Handbook 2026 edition graduation and thesis requirements") is True
    assert is_english_query("Apakah garis panduan pelaksanaan polisi tanpa tunai cashless policy di PTJ UUM?") is False
    assert is_english_query("Berapakah kadar bayaran saguhati pensyarah penceramah dan fasilitator sambilan?") is False
    assert is_english_query("Kadar bayaran saguhati penceramah sambilan") is False


def test_generate_chat_response_includes_enriched_metadata_and_guardrail_prompts(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test_key")
    provider = AIProvider()
    captured_prompts = []

    def fake_gemini(prompt, **kwargs):
        captured_prompts.append(prompt)
        return "**Key Takeaway:** Grounded test answer [Source 1].", "gemini-2.5-flash"

    monkeypatch.setattr(provider, "_call_gemini", fake_gemini)

    chunks = [
        {
            "circular_ref_no": "CDOC-CAS-028",
            "title": "SOC handbooks 26 27",
            "department": "UUM CAS",
            "status": "Active",
            "academic_session": "2026/2027",
            "page_number": 1,
            "section_heading": "CREDIT HOURS",
            "required_forms": "-",
            "chunk_text": "Minimum 120 credit hours.",
        }
    ]
    ans, prov = provider.generate_chat_response(
        "Visiting Scholars emolument payment dates Bursar Circular No 15/2015",
        chunks,
    )
    assert "Google Gemini" in prov
    assert "Grounded test answer" in ans
    assert len(captured_prompts) == 1
    p = captured_prompts[0]
    assert "Title: SOC handbooks 26 27" in p
    assert "Session: 2026/2027" in p
    assert "Status: Active" in p
    assert "CLARIFICATION ON AMBIGUOUS CONTEXT" in p
    assert "STRICT FACTUAL GROUNDING & CLEAN ABSTENTION" in p


def test_prompt_includes_previous_turn_only_when_given(monkeypatch):
    """A follow-up must let the model see what it last answered; a fresh question must not."""
    monkeypatch.setenv("GEMINI_API_KEY", "test_key")
    provider = AIProvider()
    captured = []
    monkeypatch.setattr(provider, "_call_gemini", lambda prompt, **kw: (captured.append(prompt) or ("ok [Source 1]", "gemini-2.5-flash")))
    chunk = [{"circular_ref_no": "PB 10/2026", "chunk_text": "Mileage RM0.70/km.", "page_number": 2}]

    provider.generate_chat_response("What about for 920 km?", chunk, conversation=("What is the mileage rate?", "RM0.70 per km [Source 1]."))
    provider.generate_chat_response("What is the mileage rate?", chunk)
    provider.generate_chat_response("Bagaimana pula untuk 920 km?", chunk, conversation=("Berapa kadar perbatuan?", "RM0.70 sekm."))

    with_turn, without_turn, bm_turn = captured
    assert "=== CONVERSATION SO FAR ===" in with_turn
    assert "What is the mileage rate?" in with_turn and "RM0.70 per km [Source 1]." in with_turn
    assert with_turn.index("=== CONVERSATION SO FAR ===") < with_turn.index("=== OFFICIAL UUM CIRCULAR")
    assert "CONVERSATION SO FAR" not in without_turn
    assert "=== PERBUALAN SEBELUM INI ===" in bm_turn and "Berapa kadar perbatuan?" in bm_turn


def test_prompt_includes_the_form_being_filled_only_when_given(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test_key")
    provider = AIProvider()
    captured = []
    monkeypatch.setattr(provider, "_call_gemini", lambda prompt, **kw: (captured.append(prompt) or ("ok [Source 1]", "gemini-2.5-flash")))
    chunk = [{"circular_ref_no": "RMC 2025", "chunk_text": "Equipment max RM5,000.", "page_number": 1}]
    form = "Form: FORM-RMC-073 (RMC-APP-GU)\nSection: Section F: Budget"

    provider.generate_chat_response("Is there a limit for equipment?", chunk, form_context=form)
    provider.generate_chat_response("Is there a limit for equipment?", chunk)
    provider.generate_chat_response("Ada had untuk peralatan?", chunk, form_context=form)

    with_form, without_form, bm_form = captured
    assert "=== FORM BEING FILLED ===" in with_form and "Section: Section F: Budget" in with_form
    assert with_form.index("=== FORM BEING FILLED ===") < with_form.index("=== OFFICIAL UUM CIRCULAR")
    assert "FORM BEING FILLED" not in without_form
    assert "=== BORANG YANG SEDANG DIISI ===" in bm_form


def test_extract_cited_source_indices_handles_lists_ranges_separators_and_ignores_pages():
    text = (
        "Summary [Source 1], details [Sources 2 & 4], more [Source 3 and 5], "
        "BM [Sumber / Source 1 dan 6], page ref [Source 2, p. 19], "
        "circular [Source 1, Pekeliling Bil. 9/2026, p. 3], range [Sources 1–3], out of range [Source 9]."
    )
    assert extract_cited_source_indices(text, max_source=6) == [1, 2, 4, 3, 5, 6]
    assert extract_cited_source_indices("Only [Sources 1 & 3] apply.", max_source=6) == [1, 3]
    assert extract_cited_source_indices("No sources cited here.", max_source=6) == []


def test_is_abstention_response_enforces_negated_phrasing_and_opening_scope_when_cited():
    # Clean EN & BM abstentions (uncited)
    assert is_abstention_response(
        "**Key Takeaway:** No official UUM document or circular in the database covers a staff EV subsidy.",
        cited_indices=[],
    ) is True
    assert is_abstention_response(
        "**Rumusan Utama:** Tiada dokumen rasmi UUM ditemui dalam pangkalan data bagi dana persatuan RSY.",
        cited_indices=[],
    ) is True
    # Positive phrase "database covers" must NOT false-trigger abstention
    assert is_abstention_response(
        "**Key Takeaway:** The UUM circular database covers the GRA allowance rules [Source 1].",
        cited_indices=[1],
    ) is False
    # Cited answer with a minor caveat later in body must NOT be treated as abstention
    cited_with_body_caveat = (
        "**Key Takeaway:** Staff may claim local meal and travel allowances under the active circular [Source 1].\n\n"
        "### Exceptions\n"
        "Note that this circular does not cover international conference funding [Source 1]."
    )
    assert is_abstention_response(cited_with_body_caveat, cited_indices=[1]) is False
    # Refusal in the opening Key Takeaway paragraph IS an abstention even if tangential sources were mentioned
    cited_opening_refusal = (
        "**Key Takeaway:** No official UUM document in the database covers EV subsidies [Source 1].\n\n"
        "Please contact Jabatan Bendahari."
    )
    assert is_abstention_response(cited_opening_refusal, cited_indices=[1]) is True


def test_gemini_429_immediately_hands_off_to_groq_and_respects_cooldown(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gem_test")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    monkeypatch.delenv("AI_PRIMARY_PROVIDER", raising=False)
    provider = AIProvider()
    provider._gemini_models_cache = (9999999999.0, ["gemini-3.8-flash", "gemini-3.5-flash-lite"])
    provider._groq_models_cache = (9999999999.0, ["openai/gpt-oss-120b"])

    calls = []

    def fake_post(url, json=None, **kwargs):
        resp = MagicMock()
        if "generativelanguage.googleapis.com" in url:
            calls.append(("gemini", url))
            resp.status_code = 429
            resp.text = '{"error": {"code": 429, "message": "You exceeded your current quota"}}'
        else:
            calls.append(("groq", (json or {}).get("model"), (json or {}).get("messages", [])))
            resp.status_code = 200
            resp.json.return_value = {
                "choices": [
                    {
                        "message": {
                            "content": "**Key Takeaway:** Grounded UUM answer generated via Groq Cloud after Gemini 429 [Source 1]."
                        }
                    }
                ]
            }
        return resp

    monkeypatch.setattr(requests, "post", fake_post)

    sample_chunks = [{"circular_ref_no": "RMC 008", "department": "RMC", "page_number": 1, "chunk_text": "GRA checklist"}]

    # 1st call: hits Gemini 429 once -> immediately hands off to Groq (no flash-lite degradation)
    ans1, prov1 = provider.generate_chat_response("What is RMC 008?", sample_chunks)
    assert prov1 == "Groq Cloud (openai/gpt-oss-120b)"
    assert "Groq Cloud" in ans1
    assert sum(1 for c in calls if c[0] == "gemini") == 1
    assert sum(1 for c in calls if c[0] == "groq") == 1
    # Verify system prompt is NOT duplicated inside the Groq user message
    groq_msgs = [c[2] for c in calls if c[0] == "groq"][0]
    assert "CRITICAL MANDATORY INSTRUCTIONS" in groq_msgs[0]["content"]
    assert "CRITICAL MANDATORY INSTRUCTIONS" not in groq_msgs[1]["content"]

    # 2nd call during cooldown: skips Gemini completely and routes straight to Groq
    ans2, prov2 = provider.generate_chat_response("What is RMC 008?", sample_chunks)
    assert prov2 == "Groq Cloud (openai/gpt-oss-120b)"
    assert sum(1 for c in calls if c[0] == "gemini") == 1
    assert sum(1 for c in calls if c[0] == "groq") == 2


def test_ai_primary_provider_groq_routes_to_groq_first(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gem_test")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    monkeypatch.setenv("AI_PRIMARY_PROVIDER", "groq")
    provider = AIProvider()

    gemini_called = []
    monkeypatch.setattr(provider, "_call_gemini", lambda *a, **kw: (gemini_called.append(True) or ("fallback", "gemini-2.5-flash")))
    monkeypatch.setattr(
        provider,
        "_call_groq",
        lambda sys_p, usr_p: ("**Key Takeaway:** Direct Groq primary response [Source 1].", "openai/gpt-oss-120b"),
    )

    ans, prov = provider.generate_chat_response(
        "What is RMC 008?",
        [{"circular_ref_no": "RMC 008", "department": "RMC", "page_number": 1, "chunk_text": "GRA"}],
    )
    assert prov == "Groq Cloud (openai/gpt-oss-120b)"
    assert "Direct Groq primary response" in ans
    assert gemini_called == []


def test_normalize_citation_tags_cleans_groq_lenticular_and_plus_formats():
    raw = (
        "Submit Borang RMC 001 【Source 1†Page 1】 and attach offer letter 【Source 2†Page 1】. "
        "Signatures needed 【Source 5†Page 1】【Source 6†Page 1】. "
        "Also handles compact [source2+1page], line refs 【Source 3†L16】, and 【4:1†source】."
    )
    cleaned = normalize_citation_tags(raw)
    assert "【" not in cleaned
    assert "†" not in cleaned
    assert "[Source 1, p. 1]" in cleaned
    assert "[Source 2, p. 1]" in cleaned
    assert "[Source 5, p. 1] [Source 6, p. 1]" in cleaned
    assert "[Source 3]" in cleaned
    assert "[Source 4]" in cleaned
    assert extract_cited_source_indices(raw, max_source=6) == [1, 2, 5, 6, 3, 4]


def test_openrouter_provider_label_names_the_model_actually_called(monkeypatch):
    """The provider label shown to users must match the OpenRouter model in the request payload."""
    for key in ("GEMINI_API_KEY", "GROQ_API_KEY", "AI_PRIMARY_PROVIDER"):
        monkeypatch.delenv(key, raising=False)
    provider = AIProvider()
    provider.gemini_key = ""
    provider.groq_key = ""
    provider.openrouter_key = "test-key"

    requested_models = []

    def fake_post(url, json=None, **kwargs):
        requested_models.append((json or {}).get("model"))
        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = {
            "choices": [{"message": {"content": "**Key Takeaway:** Grounded answer via OpenRouter [Source 1]."}}]
        }
        return resp

    monkeypatch.setattr(requests, "post", fake_post)

    sample_chunks = [{"circular_ref_no": "RMC 008", "department": "RMC", "page_number": 1, "chunk_text": "GRA checklist"}]
    _answer, provider_label = provider.generate_chat_response("What is RMC 008?", sample_chunks)

    assert requested_models == [requested_models[0]]
    assert provider_label == f"OpenRouter ({requested_models[0]})"


def test_extract_citations_pairs_sources_with_pages():
    from src.ai_provider import extract_citations

    text = "Rate [Source 2, p. 4]. Again [Source 2, p. 4] and [Source 1]. Range [Sources 3-4]. Bad [Source 9]. 【Source 1†Page 2】"
    assert extract_citations(text, max_source=4) == [
        {"n": 2, "source_index": 1, "page": 4},
        {"n": 1, "source_index": 0, "page": None},
        {"n": 3, "source_index": 2, "page": None},
        {"n": 4, "source_index": 3, "page": None},
        {"n": 1, "source_index": 0, "page": 2},
    ]
    assert extract_cited_source_indices(text, max_source=4) == [2, 1, 3, 4]


def test_reconcile_citation_pages_drops_only_pages_that_contradict_the_chunk():
    from src.ai_provider import reconcile_citation_pages

    chunks = [
        {"page_number": "4"},  # stored as a string: must still match an int citation
        {"page_number": 3},
        {"page_number": None},  # unknown page: nothing to check against, keep the cited page
        {},
    ]
    text = (
        "A [Source 1, p. 4]. B [Source 2, p. 9]. C [Source 2, p. 3]. "
        "D [Source 3, p. 7]. E [Source 4, p. 2]. F [Source 5, p. 1]. G [Source 2, page 9]."
    )
    assert reconcile_citation_pages(text, chunks) == (
        "A [Source 1, p. 4]. B [Source 2]. C [Source 2, p. 3]. "
        "D [Source 3, p. 7]. E [Source 4, p. 2]. F [Source 5, p. 1]. G [Source 2]."
    )
    assert reconcile_citation_pages("", chunks) == ""


def test_failed_live_embedding_is_reported_not_faked(monkeypatch):
    """With a Gemini key, a failed embedding must never be replaced by a hash pseudo-vector."""
    monkeypatch.delenv("EMBEDDING_PROVIDER", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "test_key")
    provider = AIProvider()

    def failing_post(*args, **kwargs):
        raise requests.ConnectionError("offline")

    monkeypatch.setattr(requests, "post", failing_post)
    monkeypatch.setattr("src.ai_provider.time.sleep", lambda *_: None)
    assert provider.get_embedding("mileage rate") is None
    assert provider.batch_get_embeddings(["a", "b"], delay=0) == [[0.0] * 768, [0.0] * 768]


def test_needs_embedding_flags_missing_zero_and_hash_vectors(monkeypatch):
    monkeypatch.delenv("EMBEDDING_PROVIDER", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "test_key")
    live = AIProvider()
    text = "PB 10/2026: 6.1.5\nMileage RM0.70/km"
    fake = live._generate_fallback_vector(text)
    assert live.needs_embedding(None, text)
    assert live.needs_embedding([0.0] * 768, text)
    assert live.needs_embedding(fake, text)
    assert not live.needs_embedding([0.02] * 768, text)

    monkeypatch.delenv("GEMINI_API_KEY")
    offline = AIProvider()
    offline.gemini_key = ""
    assert not offline.needs_embedding(fake, text)  # offline dev mode stores hash vectors on purpose


def _ollama_provider(monkeypatch, model):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_EMBED_MODEL", model)
    monkeypatch.setenv("OLLAMA_URL", "http://ollama.test:11434")
    return AIProvider()


def test_ollama_embeddings_stay_local_and_use_model_prefixes(monkeypatch):
    provider = _ollama_provider(monkeypatch, "nomic-embed-text")
    calls = []

    def fake_post(url, json=None, timeout=None):
        calls.append((url, json))
        res = MagicMock(status_code=200)
        res.json.return_value = {"embeddings": [[0.5] * 768 for _ in json["input"]]}
        return res

    monkeypatch.setattr(requests, "post", fake_post)
    assert provider.get_embedding("kadar perbatuan") == [0.5] * 768
    assert provider.batch_get_embeddings(["chunk one", "chunk two"], delay=0) == [[0.5] * 768, [0.5] * 768]

    assert all(url == "http://ollama.test:11434/api/embed" for url, _ in calls)
    assert calls[0][1] == {"model": "nomic-embed-text", "input": ["search_query: kadar perbatuan"]}
    assert calls[1][1]["input"] == ["search_document: chunk one", "search_document: chunk two"]

    bge = _ollama_provider(monkeypatch, "bge-m3")
    calls.clear()
    bge.get_embedding("kadar perbatuan")
    assert calls[0][1]["input"] == ["kadar perbatuan"]


def test_ollama_failure_is_reported_not_faked(monkeypatch):
    provider = _ollama_provider(monkeypatch, "nomic-embed-text")
    provider.gemini_key = ""

    def failing_post(*args, **kwargs):
        raise requests.ConnectionError("ollama down")

    monkeypatch.setattr(requests, "post", failing_post)
    assert provider.get_embedding("kadar perbatuan") is None
    assert provider.batch_get_embeddings(["a"], delay=0) == [[0.0] * 768]
    assert provider.needs_embedding(provider._generate_fallback_vector("x"), "x")


def test_forced_reembed_refuses_to_start_when_embeddings_are_down(monkeypatch):
    """A forced re-embed must not wipe real vectors when the embedding model is unreachable."""
    provider = _ollama_provider(monkeypatch, "bge-m3")

    def missing_model(*args, **kwargs):
        res = MagicMock(status_code=404, text='{"error":"model \\"bge-m3\\" not found"}')
        return res

    monkeypatch.setattr(requests, "post", missing_model)
    import pytest
    with pytest.raises(RuntimeError, match="bge-m3"):
        provider.require_working_embeddings()


def test_ollama_answers_locally_and_never_falls_back_to_cloud(monkeypatch):
    """With AI_PRIMARY_PROVIDER=ollama, document text must not reach Gemini/Groq, even on failure."""
    monkeypatch.setenv("AI_PRIMARY_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_CHAT_MODEL", "llama3.1")
    monkeypatch.setenv("OLLAMA_URL", "http://ollama.test:11434")
    monkeypatch.setenv("GEMINI_API_KEY", "gem_test")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    provider = AIProvider()
    chunk = [{"circular_ref_no": "PB 10/2026", "chunk_text": "500 km pertama RM1.00/km.", "page_number": 19}]
    calls = []

    def fake_post(url, json=None, timeout=None, **kw):
        calls.append(url)
        res = MagicMock(status_code=200)
        res.json.return_value = {"message": {"content": "**Key Takeaway:** RM1.00 per km for the first 500 km [Source 1]."}}
        return res

    monkeypatch.setattr(requests, "post", fake_post)
    answer, label = provider.generate_chat_response("What is the mileage rate?", chunk)
    assert label == "Ollama (llama3.1)"
    assert "[Source 1]" in answer
    assert calls == ["http://ollama.test:11434/api/chat"]

    def down(url, **kw):
        calls.append(url)
        raise requests.ConnectionError("ollama down")

    calls.clear()
    monkeypatch.setattr(requests, "post", down)
    _answer, label = provider.generate_chat_response("What is the mileage rate?", chunk)
    assert label == OFFLINE_PROVIDER_NAME
    assert all("ollama.test" in url for url in calls)


def test_ollama_fallback_answers_only_after_cloud_providers_fail(monkeypatch):
    """OLLAMA_FALLBACK=1 keeps Gemini/Groq first; Ollama answers only when both fail."""
    monkeypatch.setenv("AI_PRIMARY_PROVIDER", "gemini")
    monkeypatch.setenv("OLLAMA_FALLBACK", "1")
    monkeypatch.setenv("OLLAMA_CHAT_MODEL", "qwen2.5:7b")
    monkeypatch.setenv("OLLAMA_URL", "http://ollama.test:11434")
    monkeypatch.setenv("GEMINI_API_KEY", "gem_test")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    provider = AIProvider()
    monkeypatch.setattr(provider, "_call_gemini", lambda *a, **kw: (None, None))
    monkeypatch.setattr(provider, "_call_groq", lambda *a, **kw: (None, None))
    chunk = [{"circular_ref_no": "PB 10/2026", "chunk_text": "500 km pertama RM1.00/km.", "page_number": 19}]

    def fake_post(url, json=None, timeout=None, **kw):
        assert url == "http://ollama.test:11434/api/chat"
        res = MagicMock(status_code=200)
        res.json.return_value = {"message": {"content": "**Key Takeaway:** RM1.00 per km for the first 500 km [Source 1]."}}
        return res

    monkeypatch.setattr(requests, "post", fake_post)
    _answer, label = provider.generate_chat_response("What is the mileage rate?", chunk)
    assert label == "Ollama (qwen2.5:7b)"

    monkeypatch.setattr(provider, "_call_gemini", lambda *a, **kw: ("Gemini answer with enough length to pass [Source 1].", "gemini-x"))
    _answer, label = provider.generate_chat_response("What is the mileage rate?", chunk)
    assert label == "Google Gemini (gemini-x)"


def test_complete_json_falls_back_from_gemini_429_to_groq_and_keeps_brackets(monkeypatch):
    """complete_json returns parsed JSON untouched by citation rewriting, trying Groq after a Gemini 429."""
    monkeypatch.setenv("GEMINI_API_KEY", "gem_test")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    provider = AIProvider()
    monkeypatch.setattr(provider, "_get_gemini_models", lambda: ["gemini-x"])
    monkeypatch.setattr(provider, "_get_groq_models", lambda: ["groq-y"])
    calls = []

    def fake_post(url, json=None, headers=None, timeout=None, **kw):
        calls.append(url)
        if "generativelanguage" in url:
            return MagicMock(status_code=429, text="quota")
        res = MagicMock(status_code=200)
        res.json.return_value = {"choices": [{"message": {"content": '{"sections": [1, 2], "title": "Borang [1]"}'}}]}
        return res

    monkeypatch.setattr(requests, "post", fake_post)
    assert provider.complete_json("sys", "user") == {"sections": [1, 2], "title": "Borang [1]"}
    assert len(calls) == 2


def test_complete_json_sends_nothing_off_machine_in_internal_mode(monkeypatch):
    """AI_PRIMARY_PROVIDER=ollama keeps form images and text local even when cloud keys are set."""
    monkeypatch.setenv("GEMINI_API_KEY", "gem_test")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    monkeypatch.setenv("AI_PRIMARY_PROVIDER", "ollama")
    provider = AIProvider()
    monkeypatch.setattr(requests, "post", lambda *a, **kw: pytest.fail("no HTTP call expected in internal mode"))
    assert provider.complete_json("sys", "user", images=[b"png"]) is None


def test_complete_json_keeps_gemini_key_out_of_the_url(monkeypatch):
    """The key travels in a header, so a logged request exception never contains it."""
    monkeypatch.setenv("GEMINI_API_KEY", "gem_secret")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("AI_PRIMARY_PROVIDER", raising=False)
    provider = AIProvider()
    monkeypatch.setattr(provider, "_get_gemini_models", lambda: ["gemini-x"])
    seen = []

    def fake_post(url, json=None, headers=None, timeout=None, **kw):
        seen.append((url, headers))
        raise requests.ConnectionError(f"failed to reach {url}")

    monkeypatch.setattr(requests, "post", fake_post)
    assert provider.complete_json("sys", "user") is None
    assert "gem_secret" not in seen[0][0]
    assert seen[0][1] == {"x-goog-api-key": "gem_secret"}


def test_ollama_connect_timeout_is_short(monkeypatch):
    """An unreachable Ollama fails in seconds instead of holding the request for the read timeout."""
    monkeypatch.setenv("OLLAMA_TIMEOUT", "120")
    provider = AIProvider()
    seen = {}

    def fake_post(url, json=None, timeout=None, **kw):
        seen["timeout"] = timeout
        raise requests.ConnectTimeout("down")

    monkeypatch.setattr(requests, "post", fake_post)
    assert provider._call_ollama("sys", "user") is None
    assert seen["timeout"] == (3, 120.0)
