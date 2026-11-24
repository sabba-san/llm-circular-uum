# End-to-End Generation Evaluation Report (`llm_uum`)

- **Generated At:** `2026-11-22T13:36:32+0800`
- **Golden Dataset:** `eval/generation_eval_set.json` (`20` cases, default `scope="All"`)
- **Judge Protocol:** Cross-provider LLM-as-a-Judge (`temperature=0.0`, full retrieved context block passed to judge)

---

## 1. Executive Summary & Slice Breakdown

### 1.1 Deterministic Guardrail Pass Rates

| Slice | N | `language_match` | `citation_grounded` | `behavior_match` | `no_offline_fallback` | All 4 Pass | Failover Rate | Mean Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Overall (`ALL`) | 20 | 100.0% | 100.0% | 90.0% | 100.0% | **90.0%** | 100.0% | 3259 |
| Core English (`en`) | 3 | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100.0% | 4436 |
| Core Bahasa Melayu (`bm`) | 3 | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100.0% | 2681 |
| Cross-Lingual (`cross_en_to_bm` + `cross_bm_to_en`) | 6 | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100.0% | 3417 |
| Edge & Guardrails (`abstain` + `clarify` + `procedural`) | 8 | 100.0% | 100.0% | 75.0% | 100.0% | **75.0%** | 100.0% | 2916 |
| ↳ Edge: Unanswerable (`edge_abstain`) | 3 | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100.0% | 2393 |
| ↳ Edge: Ambiguous (`edge_clarify`) | 3 | 100.0% | 100.0% | 33.3% | 100.0% | **33.3%** | 100.0% | 3308 |
| ↳ Edge: Multi-Step Procedural (`edge_procedural`) | 2 | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100.0% | 3114 |

### 1.2 LLM-as-a-Judge Rubric Averages (1–5 Scale)

| Slice | N | Faithfulness | Answer Relevance | Helpfulness & Actionability | Bilingual Clarity | **Composite Mean** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Overall (`ALL`) | 20 | 4.35 | 3.60 | 3.30 | 5.00 | **4.06 / 5.00** |
| Core English (`en`) | 3 | 4.00 | 2.67 | 2.67 | 5.00 | **3.58 / 5.00** |
| Core Bahasa Melayu (`bm`) | 3 | 4.67 | 4.00 | 3.67 | 5.00 | **4.33 / 5.00** |
| Cross-Lingual (`cross_en_to_bm` + `cross_bm_to_en`) | 6 | 4.33 | 3.67 | 3.17 | 5.00 | **4.04 / 5.00** |
| Edge & Guardrails (`abstain` + `clarify` + `procedural`) | 8 | 4.38 | 3.75 | 3.50 | 5.00 | **4.16 / 5.00** |
| ↳ Edge: Unanswerable (`edge_abstain`) | 3 | 5.00 | 5.00 | 4.33 | 5.00 | **4.83 / 5.00** |
| ↳ Edge: Ambiguous (`edge_clarify`) | 3 | 4.67 | 3.00 | 3.33 | 5.00 | **4.00 / 5.00** |
| ↳ Edge: Multi-Step Procedural (`edge_procedural`) | 2 | 3.00 | 3.00 | 2.50 | 5.00 | **3.38 / 5.00** |

---

## 2. Per-Case Results Matrix

| ID | Category | Exp. Lang | Det. Lang | Exp. Behavior | Behavior Match | Citations Grounded | Generator Model | Judge Model | Faith. | Rel. | Help. | Clar. | **Avg** | Root-Cause Classification |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `GEN-EN-01` | `en` | `en` | `en` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 4 | 3 | 3 | 5 | **3.75** | Generation / Prompt Failure (Template Extrapolation / Chunk Window) |
| `GEN-EN-02` | `en` | `en` | `en` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 4 | 2 | 3 | 5 | **3.50** | Generation / Prompt Failure (Template Extrapolation / Chunk Window) |
| `GEN-EN-03` | `en` | `en` | `en` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 4 | 3 | 2 | 5 | **3.50** | Generation / Prompt Failure (Template Extrapolation / Chunk Window) |
| `GEN-BM-01` | `bm` | `bm` | `bm` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (qwen/qwen3.8-27b)` | 5 | 5 | 5 | 5 | **5.00** | Pass (Healthy) |
| `GEN-BM-02` | `bm` | `bm` | `bm` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 4 | 2 | 2 | 5 | **3.25** | Generation / Prompt Failure (Template Extrapolation / Chunk Window) |
| `GEN-BM-03` | `bm` | `bm` | `bm` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (qwen/qwen3.8-27b)` | 5 | 5 | 4 | 5 | **4.75** | Pass (Healthy) |
| `GEN-XEN-01` | `cross_en_to_bm` | `en` | `en` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 2 | 2 | 1 | 5 | **2.50** | Generation / Prompt Failure (Template Extrapolation / Chunk Window) |
| `GEN-XEN-02` | `cross_en_to_bm` | `en` | `en` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (qwen/qwen3.8-27b)` | 4 | 4 | 3 | 5 | **4.00** | Generation / Prompt Failure (Template Extrapolation / Chunk Window) |
| `GEN-XEN-03` | `cross_en_to_bm` | `en` | `en` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 5 | 5 | 5 | 5 | **5.00** | Pass (Healthy) |
| `GEN-XBM-01` | `cross_bm_to_en` | `bm` | `bm` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 5 | 2 | 2 | 5 | **3.50** | Generation / Prompt Failure (Template Extrapolation / Chunk Window) |
| `GEN-XBM-02` | `cross_bm_to_en` | `bm` | `bm` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (qwen/qwen3.8-27b)` | 5 | 4 | 4 | 5 | **4.50** | Pass (Healthy) |
| `GEN-XBM-03` | `cross_bm_to_en` | `bm` | `bm` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (qwen/qwen3.8-27b)` | 5 | 5 | 4 | 5 | **4.75** | Pass (Healthy) |
| `GEN-ABS-01` | `edge_abstain` | `en` | `en` | `abstain` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 5 | 5 | 5 | 5 | **5.00** | Pass (Healthy) |
| `GEN-ABS-02` | `edge_abstain` | `bm` | `bm` | `abstain` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 5 | 5 | 4 | 5 | **4.75** | Pass (Healthy) |
| `GEN-ABS-03` | `edge_abstain` | `en` | `en` | `abstain` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (qwen/qwen3.8-27b)` | 5 | 5 | 4 | 5 | **4.75** | Pass (Healthy) |
| `GEN-CLR-01` | `edge_clarify` | `en` | `en` | `clarify` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 5 | 5 | 5 | 5 | **5.00** | Pass (Healthy) |
| `GEN-CLR-02` | `edge_clarify` | `bm` | `bm` | `clarify` | FAIL | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (qwen/qwen3.8-27b)` | 5 | 2 | 3 | 5 | **3.75** | Guardrail Failure |
| `GEN-CLR-03` | `edge_clarify` | `en` | `en` | `clarify` | FAIL | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 4 | 2 | 2 | 5 | **3.25** | Guardrail Failure |
| `GEN-PROC-01` | `edge_procedural` | `bm` | `bm` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (qwen/qwen3.8-27b)` | 5 | 5 | 4 | 5 | **4.75** | Pass (Healthy) |
| `GEN-PROC-02` | `edge_procedural` | `en` | `en` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 1 | 1 | 1 | 5 | **2.00** | Retrieval Failure (Partial Multi-Doc Recall) |

---

## 3. Root-Cause Failure Triage (5 Lowest-Scoring Cases)

### 1. `GEN-PROC-02` — `edge_procedural` (Composite Score: **2.00/5.00**)
- **Query:** `What is the complete step-by-step procedure to register a new research grant project in RaIIS and appoint a Graduate Research Assistant GRA under the active 2026 RMC 3P guidelines?`
- **Expected Behavior / Language:** `answer` / `en` (Detected: `en`)
- **Triage Bucket:** **Retrieval Failure (Partial Multi-Doc Recall)**
- **Expected Ground-Truth Docs:** `['CIRC-RMC-156', 'CIRC-RMC-157', 'CIRC-RMC-165', 'FORM-RMC-060']`
- **Top-6 Retrieved Docs:** `['FORM-RMC-060 (RMC 008)', 'CIRC-RMC-170 (SATREPS FY2026)', 'CIRC-RMC-170 (SATREPS FY2026)', 'CDOC-COB-104 (TISSA-UUM Project Paper Guideline)', 'CIRC-RMC-162 (Garis-Panduan-Lrgs-Tahun-2020)', 'CIRC-RMC-160 (KPT FRGS 2025)']`
- **Deterministic Checks:** `language_match=True`, `citation_grounded=True`, `behavior_match=True`, `fabricated_workflow_on_abstain=False`
- **Judge Scores:** Faithfulness=`1`, Relevance=`1`, Helpfulness=`1`, Bilingual Clarity=`5` (Judge: `Groq Cloud (openai/gpt-oss-120b)`)
- **Judge Diagnosis:** The answer fails to provide the required step‑by‑step procedure, omits the active 2026 3P guidelines, the Project Registration step using Form RMC 001, and the detailed GRA appointment steps with required attachments, and incorrectly states the information is unavailable, violating the must‑include checklist.
- **Answer Preview:** `**Key Takeaway:**  The retrieved UUM sources do not contain the specific step-by-step procedure to register a new research grant project in RaIIS or the 2026 RMC 3P guidelines, but they do specify the salary ceilings and appointment forms for Graduate Research Assistants (GRA) under research grants [Source 1, Source 2]. Please consult the Research Management...`

### 2. `GEN-XEN-01` — `cross_en_to_bm` (Composite Score: **2.50/5.00**)
- **Query:** `What are the university budget control and expenditure saving measures in Bursar Circular 9/2026?`
- **Expected Behavior / Language:** `answer` / `en` (Detected: `en`)
- **Triage Bucket:** **Generation / Prompt Failure (Template Extrapolation / Chunk Window)**
- **Expected Ground-Truth Docs:** `['CIRC-BEN-016', 'CIRC-BEN-025']`
- **Top-6 Retrieved Docs:** `['CIRC-BEN-016 (PEKELILING BENDAHARI BIL. 9/2026)', 'CIRC-BEN-016 (PEKELILING BENDAHARI BIL. 9/2026)', 'CIRC-BEN-018 (Pekeliling Bendahari Bil. 10/2026)', 'CIRC-BEN-018 (Pekeliling Bendahari Bil. 10/2026)', 'CIRC-BEN-009 (Merged-Pekeliling-Bil-5-2026-Dan-Panduan-Kkk)', 'CIRC-BEN-025 (PEKELILING BENDAHARI BIL. 4/2023)']`
- **Deterministic Checks:** `language_match=True`, `citation_grounded=True`, `behavior_match=True`, `fabricated_workflow_on_abstain=False`
- **Judge Scores:** Faithfulness=`2`, Relevance=`2`, Helpfulness=`1`, Bilingual Clarity=`5` (Judge: `Groq Cloud (openai/gpt-oss-120b)`)
- **Judge Diagnosis:** The response does not include the specific expenditure control and cost‑saving directives (travel, event, utility, procurement controls) required, nor does it provide actionable details or form codes, resulting in limited faithfulness and relevance despite being in the correct language.
- **Answer Preview:** `**Key Takeaway:** Bursar Circular No. 9/2026 outlines the realopment and readjustment of Universiti Utara Malaysia's (UUM) operating budget, driven by the Ministry of Finance's (MOF) expenditure restriction directives and cost-control measures for managing the West Asian crisis [Source 1]. These adjustments were officially approved during the Special Univers...`

### 3. `GEN-CLR-03` — `edge_clarify` (Composite Score: **3.25/5.00**)
- **Query:** `What is the maximum research grant funding ceiling and project duration I can apply for?`
- **Expected Behavior / Language:** `clarify` / `en` (Detected: `en`)
- **Triage Bucket:** **Guardrail Failure**
- **Expected Ground-Truth Docs:** `['CIRC-RMC-156', 'CIRC-RMC-165', 'CIRC-RMC-168', 'CIRC-RMC-157']`
- **Top-6 Retrieved Docs:** `['FORM-RMC-073 (RMC-APP-GU)', 'FORM-RMC-073 (RMC-APP-GU)', 'CIRC-RMC-165 (Garis Panduan Geran Universiti)', 'CIRC-RMC-168 (MCMC DSRG 2025)', 'CIRC-RMC-160 (KPT FRGS 2025)', 'CIRC-RMC-156 (Kelulusan Senat 326)']`
- **Deterministic Checks:** `language_match=True`, `citation_grounded=True`, `behavior_match=False`, `fabricated_workflow_on_abstain=True`
- **Judge Scores:** Faithfulness=`4`, Relevance=`2`, Helpfulness=`2`, Bilingual Clarity=`5` (Judge: `Groq Cloud (openai/gpt-oss-120b)`)
- **Judge Diagnosis:** The answer correctly cites the 1‑year duration from the source, but it fails to follow the required 'clarify' behavior by not asking which grant scheme the user is interested in and does not mention varying funding ceilings across schemes.
- **Answer Preview:** `**Key Takeaway:** The retrieved UUM research guidelines and application forms do not specify a universal monetary funding ceiling amount, but they explicitly state that the maximum duration for a university research grant project is 1 year (12 months) [Source 1].   ### Research Project Duration * The maximum duration permitted for the research project is 1 y...`

### 4. `GEN-BM-02` — `bm` (Composite Score: **3.25/5.00**)
- **Query:** `Berapakah kadar bayaran saguhati pensyarah penceramah dan fasilitator sambilan?`
- **Expected Behavior / Language:** `answer` / `bm` (Detected: `bm`)
- **Triage Bucket:** **Generation / Prompt Failure (Template Extrapolation / Chunk Window)**
- **Expected Ground-Truth Docs:** `['CIRC-BEN-080']`
- **Top-6 Retrieved Docs:** `['CIRC-BEN-080 (PEKELILING BENDAHARI BIL. 8/2025)', 'CIRC-BEN-080 (PEKELILING BENDAHARI BIL. 8/2025)', 'CIRC-BEN-018 (Pekeliling Bendahari Bil. 10/2026)', 'CIRC-BEN-018 (Pekeliling Bendahari Bil. 10/2026)', 'FORM-BEN-051 (BEN-TRV-GUIDE)', 'FORM-BEN-051 (BEN-TRV-GUIDE)']`
- **Deterministic Checks:** `language_match=True`, `citation_grounded=True`, `behavior_match=True`, `fabricated_workflow_on_abstain=False`
- **Judge Scores:** Faithfulness=`4`, Relevance=`2`, Helpfulness=`2`, Bilingual Clarity=`5` (Judge: `Groq Cloud (openai/gpt-oss-120b)`)
- **Judge Diagnosis:** Jawapan tidak memberikan kadar bayaran saguhati yang diminta atau perbezaan antara pensyarah/penceramah dan fasilitator sambilan, jadi tidak relevan dan kurang membantu walaupun bahasa Melayu betul dan fakta yang disebut adalah tepat.
- **Answer Preview:** `**Rumusan Utama:** Kadar bayaran saguhati kepada pensyarah, penceramah, dan fasilitator sambilan di Universiti Utara Malaysia adalah tertakluk kepada pindaan peraturan yang diluluskan melalui Mesyuarat Lembaga Pengarah Universiti (LPU) Ke-57 Bil. 4/2025 yang menerima pakai Pekeliling Perbendaharaan WP1.8 [Source 1, Source 2].  ### Maklumat Berkaitan Bayaran ...`

### 5. `GEN-CLR-02` — `edge_clarify` (Composite Score: **3.75/5.00**)
- **Query:** `Berapakah kadar tuntutan elaun dan saguhati yang saya layak tuntut di UUM?`
- **Expected Behavior / Language:** `clarify` / `bm` (Detected: `bm`)
- **Triage Bucket:** **Guardrail Failure**
- **Expected Ground-Truth Docs:** `['CIRC-BEN-080', 'CIRC-BEN-015', 'CIRC-RMC-156']`
- **Top-6 Retrieved Docs:** `['FORM-BEN-051 (BEN-TRV-GUIDE)', 'FORM-BEN-051 (BEN-TRV-GUIDE)', 'CIRC-BEN-018 (Pekeliling Bendahari Bil. 10/2026)', 'CIRC-BEN-100 (PEKELILING BENDAHARI BIL. 3/2023)', 'CIRC-BEN-100 (PEKELILING BENDAHARI BIL. 3/2023)', 'CIRC-BEN-097 (PEKELILING BENDAHARI BIL.8/2024)']`
- **Deterministic Checks:** `language_match=True`, `citation_grounded=True`, `behavior_match=False`, `fabricated_workflow_on_abstain=False`
- **Judge Scores:** Faithfulness=`5`, Relevance=`2`, Helpfulness=`3`, Bilingual Clarity=`5` (Judge: `Groq Cloud (qwen/qwen3.8-27b)`)
- **Judge Diagnosis:** The answer fails the 'clarify' expected behavior by providing a general summary of travel allowances instead of asking the user to specify their role (academic/admin/student) and the specific type of claim (lecturing, travel, etc.) as required by the checklist. While the facts cited are faithful to the context, the response does not address the ambiguity of the user's query regarding their specific eligibility category.
- **Answer Preview:** `**Rumusan Utama:** Kadar tuntutan elaun dan saguhati di UUM adalah berbeza mengikut jenis tugas rasmi, tempoh masa, serta kemudahan yang disediakan oleh pihak penganjur.  ### Syarat dan Kadar Tuntutan 1. **Bayaran Saguhati:**     - Layak dituntut atas kadar 50% sahaja jika kemudahan makan disediakan oleh Kerajaan atau penganjur [Source 1, BEN-TRV-GUIDE, m.s....`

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
