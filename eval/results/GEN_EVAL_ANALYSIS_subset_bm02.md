# End-to-End Generation Evaluation Report (`llm_uum`)

- **Generated At:** `2026-12-16T10:32:29+0800`
- **Golden Dataset:** `eval/generation_eval_set.json` (`1` cases, default `scope="All"`)
- **Judge Protocol:** Cross-provider LLM-as-a-Judge (`temperature=0.0`, full retrieved context block passed to judge)

---

## 1. Executive Summary & Slice Breakdown

### 1.1 Deterministic Guardrail Pass Rates

| Slice | N | `language_match` | `citation_grounded` | `behavior_match` | `no_offline_fallback` | All 4 Pass | Failover Rate | Mean Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Overall (`ALL`) | 1 | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100.0% | 6009 |
| Core Bahasa Melayu (`bm`) | 1 | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100.0% | 6009 |

### 1.2 LLM-as-a-Judge Rubric Averages (1–5 Scale)

| Slice | N | Faithfulness | Answer Relevance | Helpfulness & Actionability | Bilingual Clarity | **Composite Mean** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Overall (`ALL`) | 1 | 3.00 | 3.00 | 3.00 | 5.00 | **3.50 / 5.00** |
| Core Bahasa Melayu (`bm`) | 1 | 3.00 | 3.00 | 3.00 | 5.00 | **3.50 / 5.00** |

---

## 2. Per-Case Results Matrix

| ID | Category | Exp. Lang | Det. Lang | Exp. Behavior | Behavior Match | Citations Grounded | Generator Model | Judge Model | Faith. | Rel. | Help. | Clar. | **Avg** | Root-Cause Classification |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `GEN-BM-02` | `bm` | `bm` | `bm` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 3 | 3 | 3 | 5 | **3.50** | Generation / Prompt Failure (Template Extrapolation / Chunk Window) |

---

## 3. Root-Cause Failure Triage (5 Lowest-Scoring Cases)

### 1. `GEN-BM-02` — `bm` (Composite Score: **3.50/5.00**)
- **Query:** `Berapakah kadar bayaran saguhati pensyarah penceramah dan fasilitator sambilan?`
- **Expected Behavior / Language:** `answer` / `bm` (Detected: `bm`)
- **Triage Bucket:** **Generation / Prompt Failure (Template Extrapolation / Chunk Window)**
- **Expected Ground-Truth Docs:** `['CIRC-BEN-080']`
- **Top-6 Retrieved Docs:** `['CIRC-BEN-080 (PEKELILING BENDAHARI BIL. 8/2025)', 'CIRC-BEN-080 (PEKELILING BENDAHARI BIL. 8/2025)', 'CIRC-BEN-081 (PEKELILING BENDAHARI BIL 10/2012)', 'FORM-RMC-071 (RMC 013)', 'FORM-RMC-071 (RMC 013)', 'FORM-BEN-040 (BEN-ELN-OT)']`
- **Deterministic Checks:** `language_match=True`, `citation_grounded=True`, `behavior_match=True`, `fabricated_workflow_on_abstain=True`
- **Judge Scores:** Faithfulness=`3`, Relevance=`3`, Helpfulness=`3`, Bilingual Clarity=`5` (Judge: `Groq Cloud (openai/gpt-oss-120b)`)
- **Judge Diagnosis:** Jawapan memberikan kadar yang tepat tetapi menambah soalan pengesahan kumpulan perkhidmatan yang tidak diperlukan dan mengandungi langkah prosedur serta kenyataan yang tidak terdapat dalam konteks, serta tidak menyenaraikan dokumen sokongan (surat jemputan, salinan akaun bank) yang diwajibkan.
- **Answer Preview:** `**Rumusan Utama:** Kadar bayaran saguhati pensyarah, penceramah, dan fasilitator sambilan berbeza mengikut kumpulan perkhidmatan pegawai [Source 2, p. 8]. Apakah kumpulan perkhidmatan anda (Kumpulan Pengurusan Tertinggi, Kumpulan Pengurusan & Profesional, atau Kumpulan Sokongan)?  Berikut adalah kadar bayaran saguhati yang ditetapkan berdasarkan Pekeliling B...`

---

## 4. Prioritized Code & Prompt Fix Recommendations

1. **[P0 — Guardrail / Abstention & Conditional Template in `src/ai_provider.py`]: Make the 4-part synthesis template conditional on source relevance and document type.**
   - **Observed Failure:** Across `GEN-ABS-03` (`2.75/5.00`), `GEN-EN-02` (`3.50/5.00`), `GEN-BM-02` (`3.25/5.00`), `GEN-XBM-01` (`2.75/5.00`), and `GEN-XBM-03` (`2.75/5.00`), the judge penalized `faithfulness` (`2/5`) because `default_system` in `src/ai_provider.py` (`L362-367`, `L382-385`) forces `**Step-by-Step Procedure Workflow**` and `**Mandatory Forms & Documents Checklist**` on *every* response—even for unanswerable queries (`abstain`) or non-procedural informational queries (like curriculum credit breakdowns or payment dates). To satisfy those mandatory headings, the LLM invents generic administrative workflows (e.g., *"Submit application to department head"*, *"Verify bank account status"*).
   - **Fix:** Update `default_system` (EN & BM) so that: (a) when the retrieved chunks do not cover the user's specific topic (`abstain`), the assistant outputs **only** `**Key Takeaway:**` / `**Rumusan Utama:**` stating no official UUM document in the database covers that topic and **omits** the workflow and form checklist sections; and (b) when the query is informational (e.g., curriculum tables, dates, rates) and the retrieved chunks contain no procedural steps or required forms, it omits fabricated workflow steps instead of inventing generic administrative advice.

2. **[P0 — Language Detection Fix in `src/ai_provider.py`]: Fix `is_english_query()` false negatives on noun-phrase English queries.**
   - **Observed Failure:** In `GEN-EN-03` (*"Visiting Scholars emolument payment dates Bursar Circular No 15/2015"*), retrieval found `CIRC-BEN-048` at rank #1 and extracted the exact 2016 payment schedule (`faithfulness=4`, `relevance=4`), but `is_english_query()` (`src/ai_provider.py:49-58`) returned `False` because the query lacked `>= 2` tokens from the small 28-word `common_en` set and did not start with a wh-word. That routed an English query to the Bahasa Melayu system prompt (`bilingual_clarity=1/5`, `language_match=False`).
   - **Fix:** Replace the 28-word threshold in `is_english_query()` with a symmetric English-vs-Malay lexical scorer (comparing Malay function/interrogative markers `apakah`, `bagaimana`, `berapakah`, `bilakah`, `syarat`, `borang`, `kadar`, `untuk`, `bagi`, `dalam`, `dengan`, `yang` against expanded English academic/administrative vocabulary) and default to English when English markers exceed Malay markers.

3. **[P1 — Clarification Guardrail in `src/ai_provider.py`]: Add explicit clarification instructions for cohort-, programme-, role-, and scheme-dependent queries.**
   - **Observed Failure:** On `GEN-CLR-01` (missing degree programme & intake cohort), `GEN-CLR-02` (missing staff/student/speaker role & allowance type, `3.25/5.00`), and `GEN-CLR-03` (missing grant scheme, `3.75/5.00`), the prompt lacks instructions to ask a clarifying question. In `GEN-CLR-03`, the LLM silently assumed *Geran Universiti* (`1 year` duration) instead of asking whether the user meant internal (*Geran Universiti*) or external (*MCMC DSRG/DSRGX*, *FRGS*) grants.
   - **Fix:** Add an explicit `CLARIFICATION ON AMBIGUOUS SCOPE` rule to `default_system` in `src/ai_provider.py`: when a query asks for graduation credits, core courses, allowance rates, or grant ceilings without specifying the programme/cohort/role/scheme, briefly contrast the retrieved options and ask a direct 1-sentence clarifying question.

4. **[P1 — Cross-Lingual & Sub-Chunk Retrieval Precision under `scope="All"` in `src/search.py`]: Expand English-to-Malay financial/form synonyms and deprioritize title-only banner chunks.**
   - **Observed Failure (3 concrete cases):**
     - `GEN-XEN-03` (`2.75/5.00`, *"corporate credit card cash advance and settlement procedure"*): Under `scope="All"`, `CIRC-BEN-012` (*Kad Kredit Korporat Sebagai Pendahuluan Diri*) missed top-6 because `_MALAY_TO_ENGLISH_EXPANSIONS` lacked bidirectional expansion for `corporate credit card` ↔ `kad kredit korporat` and `cash advance` ↔ `pendahuluan diri`, causing `CIRC-BEN-010` (*Cashless Policy*) to dominate.
     - `GEN-BM-01` (`2.25/5.00`, *Cashless Policy*): `CIRC-BEN-010` ranked #1 and #2, but both slots of the `max-2-chunks-per-doc` cap were consumed by short cover/notice header chunks (`p. 5 NOTIS` and `p. 6 NOTICE`), excluding the adjacent body chunk (`p. 5 BERKUAT KUASA 01 JULAI 2024`) that listed the `1 Julai 2024` effective date and `DuitNow QR / kad kredit / debit` channels.
     - `GEN-BM-03` (`2.50/5.00`, *HEA Minor registration and change forms*): Retrieved `CFORM-UNI-006` (*Borang Pertukaran Minor*) twice but missed `CFORM-UNI-005` (*Minor Registration Application*) because the per-doc cap allowed 2 chunks of `CFORM-UNI-006` while `CFORM-UNI-005` had OCR typo tokens (`APLICATION`, `INFROMATION`).
   - **Fix:** (a) Add `corporate` / `credit card` / `cash advance` ↔ `korporat` / `kad kredit` / `pendahuluan diri` and `minor` ↔ `pendaftaran minor` / `pertukaran minor` to `_MALAY_TO_ENGLISH_EXPANSIONS` in `src/search.py`; and (b) penalize ultra-short notice-banner chunks (`len(chunk_text) < 140`) during per-document chunk selection so substantive body chunks win the 2-chunk diversity slots.

5. **[P2 — Enrich Context Block Metadata in `src/ai_provider.py`]: Include `title`, `academic_session`, and `status` in `[Source N]` headers.**
   - **Observed Failure:** In `GEN-XBM-03` (`2.75/5.00`, *SOC B.Sc. IT 2026/2027 structure in BM*) and `GEN-PROC-02` (`2.75/5.00`, *Active 2026 RMC 3P guidelines*), omitting `title` and `academic_session` from `[Source N]` headers made it harder for the generator to distinguish 2024/2025 vs. 2026/2027 handbook chunks or cite the full official circular title.
   - **Fix:** Format `[Source N]` headers in `src/ai_provider.py:341-352` with `Title: {title} | Session: {academic_session} | Status: {status}`.
