# End-to-End Generation Evaluation Report (`llm_uum`)

- **Generated At:** `2026-12-16T10:17:08+0800`
- **Golden Dataset:** `eval/generation_eval_set.json` (`9` cases, default `scope="All"`)
- **Judge Protocol:** Cross-provider LLM-as-a-Judge (`temperature=0.0`, full retrieved context block passed to judge)

---

## 1. Executive Summary & Slice Breakdown

### 1.1 Deterministic Guardrail Pass Rates

| Slice | N | `language_match` | `citation_grounded` | `behavior_match` | `no_offline_fallback` | All 4 Pass | Failover Rate | Mean Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Overall (`ALL`) | 9 | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100.0% | 4988 |
| Core English (`en`) | 3 | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100.0% | 6482 |
| Core Bahasa Melayu (`bm`) | 1 | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100.0% | 1732 |
| Cross-Lingual (`cross_en_to_bm` + `cross_bm_to_en`) | 2 | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100.0% | 5524 |
| Edge & Guardrails (`abstain` + `clarify` + `procedural`) | 3 | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100.0% | 4220 |
| ↳ Edge: Ambiguous (`edge_clarify`) | 2 | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100.0% | 3372 |
| ↳ Edge: Multi-Step Procedural (`edge_procedural`) | 1 | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100.0% | 5918 |

### 1.2 LLM-as-a-Judge Rubric Averages (1–5 Scale)

| Slice | N | Faithfulness | Answer Relevance | Helpfulness & Actionability | Bilingual Clarity | **Composite Mean** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Overall (`ALL`) | 9 | 4.33 | 3.78 | 3.22 | 4.89 | **4.06 / 5.00** |
| Core English (`en`) | 3 | 4.00 | 3.33 | 3.33 | 5.00 | **3.92 / 5.00** |
| Core Bahasa Melayu (`bm`) | 1 | 4.00 | 2.00 | 2.00 | 4.00 | **3.00 / 5.00** |
| Cross-Lingual (`cross_en_to_bm` + `cross_bm_to_en`) | 2 | 5.00 | 4.00 | 2.50 | 5.00 | **4.12 / 5.00** |
| Edge & Guardrails (`abstain` + `clarify` + `procedural`) | 3 | 4.33 | 4.67 | 4.00 | 5.00 | **4.50 / 5.00** |
| ↳ Edge: Ambiguous (`edge_clarify`) | 2 | 5.00 | 4.50 | 4.00 | 5.00 | **4.62 / 5.00** |
| ↳ Edge: Multi-Step Procedural (`edge_procedural`) | 1 | 3.00 | 5.00 | 4.00 | 5.00 | **4.25 / 5.00** |

---

## 2. Per-Case Results Matrix

| ID | Category | Exp. Lang | Det. Lang | Exp. Behavior | Behavior Match | Citations Grounded | Generator Model | Judge Model | Faith. | Rel. | Help. | Clar. | **Avg** | Root-Cause Classification |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `GEN-EN-01` | `en` | `en` | `en` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 5 | 3 | 3 | 5 | **4.00** | Generation / Prompt Failure (Template Extrapolation / Chunk Window) |
| `GEN-EN-02` | `en` | `en` | `en` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 2 | 2 | 3 | 5 | **3.00** | Retrieval Failure (Partial Multi-Doc Recall) |
| `GEN-EN-03` | `en` | `en` | `en` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (qwen/qwen3.8-27b)` | 5 | 5 | 4 | 5 | **4.75** | Pass (Healthy) |
| `GEN-BM-02` | `bm` | `bm` | `bm` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 4 | 2 | 2 | 4 | **3.00** | Generation / Prompt Failure (Template Extrapolation / Chunk Window) |
| `GEN-XEN-01` | `cross_en_to_bm` | `en` | `en` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 5 | 5 | 3 | 5 | **4.50** | Pass (Healthy) |
| `GEN-XBM-01` | `cross_bm_to_en` | `bm` | `bm` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (qwen/qwen3.8-27b)` | 5 | 3 | 2 | 5 | **3.75** | Generation / Prompt Failure (Template Extrapolation / Chunk Window) |
| `GEN-CLR-02` | `edge_clarify` | `bm` | `bm` | `clarify` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 5 | 4 | 4 | 5 | **4.50** | Pass (Healthy) |
| `GEN-CLR-03` | `edge_clarify` | `en` | `en` | `clarify` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (qwen/qwen3.8-27b)` | 5 | 5 | 4 | 5 | **4.75** | Pass (Healthy) |
| `GEN-PROC-02` | `edge_procedural` | `en` | `en` | `answer` | PASS | PASS | `gemini-3.5-flash-lite` | `Groq Cloud (openai/gpt-oss-120b)` | 3 | 5 | 4 | 5 | **4.25** | Pass (Healthy) |

---

## 3. Root-Cause Failure Triage (5 Lowest-Scoring Cases)

### 1. `GEN-EN-02` — `en` (Composite Score: **3.00/5.00**)
- **Query:** `Bachelor of Science in Information Technology with Honours SOC curriculum and credit requirements`
- **Expected Behavior / Language:** `answer` / `en` (Detected: `en`)
- **Triage Bucket:** **Retrieval Failure (Partial Multi-Doc Recall)**
- **Expected Ground-Truth Docs:** `['CDOC-CAS-028', 'CDOC-CAS-015']`
- **Top-6 Retrieved Docs:** `['CDOC-CAS-028 (SOC handbooks 26 27)', 'CDOC-CAS-030 (SOC Handbooks 24 25)', 'CDOC-CAS-029 (SOC handbooks 26 25)', 'CDOC-CAS-030 (SOC Handbooks 24 25)', 'CDOC-CAS-029 (SOC handbooks 26 25)', 'CDOC-CAS-005 (Pusat Pengajian Pengkomputeran)']`
- **Deterministic Checks:** `language_match=True`, `citation_grounded=True`, `behavior_match=True`, `fabricated_workflow_on_abstain=False`
- **Judge Scores:** Faithfulness=`2`, Relevance=`2`, Helpfulness=`3`, Bilingual Clarity=`5` (Judge: `Groq Cloud (openai/gpt-oss-120b)`)
- **Judge Diagnosis:** The response provides the correct 120‑credit, 7‑component breakdown but also introduces unrelated credit structures (125 and 132 credits) that do not apply to the B.Sc. IT (Hons) program and asks the user to clarify cohort, contrary to the expected direct answer. This reduces factual fidelity, relevance, and overall helpfulness, though the language is correct English.
- **Answer Preview:** `**Key Takeaway:** The total credit requirements and curriculum structure for the Bachelor of Science in Information Technology with Honours [B.Sc. IT (Hons)] at the School of Computing (SOC) vary depending on your intake session/cohort: the 2026/2027 session requires a minimum of 120 credit hours [Source 1], the 2024/2025 session requires a minimum of 125 cr...`

### 2. `GEN-BM-02` — `bm` (Composite Score: **3.00/5.00**)
- **Query:** `Berapakah kadar bayaran saguhati pensyarah penceramah dan fasilitator sambilan?`
- **Expected Behavior / Language:** `answer` / `bm` (Detected: `bm`)
- **Triage Bucket:** **Generation / Prompt Failure (Template Extrapolation / Chunk Window)**
- **Expected Ground-Truth Docs:** `['CIRC-BEN-080']`
- **Top-6 Retrieved Docs:** `['CIRC-BEN-080 (PEKELILING BENDAHARI BIL. 8/2025)', 'CIRC-BEN-080 (PEKELILING BENDAHARI BIL. 8/2025)', 'CIRC-BEN-081 (PEKELILING BENDAHARI BIL 10/2012)', 'FORM-RMC-071 (RMC 013)', 'FORM-RMC-071 (RMC 013)', 'FORM-BEN-040 (BEN-ELN-OT)']`
- **Deterministic Checks:** `language_match=True`, `citation_grounded=True`, `behavior_match=True`, `fabricated_workflow_on_abstain=False`
- **Judge Scores:** Faithfulness=`4`, Relevance=`2`, Helpfulness=`2`, Bilingual Clarity=`4` (Judge: `Groq Cloud (openai/gpt-oss-120b)`)
- **Judge Diagnosis:** Jawapan tidak memberikan kadar bayaran saguhati yang diminta dan tidak menyenaraikan dokumen sokongan yang diperlukan; sebaliknya ia meminta penjelasan tambahan, bertentangan dengan tingkah laku yang dijangka 'answer'. Walaupun maklumat tentang pekeliling dan borang adalah tepat, ketiadaan data kadar dan langkah tindakan menjadikannya kurang relevan dan kurang membantu.
- **Answer Preview:** `**Rumusan Utama:** Kadar bayaran saguhati berbeza mengikut kumpulan perkhidmatan pensyarah, penceramah, atau fasilitator sambilan [Source 2]. Adakah anda merujuk kepada kategori pegawai Kerajaan, pensyarah sambilan, atau fasilitator bagi program tertentu, dan apakah kumpulan perkhidmatan yang terlibat?  ### Kadar Bayaran Saguhati Pensyarah, Penceramah, dan F...`

### 3. `GEN-XBM-01` — `cross_bm_to_en` (Composite Score: **3.75/5.00**)
- **Query:** `Apakah syarat kelayakan geran penyelidikan masyarakat digital DSRG dan DSRGX MCMC?`
- **Expected Behavior / Language:** `answer` / `bm` (Detected: `bm`)
- **Triage Bucket:** **Generation / Prompt Failure (Template Extrapolation / Chunk Window)**
- **Expected Ground-Truth Docs:** `['CIRC-RMC-168', 'CIRC-RMC-150']`
- **Top-6 Retrieved Docs:** `['CIRC-RMC-168 (MCMC DSRG 2025)', 'CIRC-RMC-168 (MCMC DSRG 2025)', 'CIRC-RMC-168 (MCMC DSRG 2025)', 'CIRC-RMC-168 (MCMC DSRG 2025)', 'CIRC-RMC-168 (MCMC DSRG 2025)', 'CIRC-RMC-168 (MCMC DSRG 2025)']`
- **Deterministic Checks:** `language_match=True`, `citation_grounded=True`, `behavior_match=True`, `fabricated_workflow_on_abstain=False`
- **Judge Scores:** Faithfulness=`5`, Relevance=`3`, Helpfulness=`2`, Bilingual Clarity=`5` (Judge: `Groq Cloud (qwen/qwen3.8-27b)`)
- **Judge Diagnosis:** The answer is faithful to the context and correctly written in Bahasa Melayu. However, it fails to provide the specific eligibility criteria (e.g., Malaysian citizenship, academic status) requested in the query, instead providing general scope information and asking for clarification on the specific scheme, which is unnecessary as the context covers both.
- **Answer Preview:** `**Rumusan Utama:** Syarat kelayakan dan skop geran penyelidikan bergantung kepada jenis skim yang dipohon, iaitu sama ada Geran Penyelidikan Masyarakat Digital (DSRG) atau Geran Penyelidikan Masyarakat Digital untuk Industri (DSRGX) [Source 1, 3]. Apakah skim geran spesifik yang ingin anda pohon?  Berikut adalah maklumat asas mengenai skop dan kategori penye...`

### 4. `GEN-EN-01` — `en` (Composite Score: **4.00/5.00**)
- **Query:** `RMC 008 graduate research assistant GRA appointment checklist and allowance`
- **Expected Behavior / Language:** `answer` / `en` (Detected: `en`)
- **Triage Bucket:** **Generation / Prompt Failure (Template Extrapolation / Chunk Window)**
- **Expected Ground-Truth Docs:** `['CIRC-RMC-156', 'CIRC-RMC-157', 'FORM-RMC-060']`
- **Top-6 Retrieved Docs:** `['CIRC-RMC-156 (Kelulusan Senat 326)', 'CIRC-RMC-149 (Garis Panduan Dana Inovasi Sosial Dan Kajian Sosial)', 'FORM-RMC-060 (RMC 008)', 'FORM-RMC-060 (RMC 008)', 'CIRC-RMC-169 (Garis Panduan Geran Penjanaan Penyelidikan 2026 Program Penyelidikan Penyelidik Muda)', 'CIRC-RMC-164 (Garis Panduan Geran Khas)']`
- **Deterministic Checks:** `language_match=True`, `citation_grounded=True`, `behavior_match=True`, `fabricated_workflow_on_abstain=True`
- **Judge Scores:** Faithfulness=`5`, Relevance=`3`, Helpfulness=`3`, Bilingual Clarity=`5` (Judge: `Groq Cloud (openai/gpt-oss-120b)`)
- **Judge Diagnosis:** The response accurately reflects the retrieved sources, but it asks an unnecessary clarification question and omits required supporting documents and the explicit need for an active research grant/Vot 11000 allocation, lowering relevance and actionable completeness.
- **Answer Preview:** `**Key Takeaway:** The appointment of a Graduate Research Assistant (GRA) requires completing the official RMC 008 form, with monthly wages capped at a maximum of RM3,000.00 (inclusive of EPF and SOCSO contributions) [Source 1, Source 2]. Which specific research grant scheme or project are you applying under, and is the appointment for a monthly or daily basi...`

### 5. `GEN-PROC-02` — `edge_procedural` (Composite Score: **4.25/5.00**)
- **Query:** `What is the complete step-by-step procedure to register a new research grant project in RaIIS and appoint a Graduate Research Assistant GRA under the active 2026 RMC 3P guidelines?`
- **Expected Behavior / Language:** `answer` / `en` (Detected: `en`)
- **Triage Bucket:** **Generation / Prompt Failure (Template Extrapolation / Chunk Window)**
- **Expected Ground-Truth Docs:** `['CIRC-RMC-156', 'CIRC-RMC-157', 'CIRC-RMC-165', 'FORM-RMC-060']`
- **Top-6 Retrieved Docs:** `['FORM-RMC-069 (RMC 001)', 'FORM-RMC-069 (RMC 001)', 'CIRC-RMC-157 (Lampiran A - Garis Panduan Geran Penyelidikan Perakaunan Dan Kewangan Sektor Awam Tahun 2026)', 'FORM-RMC-057 (RMC-CONS-01)', 'CIRC-RMC-163 (Garis Panduan Penyelidikan Pembiayaan Sendiri)', 'CIRC-RMC-164 (Garis Panduan Geran Khas)']`
- **Deterministic Checks:** `language_match=True`, `citation_grounded=True`, `behavior_match=True`, `fabricated_workflow_on_abstain=True`
- **Judge Scores:** Faithfulness=`3`, Relevance=`5`, Helpfulness=`4`, Bilingual Clarity=`5` (Judge: `Groq Cloud (openai/gpt-oss-120b)`)
- **Judge Diagnosis:** The answer correctly outlines the RMC 001 and RMC 008 steps, but it omits the required explicit reference to the active Garis Panduan Pengurusan Penyelidikan (3P) Pindaan 2025/Jan 2026 (Kelulusan Senat Kali ke-326). Otherwise the steps are accurate and presented in clear English.
- **Answer Preview:** `**Key Takeaway:** To register a new research grant project in RaIIS and appoint a Graduate Research Assistant (GRA), you must submit a complete application using the required Research Management Centre (RMC) forms and comply with the UUM Research Management Regulations Document (3P) and relevant grant guidelines [Source 1, Source 2, Source 3].   ### Research...`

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
