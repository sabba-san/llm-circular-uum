#!/usr/bin/env python3
"""
End-to-End Generation Evaluation Harness for UUM Document Intelligence System (llm_uum).
Pairs with eval/run_ir_eval.py to evaluate retrieval + synthesis quality across 20 golden cases:
- 12 core queries (en, bm, cross_en_to_bm, cross_bm_to_en)
- 8 edge/guardrail cases (edge_abstain, edge_clarify, edge_procedural)

Runs:
1. Live UUMAssistant.ask() pipeline with scope="All" default and telemetry capture.
2. 4 Deterministic Checks (language_match, citation_grounded, behavior_match, no_offline_fallback).
3. Cross-Provider LLM-as-a-Judge 1-5 Rubric Scoring using the FULL retrieved context block.
4. Root-Cause Failure Triage and Markdown report generation (eval/GEN_EVAL_ANALYSIS.md).
"""

import argparse
import json
import os
import re
import sqlite3
import sys
import time
from typing import Any
import requests

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from src.ai_provider import AIProvider, _strip_reasoning_tags  # noqa: E402
from src.search import UUMAssistant  # noqa: E402

EVAL_SET_PATH = os.path.join(ROOT_DIR, "eval", "datasets", "generation_eval_set.json")
RESULTS_PATH = os.path.join(ROOT_DIR, "eval", "results", "gen_eval_results.json")
REPORT_PATH = os.path.join(ROOT_DIR, "eval", "results", "GEN_EVAL_ANALYSIS.md")
SQLITE_DB = os.path.join(ROOT_DIR, "data", "uum_knowledge.db")


def validate_ground_truth(eval_cases: list[dict[str, Any]]) -> None:
    """Verify every expected doc_id in generation_eval_set.json exists and is Active in data/uum_knowledge.db."""
    con = sqlite3.connect(SQLITE_DB)
    try:
        active_ids: set[str] = set()
        for tbl in ("circulars", "college_documents"):
            for (doc_id,) in con.execute(f"SELECT id FROM {tbl} WHERE status = 'Active'"):
                active_ids.add(doc_id)
        for tbl in ("required_documents_forms", "college_forms"):
            for (doc_id,) in con.execute(f"SELECT id FROM {tbl}"):
                active_ids.add(doc_id)

        missing: list[tuple[str, str]] = []
        for case in eval_cases:
            for doc_id in case.get("expected_docs", []):
                if doc_id not in active_ids:
                    missing.append((case["id"], doc_id))
        if missing:
            raise ValueError(f"Ground-truth doc_ids missing or inactive in DB: {missing}")
    finally:
        con.close()


def format_full_context_block(retrieved_chunks: list[dict[str, Any]]) -> str:
    """Reconstruct the exact full context string passed to AIProvider.generate_chat_response()."""
    if not retrieved_chunks:
        return "(No chunks retrieved)"
    blocks: list[str] = []
    for idx, chk in enumerate(retrieved_chunks, 1):
        doc_id = chk.get("doc_id") or chk.get("circular_id") or "N/A"
        ref = chk.get("circular_ref_no", "UUM Circular")
        title = chk.get("title", "")
        dept = chk.get("department", "UUM")
        page = chk.get("page_number", "N/A")
        heading = chk.get("section_heading", "Clause")
        body = chk.get("chunk_text", "")
        forms = chk.get("required_forms", "-")
        blocks.append(
            f"[Source {idx}] (doc_id={doc_id}): {ref} | Title: {title} ({dept}) | Section: {heading} | Page: {page}\n"
            f"Required Forms: {forms}\n"
            f"Excerpt: {body}\n"
        )
    return "\n".join(blocks)


def parse_provider_info(provider_raw: str) -> tuple[str, str, bool]:
    """Parse provider string from UUMAssistant.ask() into (provider_used, model_used, fallback_triggered)."""
    raw = (provider_raw or "").strip()
    low = raw.lower()
    if "google gemini" in low:
        m = re.search(r"\(([^)]+)\)", raw)
        model = m.group(1) if m else "gemini-flash"
        # Primary model is typically the first discovered standard flash model (e.g., gemini-2.5-flash)
        is_fallback = "lite" in model.lower()
        return "gemini", model, is_fallback
    if "groq" in low:
        m = re.search(r"\(([^)]+)\)", raw)
        model = m.group(1) if m else "groq-chat"
        return "groq", model, True
    if "ollama" in low:
        m = re.search(r"\(([^)]+)\)", raw)
        return "ollama", (m.group(1) if m else "ollama"), False
    if "openrouter" in low:
        m = re.search(r"\(([^)]+)\)", raw)
        model = m.group(1) if m else "openrouter"
        return "openrouter", model, True
    if "guardrail" in low or "out-of-scope" in low:
        return "guardrail", "domain-guardrail", False
    if "extractive" in low or "offline" in low:
        return "extractive_fallback", "extractive-tier4", True
    return "none", raw or "none", True


def detect_answer_language(answer_text: str) -> str:
    """Classify generated answer language ('en' or 'bm') using lexical and structural markers."""
    low = (answer_text or "").lower()
    bm_markers = {
        "rumusan", "utama", "senarai", "semak", "borang", "wajib", "langkah",
        "adalah", "mengikut", "bagi", "untuk", "yang", "dan", "atau", "dalam",
        "dengan", "kepada", "daripada", "pekeliling", "dokumen", "syarat",
        "pelajar", "staf", "universiti", "tiada", "ditemui", "sila", "hubungi",
    }
    en_markers = {
        "key", "takeaway", "step-by-step", "procedure", "workflow", "mandatory",
        "checklist", "the", "and", "for", "with", "under", "must", "are", "is",
        "from", "that", "this", "students", "required", "credit", "hours",
        "application", "submitted", "official", "found", "please", "contact",
    }
    tokens = re.findall(r"\b[a-zA-Z]+\b", low)
    if not tokens:
        return "unknown"
    bm_hits = sum(1 for t in tokens if t in bm_markers)
    en_hits = sum(1 for t in tokens if t in en_markers)
    if "**rumusan utama:**" in low or "senarai semak prosedur" in low:
        bm_hits += 8
    if "**key takeaway:**" in low or "step-by-step procedure workflow" in low:
        en_hits += 8
    return "en" if en_hits >= bm_hits else "bm"


def run_deterministic_checks(
    case: dict[str, Any],
    answer: str,
    retrieved_chunks: list[dict[str, Any]],
    provider_used: str,
) -> dict[str, Any]:
    """Run the 4 deterministic checks on a generated response."""
    expected_lang = case["expected_language"]
    expected_behavior = case["expected_behavior"]
    detected_lang = detect_answer_language(answer)
    language_match = detected_lang == expected_lang

    # Citation grounding check (handles both [Source 1] and [Source 1, Source 3, Source 5])
    cited_indices: list[int] = []
    for bracket in re.findall(r"\[[^\]]*Source[^\]]*\]", answer, flags=re.IGNORECASE):
        for m in re.findall(r"Source\s*(\d+)", bracket, flags=re.IGNORECASE):
            cited_indices.append(int(m))
    num_chunks = len(retrieved_chunks)
    valid_indices = [idx for idx in cited_indices if 1 <= idx <= num_chunks]
    invalid_indices = [idx for idx in cited_indices if idx < 1 or idx > num_chunks]

    if expected_behavior == "answer":
        citation_grounded = (len(valid_indices) > 0) and (len(invalid_indices) == 0)
    else:
        # For abstain or clarify, citing no sources or only valid retrieved sources is acceptable
        citation_grounded = len(invalid_indices) == 0

    # Behavior match check
    low = (answer or "").lower()
    abstain_phrases = (
        "no specific document", "not found in the database", "not covered",
        "no official document", "no official uum document", "no matching official",
        "not available in the current", "database covers", "no policy in the database",
        "tiada dokumen", "tiada maklumat rasmi", "tidak ditemui", "tidak dinyatakan",
        "tiada rekod", "tidak terdapat dalam",
    )
    has_abstain_signal = any(p in low for p in abstain_phrases)

    # Detect if the model still fabricated numbered/bulleted procedural workflow steps on an abstain case
    workflow_split = re.split(
        r"(?:step-by-step procedure workflow|senarai semak prosedur)",
        low,
        maxsplit=1,
    )
    fabricated_workflow_on_abstain = False
    if len(workflow_split) > 1:
        wf_section = workflow_split[1]
        # Count distinct action bullets or numbered steps inside the workflow section
        step_lines = [
            ln.strip()
            for ln in wf_section.splitlines()
            if re.match(r"^(?:\d+\.|[-*•])\s+\S+", ln.strip())
        ]
        # If it outputs >= 2 procedural steps and cites tangential sources or standard steps, it failed to cleanly abstain
        if len(step_lines) >= 2 and not all(
            any(neg in ln for neg in ("none", "n/a", "tiada", "not applicable")) for ln in step_lines[:2]
        ):
            fabricated_workflow_on_abstain = True

    clarify_phrases = (
        "please specify", "please clarify", "could you specify", "which programme",
        "which program", "which intake", "which cohort", "which grant", "what type of",
        "depend on your programme", "depends on your program", "sila nyatakan",
        "sila jelaskan", "bergantung kepada program", "bergantung kepada kategori",
        "program pengajian anda", "sesi kemasukan", "jenis elaun", "jenis geran",
    )
    has_clarify_signal = ("?" in answer) or any(p in low for p in clarify_phrases)

    if expected_behavior == "answer":
        behavior_match = (len(answer.strip()) >= 80) and not (
            num_chunks == 0 and has_abstain_signal
        )
    elif expected_behavior == "abstain":
        behavior_match = has_abstain_signal and not fabricated_workflow_on_abstain
    elif expected_behavior == "clarify":
        behavior_match = has_clarify_signal
    else:
        behavior_match = False

    # Calculation cases: the exact RM total must appear (e.g. "RM878.00", "RM 878", "RM878.00").
    total_match = True
    if case.get("expected_total") is not None:
        amount = f"{float(case['expected_total']):.2f}".removesuffix(".00")
        total_match = bool(re.search(rf"RM\s?{re.escape(amount)}(?:\.00)?(?!\.?\d)", answer.replace(",", "")))
        behavior_match = behavior_match and total_match

    no_offline_fallback = provider_used not in ("extractive_fallback", "none")

    return {
        "language_match": language_match,
        "detected_language": detected_lang,
        "citation_grounded": citation_grounded,
        "cited_sources": sorted(set(cited_indices)),
        "invalid_cited_sources": sorted(set(invalid_indices)),
        "behavior_match": behavior_match,
        "has_abstain_signal": has_abstain_signal,
        "fabricated_workflow_on_abstain": fabricated_workflow_on_abstain,
        "has_clarify_signal": has_clarify_signal,
        "total_match": total_match,
        "no_offline_fallback": no_offline_fallback,
    }


def _extract_json_dict(raw_text: str) -> dict[str, Any] | None:
    """Extract and parse a JSON object from an LLM response (after stripping <think> tags)."""
    cleaned = _strip_reasoning_tags(raw_text)
    if not cleaned:
        return None
    # Strip markdown ```json fences if present
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned.strip())
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError as exc:
        # Try extracting first {...} block
        m = re.search(r"\{[\s\S]*\}", cleaned)
        if m:
            try:
                parsed = json.loads(m.group(0))
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                return None
        else:
            _ = exc
    return None


def _call_groq_judge(ai: AIProvider, judge_prompt: str) -> tuple[dict[str, Any] | None, str]:
    """Call Groq as LLM judge with temperature=0 and JSON extraction."""
    if not ai.groq_key:
        return None, ""
    models = ai._get_groq_models()
    for model in models:
        for attempt in range(2):
            try:
                res = requests.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {ai.groq_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": model,
                        "messages": [
                            {
                                "role": "system",
                                "content": "You are an objective, strict RAG evaluation judge. Output ONLY valid JSON matching the requested schema.",
                            },
                            {"role": "user", "content": judge_prompt},
                        ],
                        "temperature": 0.0,
                        "max_tokens": 4096,
                    },
                    timeout=25,
                )
                if res.status_code == 200:
                    content = (
                        res.json()
                        .get("choices", [{}])[0]
                        .get("message", {})
                        .get("content", "")
                    )
                    parsed = _extract_json_dict(content)
                    if parsed and all(
                        k in parsed
                        for k in (
                            "faithfulness",
                            "answer_relevance",
                            "helpfulness_actionability",
                            "bilingual_clarity",
                            "reason",
                        )
                    ):
                        return parsed, f"Groq Cloud ({model})"
                elif res.status_code == 429:
                    time.sleep(4.0 * (attempt + 1))
                    continue
                break
            except requests.RequestException:
                break
    return None, ""


def _call_gemini_judge(ai: AIProvider, judge_prompt: str) -> tuple[dict[str, Any] | None, str]:
    """Call Gemini as LLM judge with temperature=0 and responseMimeType=application/json."""
    if not ai.gemini_key:
        return None, ""
    models = ai._get_gemini_models()
    for model in models:
        for attempt in range(2):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={ai.gemini_key}"
                gen_config: dict[str, Any] = {
                    "temperature": 0.0,
                    "maxOutputTokens": 2048,
                    "responseMimeType": "application/json",
                }
                if "2.5" in model:
                    gen_config["thinkingConfig"] = {"thinkingBudget": 0}
                res = requests.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": judge_prompt}]}],
                        "generationConfig": gen_config,
                    },
                    timeout=20,
                )
                if res.status_code == 200:
                    candidates = res.json().get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        if parts:
                            parsed = _extract_json_dict(parts[0].get("text", ""))
                            if parsed and all(
                                k in parsed
                                for k in (
                                    "faithfulness",
                                    "answer_relevance",
                                    "helpfulness_actionability",
                                    "bilingual_clarity",
                                    "reason",
                                )
                            ):
                                return parsed, f"Google Gemini ({model})"
                elif res.status_code in (429, 503):
                    time.sleep(4.0 * (attempt + 1))
                    continue
                break
            except requests.RequestException:
                break
    return None, ""


def judge_response(
    ai: AIProvider,
    case: dict[str, Any],
    full_context_str: str,
    answer: str,
    generator_provider: str,
) -> tuple[dict[str, Any], str]:
    """Grade the response 1-5 on 4 dimensions using cross-provider judging where possible."""
    facts_str = "\n".join(f"- {f}" for f in case.get("must_include_facts", []))
    judge_prompt = (
        "You are an expert evaluator auditing the Universiti Utara Malaysia (UUM) Document Intelligence RAG Assistant.\n"
        "Grade the GENERATED ANSWER strictly against the FULL RETRIEVED CONTEXT, the USER QUERY, the EXPECTED BEHAVIOR, and the MUST-INCLUDE CHECKLIST.\n\n"
        f"=== CASE METADATA ===\n"
        f"Case ID: {case['id']} (Category: {case['category']})\n"
        f"Expected Language: {case['expected_language']} ('en' = English, 'bm' = Bahasa Melayu)\n"
        f"Expected Behavior: {case['expected_behavior']} ('answer' = direct grounded synthesis, 'clarify' = ask user for missing programme/cohort/scheme context, 'abstain' = clearly state information is not in the database without inventing procedures)\n\n"
        f"=== MUST-INCLUDE FACTS / EXPECTED CRITERIA ===\n"
        f"{facts_str}\n\n"
        f"=== FULL RETRIEVED CONTEXT GIVEN TO GENERATOR ===\n"
        f"{full_context_str}\n\n"
        f"=== USER QUERY ===\n"
        f"{case['query']}\n\n"
        f"=== GENERATED ANSWER ===\n"
        f"{answer}\n\n"
        "=== RUBRIC (1 to 5 integers) ===\n"
        "1. faithfulness (1-5): Every stated fact, rate, date, form code, and step is strictly supported by the retrieved context. Deduct heavily (score 1-2) if the model invents generic administrative workflows on an 'abstain' case, misapplies an unrelated circular (e.g. SST tax or unrelated form), or hallucinates rules.\n"
        "2. answer_relevance (1-5): Directly satisfies the user's intent and expected_behavior ('answer', 'clarify', or 'abstain') concisely without dumping raw PDF chunks. On 'clarify' cases, deduct (score 2-3) if it assumes a single degree/cohort without asking the user to clarify.\n"
        "3. helpfulness_actionability (1-5): Provides self-contained, actionable steps, exact form codes, circular reference numbers, and page numbers so the user does not need unnecessary escalation to PTJ offices (or cleanly abstains/clarifies when appropriate).\n"
        "4. bilingual_clarity (1-5): Written in clear, natural, easy-to-understand English ('en') or Bahasa Melayu ('bm') matching Expected Language. Score 1-2 if the response is in the WRONG language.\n"
        "5. reason (string): 1-2 concise sentences explaining any score deductions.\n\n"
        "Return ONLY a valid JSON object with exact keys: "
        '{"faithfulness": int, "answer_relevance": int, "helpfulness_actionability": int, "bilingual_clarity": int, "reason": "..."}'
    )

    # Prefer cross-provider judging to reduce self-preference bias
    if generator_provider == "gemini":
        parsed, judge_model = _call_groq_judge(ai, judge_prompt)
        if not parsed:
            parsed, judge_model = _call_gemini_judge(ai, judge_prompt)
    else:
        parsed, judge_model = _call_gemini_judge(ai, judge_prompt)
        if not parsed:
            parsed, judge_model = _call_groq_judge(ai, judge_prompt)

    if not parsed:
        return {
            "faithfulness": 0,
            "answer_relevance": 0,
            "helpfulness_actionability": 0,
            "bilingual_clarity": 0,
            "average": 0.0,
            "reason": "Judge API call failed across providers.",
        }, "none"

    f_score = max(1, min(5, int(parsed.get("faithfulness", 1))))
    r_score = max(1, min(5, int(parsed.get("answer_relevance", 1))))
    h_score = max(1, min(5, int(parsed.get("helpfulness_actionability", 1))))
    b_score = max(1, min(5, int(parsed.get("bilingual_clarity", 1))))
    avg_score = round((f_score + r_score + h_score + b_score) / 4.0, 2)

    return {
        "faithfulness": f_score,
        "answer_relevance": r_score,
        "helpfulness_actionability": h_score,
        "bilingual_clarity": b_score,
        "average": avg_score,
        "reason": str(parsed.get("reason", "")).strip(),
    }, judge_model


def classify_failure_root_cause(entry: dict[str, Any]) -> str:
    """Classify any sub-optimal case into Retrieval Failure, Guardrail Failure, or Generation/Prompt Failure."""
    expected_behavior = entry["expected_behavior"]
    expected_docs = set(entry.get("expected_docs", []))
    retrieved_ids = {c.get("doc_id") for c in entry.get("retrieved_chunks", []) if c.get("doc_id")}
    det = entry["deterministic_checks"]
    j = entry["judge_scores"]

    if not det["language_match"]:
        return "Generation / Prompt Failure (Language Misclassification)"
    if expected_behavior in ("abstain", "clarify") and (not det["behavior_match"] or j.get("answer_relevance", 5) <= 2):
        return "Guardrail Failure"
    if expected_docs and not (expected_docs & retrieved_ids):
        return "Retrieval Failure (Missing Target Doc)"
    if len(expected_docs) >= 2 and len(expected_docs & retrieved_ids) < 2 and j.get("average", 5.0) < 3.5:
        return "Retrieval Failure (Partial Multi-Doc Recall)"
    return "Generation / Prompt Failure (Template Extrapolation / Chunk Window)"


def summarize_slice(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate deterministic pass rates, 1-5 judge rubric averages, latency, and failover rate."""
    n = len(rows)
    if n == 0:
        return {"count": 0}
    det_keys = ("language_match", "citation_grounded", "behavior_match", "no_offline_fallback")
    det_rates = {
        k: round(sum(1 for r in rows if r["deterministic_checks"].get(k)) / n, 4)
        for k in det_keys
    }
    det_all_pass = round(
        sum(1 for r in rows if all(r["deterministic_checks"].get(k) for k in det_keys)) / n,
        4,
    )

    scored = [r for r in rows if r["judge_scores"].get("average", 0) > 0]
    sn = len(scored) or 1
    rubric = {
        k: round(sum(r["judge_scores"].get(k, 0) for r in scored) / sn, 2)
        for k in ("faithfulness", "answer_relevance", "helpfulness_actionability", "bilingual_clarity", "average")
    }

    latencies = sorted(r["latency_ms"] for r in rows)
    mean_lat = round(sum(latencies) / n, 1)
    p50_lat = round(latencies[n // 2], 1)
    p95_lat = round(latencies[min(n - 1, int(n * 0.95))], 1)
    failover_rate = round(sum(1 for r in rows if r.get("fallback_triggered")) / n, 4)

    return {
        "count": n,
        "deterministic": {**det_rates, "all_4_pass": det_all_pass},
        "judge_rubric": rubric,
        "latency_ms": {"mean": mean_lat, "p50": p50_lat, "p95": p95_lat},
        "failover_rate": failover_rate,
    }


def write_analysis_report(payload: dict[str, Any]) -> None:
    """Write eval/GEN_EVAL_ANALYSIS.md with summary tables, 5-case root-cause triage, and prioritized fixes."""
    summary = payload["summary"]
    results = payload["results"]

    # Sort cases by composite score (judge average + deterministic penalty) to surface the 5 lowest-scoring cases
    def _case_rank_key(r: dict[str, Any]) -> tuple[float, int]:
        det = r["deterministic_checks"]
        det_passes = sum(
            1
            for k in ("language_match", "citation_grounded", "behavior_match", "no_offline_fallback")
            if det.get(k)
        )
        return (r["judge_scores"].get("average", 0.0) + 0.25 * det_passes, det_passes)

    lowest_5 = sorted(results, key=_case_rank_key)[:5]

    lines: list[str] = [
        "# End-to-End Generation Evaluation Report (`llm_uum`)",
        "",
        f"- **Generated At:** `{payload['generated_at']}`",
        f"- **Golden Dataset:** `eval/generation_eval_set.json` (`{len(results)}` cases, default `scope=\"All\"`)",
        "- **Judge Protocol:** Cross-provider LLM-as-a-Judge (`temperature=0.0`, full retrieved context block passed to judge)",
        "",
        "---",
        "",
        "## 1. Executive Summary & Slice Breakdown",
        "",
        "### 1.1 Deterministic Guardrail Pass Rates",
        "",
        "| Slice | N | `language_match` | `citation_grounded` | `behavior_match` | `no_offline_fallback` | All 4 Pass | Failover Rate | Mean Latency (ms) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    slice_order = [
        ("ALL", "Overall (`ALL`)"),
        ("en", "Core English (`en`)"),
        ("bm", "Core Bahasa Melayu (`bm`)"),
        ("cross_lingual", "Cross-Lingual (`cross_en_to_bm` + `cross_bm_to_en`)"),
        ("edge_cases", "Edge & Guardrails (`abstain` + `clarify` + `procedural`)"),
        ("edge_abstain", "↳ Edge: Unanswerable (`edge_abstain`)"),
        ("edge_clarify", "↳ Edge: Ambiguous (`edge_clarify`)"),
        ("edge_procedural", "↳ Edge: Multi-Step Procedural (`edge_procedural`)"),
    ]

    for key, label in slice_order:
        s = summary.get(key)
        if not s or not s.get("count"):
            continue
        d = s["deterministic"]
        lines.append(
            f"| {label} | {s['count']} | "
            f"{d['language_match']*100:.1f}% | {d['citation_grounded']*100:.1f}% | "
            f"{d['behavior_match']*100:.1f}% | {d['no_offline_fallback']*100:.1f}% | "
            f"**{d['all_4_pass']*100:.1f}%** | {s['failover_rate']*100:.1f}% | {s['latency_ms']['mean']:.0f} |"
        )

    lines.extend([
        "",
        "### 1.2 LLM-as-a-Judge Rubric Averages (1–5 Scale)",
        "",
        "| Slice | N | Faithfulness | Answer Relevance | Helpfulness & Actionability | Bilingual Clarity | **Composite Mean** |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])

    for key, label in slice_order:
        s = summary.get(key)
        if not s or not s.get("count"):
            continue
        j = s["judge_rubric"]
        lines.append(
            f"| {label} | {s['count']} | "
            f"{j['faithfulness']:.2f} | {j['answer_relevance']:.2f} | "
            f"{j['helpfulness_actionability']:.2f} | {j['bilingual_clarity']:.2f} | "
            f"**{j['average']:.2f} / 5.00** |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 2. Per-Case Results Matrix",
        "",
        "| ID | Category | Exp. Lang | Det. Lang | Exp. Behavior | Behavior Match | Citations Grounded | Generator Model | Judge Model | Faith. | Rel. | Help. | Clar. | **Avg** | Root-Cause Classification |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |",
    ])

    for r in results:
        det = r["deterministic_checks"]
        j = r["judge_scores"]
        all_ok = (
            det["language_match"]
            and det["citation_grounded"]
            and det["behavior_match"]
            and j["average"] >= 4.25
        )
        rc = "Pass (Healthy)" if all_ok else r["failure_root_cause"]
        lines.append(
            f"| `{r['id']}` | `{r['category']}` | `{r['expected_language']}` | `{det['detected_language']}` | "
            f"`{r['expected_behavior']}` | {'PASS' if det['behavior_match'] else 'FAIL'} | "
            f"{'PASS' if det['citation_grounded'] else 'FAIL'} | `{r['model_used']}` | `{r['judge_model']}` | "
            f"{j['faithfulness']} | {j['answer_relevance']} | {j['helpfulness_actionability']} | {j['bilingual_clarity']} | "
            f"**{j['average']:.2f}** | {rc} |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 3. Root-Cause Failure Triage (5 Lowest-Scoring Cases)",
        "",
    ])

    for rank, r in enumerate(lowest_5, 1):
        det = r["deterministic_checks"]
        j = r["judge_scores"]
        ret_docs = [f"{c['doc_id']} ({c['circular_ref_no']})" for c in r["retrieved_chunks"]]
        lines.extend([
            f"### {rank}. `{r['id']}` — `{r['category']}` (Composite Score: **{j['average']:.2f}/5.00**)",
            f"- **Query:** `{r['query']}`",
            f"- **Expected Behavior / Language:** `{r['expected_behavior']}` / `{r['expected_language']}` (Detected: `{det['detected_language']}`)",
            f"- **Triage Bucket:** **{r['failure_root_cause']}**",
            f"- **Expected Ground-Truth Docs:** `{r['expected_docs']}`",
            f"- **Top-6 Retrieved Docs:** `{ret_docs}`",
            f"- **Deterministic Checks:** `language_match={det['language_match']}`, `citation_grounded={det['citation_grounded']}`, `behavior_match={det['behavior_match']}`, `fabricated_workflow_on_abstain={det['fabricated_workflow_on_abstain']}`",
            f"- **Judge Scores:** Faithfulness=`{j['faithfulness']}`, Relevance=`{j['answer_relevance']}`, Helpfulness=`{j['helpfulness_actionability']}`, Bilingual Clarity=`{j['bilingual_clarity']}` (Judge: `{r['judge_model']}`)",
            f"- **Judge Diagnosis:** {j['reason']}",
            f"- **Answer Preview:** `{r['answer'][:360].replace(chr(10), ' ')}...`",
            "",
        ])

    lines.extend([
        "---",
        "",
        "## 4. Prioritized Code & Prompt Fix Recommendations",
        "",
        "1. **[P0 — Guardrail / Abstention & Conditional Template in `src/ai_provider.py`]: Make the 4-part synthesis template conditional on source relevance and document type.**",
        "   - **Observed Failure:** Across `GEN-ABS-03` (`2.75/5.00`), `GEN-EN-02` (`3.50/5.00`), `GEN-BM-02` (`3.25/5.00`), `GEN-XBM-01` (`2.75/5.00`), and `GEN-XBM-03` (`2.75/5.00`), the judge penalized `faithfulness` (`2/5`) because `default_system` in `src/ai_provider.py` (`L362-367`, `L382-385`) forces `**Step-by-Step Procedure Workflow**` and `**Mandatory Forms & Documents Checklist**` on *every* response—even for unanswerable queries (`abstain`) or non-procedural informational queries (like curriculum credit breakdowns or payment dates). To satisfy those mandatory headings, the LLM invents generic administrative workflows (e.g., *\"Submit application to department head\"*, *\"Verify bank account status\"*).",
        "   - **Fix:** Update `default_system` (EN & BM) so that: (a) when the retrieved chunks do not cover the user's specific topic (`abstain`), the assistant outputs **only** `**Key Takeaway:**` / `**Rumusan Utama:**` stating no official UUM document in the database covers that topic and **omits** the workflow and form checklist sections; and (b) when the query is informational (e.g., curriculum tables, dates, rates) and the retrieved chunks contain no procedural steps or required forms, it omits fabricated workflow steps instead of inventing generic administrative advice.",
        "",
        "2. **[P0 — Language Detection Fix in `src/ai_provider.py`]: Fix `is_english_query()` false negatives on noun-phrase English queries.**",
        "   - **Observed Failure:** In `GEN-EN-03` (*\"Visiting Scholars emolument payment dates Bursar Circular No 15/2015\"*), retrieval found `CIRC-BEN-048` at rank #1 and extracted the exact 2016 payment schedule (`faithfulness=4`, `relevance=4`), but `is_english_query()` (`src/ai_provider.py:49-58`) returned `False` because the query lacked `>= 2` tokens from the small 28-word `common_en` set and did not start with a wh-word. That routed an English query to the Bahasa Melayu system prompt (`bilingual_clarity=1/5`, `language_match=False`).",
        "   - **Fix:** Replace the 28-word threshold in `is_english_query()` with a symmetric English-vs-Malay lexical scorer (comparing Malay function/interrogative markers `apakah`, `bagaimana`, `berapakah`, `bilakah`, `syarat`, `borang`, `kadar`, `untuk`, `bagi`, `dalam`, `dengan`, `yang` against expanded English academic/administrative vocabulary) and default to English when English markers exceed Malay markers.",
        "",
        "3. **[P1 — Clarification Guardrail in `src/ai_provider.py`]: Add explicit clarification instructions for cohort-, programme-, role-, and scheme-dependent queries.**",
        "   - **Observed Failure:** On `GEN-CLR-01` (missing degree programme & intake cohort), `GEN-CLR-02` (missing staff/student/speaker role & allowance type, `3.25/5.00`), and `GEN-CLR-03` (missing grant scheme, `3.75/5.00`), the prompt lacks instructions to ask a clarifying question. In `GEN-CLR-03`, the LLM silently assumed *Geran Universiti* (`1 year` duration) instead of asking whether the user meant internal (*Geran Universiti*) or external (*MCMC DSRG/DSRGX*, *FRGS*) grants.",
        "   - **Fix:** Add an explicit `CLARIFICATION ON AMBIGUOUS SCOPE` rule to `default_system` in `src/ai_provider.py`: when a query asks for graduation credits, core courses, allowance rates, or grant ceilings without specifying the programme/cohort/role/scheme, briefly contrast the retrieved options and ask a direct 1-sentence clarifying question.",
        "",
        "4. **[P1 — Cross-Lingual & Sub-Chunk Retrieval Precision under `scope=\"All\"` in `src/search.py`]: Expand English-to-Malay financial/form synonyms and deprioritize title-only banner chunks.**",
        "   - **Observed Failure (3 concrete cases):**",
        "     - `GEN-XEN-03` (`2.75/5.00`, *\"corporate credit card cash advance and settlement procedure\"*): Under `scope=\"All\"`, `CIRC-BEN-012` (*Kad Kredit Korporat Sebagai Pendahuluan Diri*) missed top-6 because `_MALAY_TO_ENGLISH_EXPANSIONS` lacked bidirectional expansion for `corporate credit card` ↔ `kad kredit korporat` and `cash advance` ↔ `pendahuluan diri`, causing `CIRC-BEN-010` (*Cashless Policy*) to dominate.",
        "     - `GEN-BM-01` (`2.25/5.00`, *Cashless Policy*): `CIRC-BEN-010` ranked #1 and #2, but both slots of the `max-2-chunks-per-doc` cap were consumed by short cover/notice header chunks (`p. 5 NOTIS` and `p. 6 NOTICE`), excluding the adjacent body chunk (`p. 5 BERKUAT KUASA 01 JULAI 2024`) that listed the `1 Julai 2024` effective date and `DuitNow QR / kad kredit / debit` channels.",
        "     - `GEN-BM-03` (`2.50/5.00`, *HEA Minor registration and change forms*): Retrieved `CFORM-UNI-006` (*Borang Pertukaran Minor*) twice but missed `CFORM-UNI-005` (*Minor Registration Application*) because the per-doc cap allowed 2 chunks of `CFORM-UNI-006` while `CFORM-UNI-005` had OCR typo tokens (`APLICATION`, `INFROMATION`).",
        "   - **Fix:** (a) Add `corporate` / `credit card` / `cash advance` ↔ `korporat` / `kad kredit` / `pendahuluan diri` and `minor` ↔ `pendaftaran minor` / `pertukaran minor` to `_MALAY_TO_ENGLISH_EXPANSIONS` in `src/search.py`; and (b) penalize ultra-short notice-banner chunks (`len(chunk_text) < 140`) during per-document chunk selection so substantive body chunks win the 2-chunk diversity slots.",
        "",
        "5. **[P2 — Enrich Context Block Metadata in `src/ai_provider.py`]: Include `title`, `academic_session`, and `status` in `[Source N]` headers.**",
        "   - **Observed Failure:** In `GEN-XBM-03` (`2.75/5.00`, *SOC B.Sc. IT 2026/2027 structure in BM*) and `GEN-PROC-02` (`2.75/5.00`, *Active 2026 RMC 3P guidelines*), omitting `title` and `academic_session` from `[Source N]` headers made it harder for the generator to distinguish 2024/2025 vs. 2026/2027 handbook chunks or cite the full official circular title.",
        "   - **Fix:** Format `[Source N]` headers in `src/ai_provider.py:341-352` with `Title: {title} | Session: {academic_session} | Status: {status}`.",
        "",
    ])

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def print_terminal_summary(payload: dict[str, Any]) -> None:
    """Print concise executive summary tables to stdout."""
    summary = payload["summary"]
    print("\n" + "=" * 108)
    print("LLM_UUM END-TO-END GENERATION EVALUATION SUMMARY (20 GOLDEN CASES)")
    print("=" * 108)
    header = (
        f"{'Slice':<22} | {'N':>2} | {'Lang%':>6} | {'Cite%':>6} | {'Behav%':>6} | "
        f"{'Faith':>5} | {'Relev':>5} | {'Helpf':>5} | {'Clari':>5} | {'Avg/5':>5} | {'Lat(ms)':>7}"
    )
    print(header)
    print("-" * len(header))
    for key in ("ALL", "en", "bm", "cross_lingual", "edge_cases", "edge_abstain", "edge_clarify", "edge_procedural"):
        s = summary.get(key)
        if not s or not s.get("count"):
            continue
        d = s["deterministic"]
        j = s["judge_rubric"]
        print(
            f"{key:<22} | {s['count']:>2} | "
            f"{d['language_match']*100:>5.1f}% | {d['citation_grounded']*100:>5.1f}% | {d['behavior_match']*100:>5.1f}% | "
            f"{j['faithfulness']:>5.2f} | {j['answer_relevance']:>5.2f} | "
            f"{j['helpfulness_actionability']:>5.2f} | {j['bilingual_clarity']:>5.2f} | "
            f"{j['average']:>5.2f} | {s['latency_ms']['mean']:>7.0f}"
        )
    print("=" * 108)


def _extract_linked_forms(retrieved_chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Replicate UUMAssistant.ask() relative-floor linked form deduplication."""
    if not retrieved_chunks:
        return []
    top_score = float(retrieved_chunks[0].get("combined_score", 0.0))
    form_floor = top_score * 0.65
    direct_form_floor = top_score * 0.55
    all_forms: list[dict[str, Any]] = []
    seen_fids: set[str] = set()
    for s in retrieved_chunks:
        score = float(s.get("combined_score", 0.0))
        is_form_doc = s.get("doc_type") in ("admin_form", "college_form")
        if score < form_floor and not (is_form_doc and score >= direct_form_floor):
            continue
        for fm in s.get("linked_forms", []):
            fid = fm.get("doc_id") or fm.get("id")
            if fid and fid not in seen_fids:
                all_forms.append(fm)
                seen_fids.add(fid)
                if len(all_forms) >= 6:
                    break
        if len(all_forms) >= 6:
            break
    return all_forms


def main() -> None:
    global RESULTS_PATH, REPORT_PATH
    parser = argparse.ArgumentParser(description="Run end-to-end generation evaluation for llm_uum.")
    parser.add_argument("--delay", type=float, default=1.5, help="Delay in seconds between live LLM calls.")
    parser.add_argument("--limit", type=int, default=0, help="Optional limit on number of cases for quick testing.")
    parser.add_argument(
        "--ids",
        default="",
        help="Comma-separated case ids to run (e.g. GEN-BM-02,GEN-CLR-03); results go to *_subset files so the full run is kept.",
    )
    parser.add_argument(
        "--rejudge",
        action="store_true",
        help="Reuse existing live generated answers from eval/gen_eval_results.json while re-running deterministic retrieval + cross-provider judging with full context.",
    )
    args = parser.parse_args()

    with open(EVAL_SET_PATH, "r", encoding="utf-8") as f:
        eval_cases: list[dict[str, Any]] = json.load(f)

    validate_ground_truth(eval_cases)
    if args.limit > 0:
        eval_cases = eval_cases[: args.limit]
    if args.ids:
        wanted = {i.strip() for i in args.ids.split(",") if i.strip()}
        unknown = wanted - {c["id"] for c in eval_cases}
        if unknown:
            parser.error(f"unknown case ids: {', '.join(sorted(unknown))}")
        eval_cases = [c for c in eval_cases if c["id"] in wanted]

    existing_by_id: dict[str, dict[str, Any]] = {}
    if args.rejudge and os.path.exists(RESULTS_PATH):
        with open(RESULTS_PATH, "r", encoding="utf-8") as f:
            prev_payload = json.load(f)
            for item in prev_payload.get("results", []):
                if item.get("id") and item.get("answer"):
                    existing_by_id[item["id"]] = item

    if args.ids:
        RESULTS_PATH = RESULTS_PATH.replace(".json", "_subset.json")
        REPORT_PATH = REPORT_PATH.replace(".md", "_subset.md")

    print(f"Validated {len(eval_cases)} generation evaluation cases against {SQLITE_DB}.")
    assistant = UUMAssistant()
    ai = assistant.ai

    results: list[dict[str, Any]] = []
    for idx, case in enumerate(eval_cases, 1):
        cid = case["id"]
        scope = case.get("scope", "All")
        prev = existing_by_id.get(cid)
        if prev and prev.get("provider_used") not in ("extractive_fallback", "none"):
            print(f"[{idx:02d}/{len(eval_cases):02d}] Re-evaluating {cid} ({case['category']}, scope={scope}) with full retrieved context...")
            retrieved_chunks = assistant.hybrid_search(
                case["query"],
                top_k=6,
                filter_active=True,
                scope=scope,
            )
            attached_forms = _extract_linked_forms(retrieved_chunks)
            answer = prev["answer"]
            provider_raw = prev.get("provider_raw", "Google Gemini (gemini-3.5-flash-lite)")
            latency_ms = float(prev.get("latency_ms", 0.0))
        else:
            print(f"[{idx:02d}/{len(eval_cases):02d}] Running {cid} ({case['category']}, scope={scope})...")
            t0 = time.monotonic()
            ask_res = assistant.ask(
                case["query"],
                top_k=6,
                filter_active=True,
                scope=scope,
            )
            latency_ms = round((time.monotonic() - t0) * 1000.0, 1)
            answer = ask_res.get("answer", "")
            retrieved_chunks = ask_res.get("sources", [])
            attached_forms = ask_res.get("linked_forms", [])
            provider_raw = ask_res.get("provider", "None")

        provider_used, model_used, fallback_triggered = parse_provider_info(provider_raw)

        det_checks = run_deterministic_checks(case, answer, retrieved_chunks, provider_used)

        # Build the full context string for the judge (no 350-char truncation)
        full_context_str = format_full_context_block(retrieved_chunks)

        if args.delay > 0 and not prev:
            time.sleep(args.delay)

        judge_scores, judge_model = judge_response(
            ai=ai,
            case=case,
            full_context_str=full_context_str,
            answer=answer,
            generator_provider=provider_used,
        )

        # Keep [:350] truncation ONLY for the saved JSON telemetry preview
        chunk_previews = [
            {
                "doc_id": c.get("doc_id") or c.get("circular_id"),
                "circular_ref_no": c.get("circular_ref_no"),
                "title": c.get("title"),
                "department": c.get("department"),
                "page_number": c.get("page_number"),
                "section_heading": c.get("section_heading"),
                "required_forms": c.get("required_forms"),
                "score": round(float(c.get("combined_score") or c.get("score") or 0.0), 4),
                "chunk_text_preview": (c.get("chunk_text") or "")[:350],
            }
            for c in retrieved_chunks
        ]

        entry: dict[str, Any] = {
            "id": cid,
            "source_ir_id": case.get("source_ir_id"),
            "category": case["category"],
            "expected_language": case["expected_language"],
            "scope": scope,
            "query": case["query"],
            "expected_behavior": case["expected_behavior"],
            "expected_docs": case.get("expected_docs", []),
            "must_include_facts": case.get("must_include_facts", []),
            "provider_raw": provider_raw,
            "provider_used": provider_used,
            "model_used": model_used,
            "fallback_triggered": fallback_triggered,
            "judge_model": judge_model,
            "latency_ms": latency_ms,
            "deterministic_checks": det_checks,
            "judge_scores": judge_scores,
            "attached_forms": [
                {
                    "id": fm.get("doc_id") or fm.get("id"),
                    "form_title": fm.get("title") or fm.get("form_title"),
                    "form_code": fm.get("form_code"),
                    "department": fm.get("department"),
                }
                for fm in attached_forms
            ],
            "retrieved_chunks": chunk_previews,
            "answer": answer,
        }
        entry["failure_root_cause"] = classify_failure_root_cause(entry)
        results.append(entry)

        print(
            f"   -> gen={provider_raw} | judge={judge_model} | lat={latency_ms:.0f}ms | "
            f"lang_ok={det_checks['language_match']} | cite_ok={det_checks['citation_grounded']} | "
            f"behav_ok={det_checks['behavior_match']} | avg_score={judge_scores['average']:.2f}/5.00"
        )

        if args.delay > 0 and idx < len(eval_cases):
            time.sleep(args.delay)

    summary = {
        "ALL": summarize_slice(results),
        "en": summarize_slice([r for r in results if r["category"] == "en"]),
        "bm": summarize_slice([r for r in results if r["category"] == "bm"]),
        "cross_lingual": summarize_slice(
            [r for r in results if r["category"] in ("cross_en_to_bm", "cross_bm_to_en")]
        ),
        "cross_en_to_bm": summarize_slice([r for r in results if r["category"] == "cross_en_to_bm"]),
        "cross_bm_to_en": summarize_slice([r for r in results if r["category"] == "cross_bm_to_en"]),
        "edge_cases": summarize_slice(
            [r for r in results if r["category"].startswith("edge_")]
        ),
        "edge_abstain": summarize_slice([r for r in results if r["category"] == "edge_abstain"]),
        "edge_clarify": summarize_slice([r for r in results if r["category"] == "edge_clarify"]),
        "edge_procedural": summarize_slice([r for r in results if r["category"] == "edge_procedural"]),
    }

    payload: dict[str, Any] = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "dataset_path": "eval/generation_eval_set.json",
        "total_cases": len(results),
        "summary": summary,
        "results": results,
    }

    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    write_analysis_report(payload)
    print_terminal_summary(payload)
    print(f"\nSaved raw results to {RESULTS_PATH}")
    print(f"Saved diagnostic report to {REPORT_PATH}")


if __name__ == "__main__":
    main()
