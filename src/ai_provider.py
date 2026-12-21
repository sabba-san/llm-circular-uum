#!/usr/bin/env python3
"""
Multi-Provider AI Client for UUM Circular Document Intelligence
Supports:
1. Google Gemini API (gemini-1.5-flash & text-embedding-004) - Primary
2. Groq Cloud API (llama-3.3-70b-versatile) - High-speed Fallback
3. OpenRouter API (OPENROUTER_MODEL, free tier) - Secondary Fallback
"""

import base64
import json
import os
import re
import time
import logging
import threading
from typing import Any, TypedDict
import requests

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s: %(message)s")
logger = logging.getLogger("AIProvider")

OPENROUTER_MODEL = "google/gemini-2.0-flash-exp:free"
OFFLINE_PROVIDER_NAME = "Offline Extractive Engine"

def find_root_dir():
    """Find repository root directory containing circular_forms or .git."""
    curr = os.path.dirname(os.path.abspath(__file__))
    while curr and curr != os.path.dirname(curr):
        if os.path.exists(os.path.join(curr, ".git")) or os.path.exists(os.path.join(curr, "circular_forms")):
            return curr
        curr = os.path.dirname(curr)
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

def load_env(env_path=None):
    """Load key-value pairs from .env file without external dependencies."""
    if env_path is None:
        root_dir = find_root_dir()
        env_path = os.path.join(root_dir, ".env")

    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip().strip("\"'")
                    if key not in os.environ:
                        os.environ[key] = val

load_env()

def is_english_query(text):
    """Detect if query is primarily in English using symmetric EN vs BM lexical scoring."""
    low = (text or "").strip().lower()
    if not low:
        return False

    bm_openers = ("apakah ", "bagaimana ", "berapakah ", "bilakah ", "siapakah ", "mengapakah ", "adakah ")
    if any(low.startswith(w) for w in bm_openers):
        return False

    en_openers = ("what ", "how ", "when ", "where ", "who ", "which ", "can ", "is ", "are ", "do ", "does ")
    if any(low.startswith(w) for w in en_openers):
        return True

    en_markers = {
        "what", "how", "when", "where", "who", "which", "can", "is", "are", "do", "does",
        "the", "for", "and", "with", "of", "in", "to", "on", "by", "under", "no",
        "requirement", "requirements", "claim", "claims", "form", "forms", "rules",
        "procedure", "procedures", "rate", "rates", "speaker", "external", "appoint",
        "appointment", "assistant", "research", "grant", "allowance", "process", "apply",
        "eligible", "eligibility", "guideline", "guidelines", "visiting", "scholar",
        "scholars", "emolument", "payment", "date", "dates", "bursar", "circular",
        "bachelor", "science", "information", "technology", "honours", "curriculum",
        "credit", "credits", "hours", "graduate", "graduation", "postgraduate",
        "undergraduate", "academic", "handbook", "calendar", "session", "practicum",
        "employer", "employers", "hosting", "student", "students", "corporate", "card",
        "advance", "settlement", "budget", "control", "expenditure", "saving", "measures",
        "checklist", "maximum", "funding", "ceiling", "duration", "core", "course",
        "courses", "hostel", "pet", "subsidy", "staff", "register", "project", "complete",
        "step", "active", "policy", "cashless", "disposal", "asset", "minor", "thesis",
    }
    bm_markers = {
        "apakah", "bagaimana", "berapakah", "bilakah", "siapakah", "mengapakah", "adakah",
        "syarat", "borang", "kadar", "bayaran", "elaun", "saguhati", "pelupusan",
        "permohonan", "prosedur", "garis", "panduan", "pekeliling", "struktur", "kursus",
        "pelajar", "staf", "pensyarah", "penceramah", "fasilitator", "sambilan", "untuk",
        "bagi", "dalam", "dengan", "yang", "dan", "atau", "kepada", "daripada", "di",
        "ke", "ini", "itu", "saya", "layak", "tuntutan", "pendaftaran", "pertukaran",
        "latihan", "industri", "praktikum", "pengijazahan", "tanpa", "tunai", "aset",
        "alih", "tiada", "kod", "pengenalan", "wajib", "lengkap", "geran", "penyelidikan",
        "masyarakat", "digital", "majikan", "sarjana", "muda", "kepujian", "sesi",
        "jamuan", "keraian", "persatuan", "dana", "balik", "pelaksanaan", "polisi",
    }

    words = re.findall(r"\b[a-zA-Z]+\b", low)
    en_score = sum(1 for w in words if w in en_markers)
    bm_score = sum(1 for w in words if w in bm_markers)
    return en_score > bm_score and en_score >= 1

def _strip_reasoning_tags(text: str) -> str:
    """Strip closed or unclosed <think>...</think> reasoning blocks emitted by reasoning models."""
    if not text:
        return ""
    cleaned = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"<think>[\s\S]*$", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


_LENTICULAR_CITATION_RE = re.compile(r"【([^】]{1,120})】")
_COMPACT_SOURCE_TAG_RE = re.compile(
    r"\[\s*sources?\s*(\d+)\s*(?:[†+:\-·,]\s*(?:(?:page|p\.?|muka\s*surat)\s*(\d+)|(\d+)\s*pages?|L\d+(?:[-–]L?\d+)?))?\s*\]",
    re.IGNORECASE,
)
_NUMERIC_DAGGER_SOURCE_RE = re.compile(
    r"\[\s*(\d+)(?::\d+)?\s*[†+]\s*sources?\s*\]",
    re.IGNORECASE,
)


def normalize_citation_tags(text: str) -> str:
    """Normalize Groq/OpenAI gpt-oss citation formats (【Source 2†Page 1】, [source2+1page]) to [Source 2, p. 1]."""
    if not text:
        return ""

    def _replace_lenticular(match: re.Match[str]) -> str:
        inner = match.group(1).strip()
        if not re.search(r"(?:\bsources?\b|\bpage\b|\bp\.?\s*\d+|\d+\s*[†+])", inner, re.IGNORECASE):
            return match.group(0)
        return f"[{inner}]"

    out = _LENTICULAR_CITATION_RE.sub(_replace_lenticular, text)
    # Separate directly adjacent citation brackets: "[Source 5][Source 6]" -> "[Source 5] [Source 6]"
    out = re.sub(r"\]\[", "] [", out)

    def _replace_compact(match: re.Match[str]) -> str:
        src_num = match.group(1)
        page_num = match.group(2) or match.group(3)
        if page_num:
            return f"[Source {src_num}, p. {page_num}]"
        return f"[Source {src_num}]"

    out = _COMPACT_SOURCE_TAG_RE.sub(_replace_compact, out)
    out = _NUMERIC_DAGGER_SOURCE_RE.sub(lambda m: f"[Source {m.group(1)}]", out)
    return out


_SOURCE_BRACKET_RE = re.compile(r"\[[^\]]*\bsources?\b[^\]]*\]", re.IGNORECASE)
_SOURCE_RANGE_RE = re.compile(r"\bsources?\s*(\d+)\s*[-–]\s*(\d+)", re.IGNORECASE)
_SOURCE_LIST_RE = re.compile(
    r"\bsources?\s*(\d+(?:\s*(?:,|&|\band\b|\bdan\b)\s*\d+)*)",
    re.IGNORECASE,
)
_SOURCE_SEP_RE = re.compile(r"\s*(?:,|&|\band\b|\bdan\b)\s*", re.IGNORECASE)

_ABSTENTION_PHRASES = (
    "no official uum document",
    "no official document",
    "no specific document",
    "not found in the database",
    "does not cover",
    "do not cover",
    "no policy in the database",
    "no matching official",
    "not available in the current",
    "only answer questions grounded in official uum documents",
    "tiada dokumen rasmi",
    "tiada dokumen khusus",
    "tiada maklumat rasmi",
    "tidak ditemui dalam pangkalan data",
    "tiada rekod rasmi",
    "tidak terdapat dalam pangkalan data",
    "hanya menjawab soalan berkaitan dokumen rasmi uum",
)


class Citation(TypedDict):
    """One cited (source, page) pair; source_index is 0-based into the retrieved sources."""

    n: int
    source_index: int
    page: int | None


_CITATION_PAGE_RE = re.compile(r"\b(?:pages?|p\.?|muka\s*surat)\s*(\d+)", re.IGNORECASE)


def _bracket_source_numbers(bracket: str) -> list[int]:
    """Source numbers named in one citation bracket, in order, without duplicates."""
    numbers: list[int] = []
    for m in _SOURCE_RANGE_RE.finditer(bracket):
        start, end = int(m.group(1)), int(m.group(2))
        if 1 <= start <= end and (end - start) <= 20:
            numbers.extend(range(start, end + 1))
    for m in _SOURCE_LIST_RE.finditer(bracket):
        for num_str in _SOURCE_SEP_RE.split(m.group(1)):
            num_str = num_str.strip()
            if num_str.isdigit():
                numbers.append(int(num_str))
    return list(dict.fromkeys(numbers))


def extract_citations(text: str, max_source: int | None = None) -> list[Citation]:
    """Parse [Source N] / [Source N, p. M] / [Sources 1, 3] / 【Source N†Page M】 citations.

    Returns one {"n", "source_index", "page"} entry per distinct (source, page) pair, in order of
    first appearance. `source_index` is 0-based; `page` is set only when a bracket names exactly one
    source and a page, otherwise None.
    """
    if not text:
        return []
    normalized = normalize_citation_tags(text)
    citations: list[Citation] = []
    seen: set[tuple[int, int | None]] = set()
    for bracket in _SOURCE_BRACKET_RE.findall(normalized):
        numbers = [
            n for n in _bracket_source_numbers(bracket) if n >= 1 and (max_source is None or n <= max_source)
        ]
        page_match = _CITATION_PAGE_RE.search(bracket)
        page = int(page_match.group(1)) if page_match and len(numbers) == 1 else None
        for n in numbers:
            if (n, page) in seen:
                continue
            seen.add((n, page))
            citations.append({"n": n, "source_index": n - 1, "page": page})
    return citations


def page_as_int(value: Any) -> int | None:
    """Return a page number as int ("4" and 4 both give 4), or None when missing or not numeric."""
    text = str(value).strip() if value is not None else ""
    return int(text) if text.isdigit() else None


_CANONICAL_PAGED_CITATION_RE = re.compile(r"\[Source (\d+), p\. (\d+)\]")


def reconcile_citation_pages(text: str, chunks: list[dict[str, Any]]) -> str:
    """Drop a cited page that contradicts the cited chunk's own page_number.

    "[Source 2, p. 9]" becomes "[Source 2]" when source 2 is on page 3, so the UI falls back to the
    chunk's real page. Pages are kept when they match, or when the chunk's page is unknown.
    """
    if not text:
        return ""

    def _check(match: re.Match[str]) -> str:
        n, cited_page = int(match.group(1)), int(match.group(2))
        if not 1 <= n <= len(chunks):
            return match.group(0)
        chunk_page = page_as_int(chunks[n - 1].get("page_number"))
        if chunk_page is None or chunk_page == cited_page:
            return match.group(0)
        return f"[Source {n}]"

    return _CANONICAL_PAGED_CITATION_RE.sub(_check, normalize_citation_tags(text))


def extract_cited_source_indices(text: str, max_source: int | None = None) -> list[int]:
    """Extract unique 1-based source indices cited in [Source N] / [Sources 1, 3] / 【Source N†Page M】 brackets."""
    return list(dict.fromkeys(c["n"] for c in extract_citations(text, max_source=max_source)))


def is_abstention_response(text: str, cited_indices: list[int] | None = None) -> bool:
    """Detect whether an LLM response abstains from answering due to missing/out-of-scope documents.

    When cited_indices is non-empty, only inspect the opening / Key Takeaway (Rumusan Utama)
    paragraph so minor caveats later in a grounded answer are not misclassified as abstentions.
    """
    if not text or not text.strip():
        return True
    if cited_indices:
        # Inspect only the opening paragraph / Key Takeaway before the first heading or blank-line break
        head = re.split(r"\n\s*\n|\n\s*#{1,4}\s+", text.strip(), maxsplit=1)[0][:500]
        target = head.lower()
    else:
        target = text.lower()
    return any(phrase in target for phrase in _ABSTENTION_PHRASES)


_MODEL_CACHE_TTL_SECONDS = 21600  # 6 hours
_QUOTA_COOLDOWN_SECONDS = 300  # 5 minutes cooldown after Gemini 429 when Groq can take over

_DEFAULT_GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash-lite",
]

_DEFAULT_GROQ_MODELS = [
    "openai/gpt-oss-120b",
    "qwen/qwen3.8-27b",
    "openai/gpt-oss-20b",
]

_GEMINI_EXCLUDE_SUBSTRINGS = (
    "tts", "image", "vision", "audio", "embedding",
    "robotics", "computer-use", "customtools", "nano-banana",
)

_GROQ_EXCLUDE_SUBSTRINGS = (
    "whisper", "guard", "safeguard", "orpheus", "tts",
    "playai", "embed", "rerank", "moderation", "allam",
)


def _rank_gemini_models(models_payload: list[dict[str, Any]], max_models: int = 3) -> list[str]:
    """Select up to max_models non-redundant latest Gemini flash/flash-lite chat models."""
    scored: list[tuple[tuple[int, int, int, int, int], str, bool]] = []
    seen: set[str] = set()
    for item in models_payload:
        methods = item.get("supportedGenerationMethods") or []
        if methods and "generateContent" not in methods:
            continue
        raw_name = str(item.get("name") or "")
        name = raw_name[7:] if raw_name.startswith("models/") else raw_name
        low = name.lower()
        if not low.startswith("gemini-") or low in seen:
            continue
        if any(bad in low for bad in _GEMINI_EXCLUDE_SUBSTRINGS):
            continue
        if "flash" not in low or low.endswith("-latest"):
            continue
        m = re.match(r"^gemini-(\d+)(?:\.(\d+))?-flash(-lite)?(?:-|$)", low)
        if not m:
            continue
        seen.add(low)
        major = int(m.group(1))
        minor = int(m.group(2) or 0)
        is_lite = bool(m.group(3))
        is_stable = 0 if any(tag in low for tag in ("preview", "exp", "alpha", "beta")) else 1
        # Prefer stable over preview, then higher version, then standard flash over flash-lite
        rank = (is_stable, major, minor, 0 if is_lite else 1, -len(low))
        scored.append((rank, name, is_lite))

    if not scored:
        return []

    scored.sort(key=lambda x: x[0], reverse=True)
    # Pick best standard flash + best flash-lite first so fallback spans tiers cleanly
    selected: list[str] = []
    best_std = next((name for _, name, is_lite in scored if not is_lite), None)
    best_lite = next((name for _, name, is_lite in scored if is_lite), None)
    for pick in (best_std, best_lite):
        if pick and pick not in selected:
            selected.append(pick)
    for _, name, _ in scored:
        if len(selected) >= max_models:
            break
        if name not in selected:
            selected.append(name)
    return selected[:max_models]


def _rank_groq_models(models_payload: list[dict[str, Any]], max_models: int = 3) -> list[str]:
    """Select up to max_models latest general-purpose Groq chat models."""
    scored: list[tuple[tuple[float, int], str]] = []
    seen: set[str] = set()
    for item in models_payload:
        mid = str(item.get("id") or "").strip()
        low = mid.lower()
        if not mid or low in seen:
            continue
        if any(bad in low for bad in _GROQ_EXCLUDE_SUBSTRINGS):
            continue
        seen.add(low)
        m = re.search(r"(\d+(?:\.\d+)?)b\b", low)
        param_b = float(m.group(1)) if m else 0.0
        created = int(item.get("created") or 0)
        scored.append(((param_b, created), mid))

    if not scored:
        return []
    scored.sort(key=lambda x: x[0], reverse=True)
    return [mid for _, mid in scored[:max_models]]


class AIProvider:
    def __init__(self):
        self.gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
        self.groq_key = os.environ.get("GROQ_API_KEY", "").strip()
        self.openrouter_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
        self.primary_provider = os.environ.get("AI_PRIMARY_PROVIDER", "gemini").strip().lower()
        self.gemini_model_override = os.environ.get("GEMINI_MODEL", "").strip()
        self.groq_model_override = os.environ.get("GROQ_MODEL", "").strip()
        self._model_lock = threading.Lock()
        self._gemini_models_cache: tuple[float, list[str]] | None = None
        self._groq_models_cache: tuple[float, list[str]] | None = None
        self._gemini_cooldown_until: float = 0.0
        # EMBEDDING_PROVIDER=ollama keeps document text on this machine (internal "brain").
        self.embedding_provider = os.environ.get("EMBEDDING_PROVIDER", "gemini").strip().lower()
        self.ollama_url = os.environ.get("OLLAMA_URL", "http://localhost:11434").strip().rstrip("/")
        self.ollama_embed_model = os.environ.get("OLLAMA_EMBED_MODEL", "nomic-embed-text").strip()
        self.ollama_chat_model = os.environ.get("OLLAMA_CHAT_MODEL", "llama3.1").strip()
        self.ollama_num_ctx = int(os.environ.get("OLLAMA_NUM_CTX", "8192"))
        self.ollama_timeout = float(os.environ.get("OLLAMA_TIMEOUT", "120"))
        # OLLAMA_FALLBACK=1: when every cloud provider fails, answer locally before the offline engine.
        self.ollama_fallback = os.environ.get("OLLAMA_FALLBACK", "").strip() == "1"

    def _live_embeddings(self) -> bool:
        return self.embedding_provider == "ollama" or bool(self.gemini_key)

    def _ollama_embed(self, texts, kind):
        """Embed texts with the local Ollama server; kind is 'query' or 'document'. None on failure."""
        # nomic-embed-text is trained with task prefixes; bge-m3 and others take raw text.
        prefix = f"search_{kind}: " if self.ollama_embed_model.startswith("nomic-embed-text") else ""
        payload = {"model": self.ollama_embed_model, "input": [prefix + t[:2048] for t in texts]}
        try:
            res = requests.post(f"{self.ollama_url}/api/embed", json=payload, timeout=300)
            if res.status_code == 200:
                embs = res.json().get("embeddings") or []
                if len(embs) == len(texts):
                    return embs
            logger.warning(f"Ollama embedding error {res.status_code}: {res.text[:120]}")
        except requests.RequestException as e:
            logger.warning(f"Ollama embedding failed: {e}")
        return None

    def _is_gemini_cooling_down(self) -> bool:
        with self._model_lock:
            return time.monotonic() < self._gemini_cooldown_until

    def _mark_gemini_quota_exceeded(self, seconds: float = _QUOTA_COOLDOWN_SECONDS) -> None:
        with self._model_lock:
            self._gemini_cooldown_until = time.monotonic() + seconds

    def _get_gemini_models(self, force_refresh: bool = False) -> list[str]:
        """Return prioritized active Gemini flash models using TTL-cached discovery + optional env override."""
        now = time.monotonic()
        discovered: list[str] = []
        with self._model_lock:
            if (
                not force_refresh
                and self._gemini_models_cache is not None
                and (now - self._gemini_models_cache[0]) < _MODEL_CACHE_TTL_SECONDS
            ):
                discovered = list(self._gemini_models_cache[1])

        if not discovered and self.gemini_key:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models?key={self.gemini_key}"
                res = requests.get(url, timeout=6)
                if res.status_code == 200:
                    ranked = _rank_gemini_models(res.json().get("models", []), max_models=3)
                    if ranked:
                        discovered = ranked
                        with self._model_lock:
                            self._gemini_models_cache = (time.monotonic(), list(ranked))
            except Exception as exc:
                logger.debug(f"Gemini model discovery skipped: {exc}")

        models = list(discovered) if discovered else list(_DEFAULT_GEMINI_MODELS)
        if self.gemini_model_override:
            models = [self.gemini_model_override] + [m for m in models if m != self.gemini_model_override]
        return models[:3]

    def _get_groq_models(self, force_refresh: bool = False) -> list[str]:
        """Return prioritized active Groq chat models using TTL-cached discovery + optional env override."""
        now = time.monotonic()
        discovered: list[str] = []
        with self._model_lock:
            if (
                not force_refresh
                and self._groq_models_cache is not None
                and (now - self._groq_models_cache[0]) < _MODEL_CACHE_TTL_SECONDS
            ):
                discovered = list(self._groq_models_cache[1])

        if not discovered and self.groq_key:
            try:
                res = requests.get(
                    "https://api.groq.com/openai/v1/models",
                    headers={"Authorization": f"Bearer {self.groq_key}"},
                    timeout=6,
                )
                if res.status_code == 200:
                    ranked = _rank_groq_models(res.json().get("data", []), max_models=3)
                    if ranked:
                        discovered = ranked
                        with self._model_lock:
                            self._groq_models_cache = (time.monotonic(), list(ranked))
            except Exception as exc:
                logger.debug(f"Groq model discovery skipped: {exc}")

        models = list(discovered) if discovered else list(_DEFAULT_GROQ_MODELS)
        if self.groq_model_override:
            models = [self.groq_model_override] + [m for m in models if m != self.groq_model_override]
        return models[:3]

    def get_embedding(self, text):
        """Return a 768-dim Gemini embedding.

        Without a Gemini key (offline dev) returns a deterministic hash pseudo-vector.
        With a key, returns None when every live call fails, so callers can drop the
        semantic signal instead of ranking on noise.
        """
        text = text.strip()
        if not text:
            return [0.0] * 768

        if self.embedding_provider == "ollama":
            embs = self._ollama_embed([text], "query")
            return embs[0] if embs else None

        # 1. Try Gemini embedding models
        if self.gemini_key:
            for model in ["gemini-embedding-001"]:
                try:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:embedContent?key={self.gemini_key}"
                    payload: dict[str, Any] = {
                        "model": f"models/{model}",
                        "outputDimensionality": 768,
                        "content": {"parts": [{"text": text[:2048]}]}
                    }
                    res = requests.post(url, json=payload, timeout=10)
                    if res.status_code == 200:
                        data = res.json()
                        values = data.get("embedding", {}).get("values", [])
                        if values:
                            return values
                except Exception as e:
                    logger.debug(f"Gemini embedding model {model} failed: {e}")
            logger.warning("Live Gemini embedding failed; semantic search disabled for this query.")
            return None

        # Offline dev mode only: deterministic pseudo-vector
        return self._generate_fallback_vector(text, dim=768)

    def batch_get_embeddings(self, texts, batch_size=50, delay=4.2):
        """Batch generate 768-dimensional vector embeddings using Google Gemini with rate-limiting."""
        if not texts:
            return []

        if self.embedding_provider == "ollama":
            out: list[list[float]] = []
            for start in range(0, len(texts), batch_size):
                batch = texts[start:start + batch_size]
                # Zero vectors on failure: scored 0 and re-embedded by the next ingestion run.
                out.extend(self._ollama_embed(batch, "document") or [[0.0] * 768 for _ in batch])
            return out

        if not self.gemini_key:
            return [self._generate_fallback_vector(t, dim=768) for t in texts]

        all_embeddings = []
        total_batches = (len(texts) + batch_size - 1) // batch_size

        for b_idx in range(total_batches):
            start = b_idx * batch_size
            batch = texts[start:start + batch_size]
            batch_reqs = []
            for t in batch:
                batch_reqs.append({
                    "model": "models/gemini-embedding-001",
                    "outputDimensionality": 768,
                    "content": {"parts": [{"text": t[:2048] if t.strip() else "UUM Pekeliling"}]}
                })

            payload: dict[str, Any] = {"requests": batch_reqs}
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:batchEmbedContents?key={self.gemini_key}"

            max_retries = 4
            success = False
            for attempt in range(max_retries):
                try:
                    res = requests.post(url, json=payload, timeout=40)
                    if res.status_code == 200:
                        embs = res.json().get("embeddings", [])
                        for e in embs:
                            all_embeddings.append(e.get("values", []))
                        success = True
                        break
                    elif res.status_code == 429:
                        wait_time = 8 * (attempt + 1)
                        logger.warning(f"Rate limited (429) on batch {b_idx + 1}/{total_batches}. Waiting {wait_time}s before retry...")
                        time.sleep(wait_time)
                    else:
                        logger.warning(f"Batch embedding error {res.status_code}: {res.text[:120]}")
                        break
                except Exception as e:
                    logger.warning(f"Batch embedding attempt {attempt + 1} failed: {e}")
                    time.sleep(3)

            if not success:
                # Zero vectors score 0 in search and are re-embedded by the next ingestion run.
                logger.warning(f"Embedding failed for batch {b_idx + 1}; storing zero vectors to retry next run")
                for _ in batch:
                    all_embeddings.append([0.0] * 768)

            if delay > 0 and b_idx + 1 < total_batches:
                time.sleep(delay)

        return all_embeddings

    def require_working_embeddings(self):
        """Raise before a forced re-embed if the configured embedding model cannot embed one probe text."""
        if self.get_embedding("UUM embedding probe") is None:
            model = self.ollama_embed_model if self.embedding_provider == "ollama" else "gemini-embedding-001"
            raise RuntimeError(
                f"Embedding model {model} ({self.embedding_provider}) is unavailable; "
                "refusing to --force-reembed and overwrite existing vectors."
            )

    def needs_embedding(self, cached, embed_input):
        """True when a cached vector is missing, all-zero, or (with a live key) a hash pseudo-vector."""
        if not cached or not any(cached):
            return True
        if not self._live_embeddings():
            return False
        fake = self._generate_fallback_vector(embed_input, dim=len(cached))
        return all(abs(a - b) < 1e-6 for a, b in zip(cached, fake, strict=True))

    def _generate_fallback_vector(self, text, dim=768):
        """Creates a normalized pseudo-hash vector for offline development when no API key is present."""
        import hashlib
        import math
        vec = []
        for i in range(dim):
            h = hashlib.sha256(f"{text}_{i}".encode("utf-8")).hexdigest()
            val = (int(h[:6], 16) / 0xFFFFFF) * 2 - 1
            vec.append(val)
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def generate_chat_response(self, user_query, retrieved_chunks, system_prompt=None, conversation=None, form_context=None):
        """Generate response with primary provider and automatic failover.

        conversation: optional (previous_question, previous_answer) for a genuine follow-up.
        form_context: optional short text naming the form and section the user is filling in.
        """
        is_en = is_english_query(user_query)

        context_blocks = []
        for idx, chk in enumerate(retrieved_chunks, 1):
            ref = chk.get("circular_ref_no", "UUM Circular")
            title = (chk.get("title") or "").strip()
            dept = chk.get("department", "UUM")
            status = chk.get("status") or "Active"
            session = (chk.get("academic_session") or "").strip()
            page = chk.get("page_number", "N/A")
            heading = chk.get("section_heading", "Clause")
            body = chk.get("chunk_text", "")
            forms = chk.get("required_forms", "-")
            title_part = f" | Title: {title}" if title and title.lower() != str(ref).strip().lower() else ""
            session_part = f" | Session: {session}" if session else ""
            context_blocks.append(
                f"[Source {idx}]: {ref}{title_part} ({dept}) | Status: {status}{session_part} | Section: {heading} | Page: {page}\n"
                f"Required Forms: {forms}\n"
                f"Excerpt: {body}\n"
            )
        context_str = "\n".join(context_blocks)

        if is_en:
            default_system = (
                "You are the official UUM Document & Academic Intelligence Assistant (Universiti Utara Malaysia).\n"
                "Your role is to assist UUM students, faculty members, researchers, and administrative staff with university academic regulations, degree requirements, college handbooks, student/staff forms, and administrative/financial circulars.\n"
                "CRITICAL MANDATORY INSTRUCTIONS:\n"
                "1. LANGUAGE & PLAIN CLARITY: The user has asked their question in ENGLISH. You MUST provide your entire response in 100% fluent, plain, easy-to-understand ENGLISH (avoid dense bureaucratic legalese). Preserve official Malaysian circular titles, reference numbers, and form codes in their official names (e.g., 'Pekeliling Bendahari Bil. 8/2025', 'Borang RMC 008', 'KEW.PA-19', 'HEA-BORANG-MINOR').\n"
                "2. CONDITIONAL SYNTHESIS STRUCTURE:\n"
                "   - Always start with a '**Key Takeaway:**' paragraph answering the user's question directly.\n"
                "   - Follow with clear thematic headings (markdown ###) and concise bulleted/numbered lists (each item on its own line) strictly grounded in the retrieved sources.\n"
                "   - Include '**Step-by-Step Procedure Workflow**' ONLY if the retrieved sources explicitly state actionable procedural steps. NEVER invent generic administrative steps (such as 'check bank status' or 'contact dean') when the retrieved sources are purely informational (e.g., payment schedules, credit tables, or rates) or when abstaining.\n"
                "   - Include '**Mandatory Forms & Documents Checklist**' ONLY if official forms or supporting documents are explicitly mentioned in the retrieved sources.\n"
                "3. INLINE CITATION TAGS: Whenever you state a rule, rate, date, requirement, or form, place the exact tag `[Source 1]` or `[Source 1, p. 2]` inline immediately after the statement (using plain square brackets ONLY — NEVER use `【...】`, `†`, or `+` symbols).\n"
                "4. STRICT FACTUAL GROUNDING & CLEAN ABSTENTION:\n"
                "   - Rely strictly on the provided Active sources. Do NOT extrapolate unrelated circulars (e.g., do not apply general vehicle/tax/student-pass documents to an unrelated policy question).\n"
                "   - If the retrieved sources do NOT cover the specific policy, subsidy, benefit, or form asked about, output ONLY '**Key Takeaway:**' clearly stating that no official UUM document in the database covers that topic, optionally name the relevant UUM office to check with in one sentence, and OMIT any workflow, form checklist, or citations to unrelated documents.\n"
                "   - When the retrieved sources DO provide a complete, self-contained answer, give the exact steps, codes, and dates directly without appending unnecessary 'please contact the PTJ' disclaimers.\n"
                "5. CLARIFICATION ON AMBIGUOUS CONTEXT: If the user's question depends on missing context—such as their specific degree programme/school (CAS/COB/COLGIS), study level and intake session/cohort, applicant role (staff/speaker/student/GRA), specific grant/allowance scheme, or official travel claim parameters (staff SSPA/SSM grade, transport mode and round-trip distance in km, hotel receipt vs. lodging, and whether meals are provided by the organizer)—do NOT silently assume one profile, programme, or grant scheme. State clearly in '**Key Takeaway:**' that the answer varies by that missing context, ask a concise 1-sentence clarifying question (ending with '?'), and briefly summarize the active baseline options shown in the retrieved sources. Put the clarifying question in the '**Key Takeaway:**' paragraph as its own sentence. Examples of the expected shape (placeholders, not real figures):\n"
                "   - Q: 'How many credit hours do I need to graduate?' -> '**Key Takeaway:** The total depends on your programme and intake session: <Programme A> requires <N> credit hours [Source 1], while <Programme B> requires <M> [Source 2]. Which programme and intake session are you in?'\n"
                "   - Q: 'How much allowance can I claim?' -> '**Key Takeaway:** Rates differ by your role and the type of claim (travel, speaker fee, meals) [Source 1]. Are you claiming as academic staff, administrative staff, a part-time speaker, or a student/GRA, and for which type of claim?'\n"
                "   - Exception: if the sources show one form that is used university-wide (even when it is filed under several schools), answer directly and do NOT ask which school or college the user is from. Only ask when the sources show genuinely different forms or rules per school.\n"
                "6. OUT-OF-SCOPE GUARDRAIL: If the question is completely unrelated to UUM (e.g., '2+2', general coding, weather, trivia), immediately state in '**Key Takeaway:**' that you only answer questions grounded in official UUM documents and circulars.\n"
                "7. STEP-BY-STEP CALCULATIONS & DOMESTIC MALAYSIA SCOPE: When the user asks to calculate a claim, mileage, lodging, hotel, or meal allowance, use ONLY the rates in the active cited circular, map any SSM grade to its SSPA equivalent if shown in Lampiran A, split tiered mileage cleanly (first 500 km vs 501 km and above), and show each arithmetic line item and final RM total. Peninsular Malaysia (Semenanjung Malaysia), Sabah, Sarawak, and WP Labuan are ALL domestic travel within Malaysia ('Dalam Negeri') using Lampiran D; Lampiran E ('Luar Negeri') applies strictly to international travel outside Malaysia."
            )
            context_header = "=== OFFICIAL UUM CIRCULAR & ACADEMIC SOURCES ==="
            query_header = "=== USER QUESTION ==="
            response_header = "=== COMPREHENSIVE ANSWER & CHECKLIST ==="
            conversation_header = "=== CONVERSATION SO FAR ==="
            form_header = "=== FORM BEING FILLED ===\n(The user is filling in this official form. Answer for this form and section.)"
            clarify_reminder = "(Before answering: if the sources give different answers for different programmes, roles, grant schemes or travel details and the question does not say which one applies, follow rule 5 and ask which one.)"
            previous_labels = ("Previous question", "Your previous answer")
        else:
            default_system = (
                "Anda ialah Pembantu Pintar Dokumen & Pekeliling Akademik Universiti Utara Malaysia (UUM Document Intelligence Assistant).\n"
                "Tugas anda adalah membantu pelajar, staf, pensyarah, dan penyelidik UUM memahami peraturan akademik kolej, struktur program, buku panduan, borang pengajian, serta pekeliling pentadbiran dan kewangan.\n"
                "ARAHAN KETAT:\n"
                "1. KEPERLUAN BAHASA & KEJELASAN: Pengguna telah bertanya dalam BAHASA MELAYU. Anda WAJIB menjawab keseluruhan respon dalam 100% Bahasa Melayu yang jelas, ringkas, dan mudah difahami (elakkan mencampur ayat Bahasa Inggeris kecuali bagi tajuk rasmi dokumen, nombor rujukan pekeliling, dan kod borang seperti 'Pekeliling Bendahari Bil. 8/2025', 'Borang RMC 008', 'KEW.PA-19').\n"
                "2. STRUKTUR SINTESIS BERSYARAT:\n"
                "   - Mulakan dengan perenggan '**Rumusan Utama:**' yang menjawab soalan pengguna secara terus.\n"
                "   - Susuli dengan sub-tajuk (format markdown ###) dan senarai bernombor atau 'bullet' (setiap item pada baris baharu) yang berpaksikan sepenuhnya kepada sumber rujukan.\n"
                "   - Sertakan '**Senarai Semak Prosedur**' HANYA jika sumber rujukan benar-benar menyatakan langkah prosedur. JANGAN reka langkah pentadbiran generik apabila sumber hanya mengandungi jadual, kadar, struktur kredit, atau apabila maklumat tiada dalam pangkalan data.\n"
                "   - Sertakan '**Senarai Borang Wajib**' HANYA jika borang atau dokumen sokongan rasmi dinyatakan secara jelas dalam sumber rujukan.\n"
                "3. TAG PETIKAN INLINE: Setiap kali anda menyatakan syarat, kadar, tarikh, atau peraturan, wajib letakkan tag `[Source 1]` atau `[Source 1, p. 2]` secara inline (gunakan kurungan segi empat biasa SAHAJA — JANGAN guna simbol `【...】`, `†`, atau `+`).\n"
                "4. KETEPATAN FAKTA & PENOLAKAN BERSIH (ABSTENTION):\n"
                "   - Gunakan sumber Aktif yang disediakan sahaja. JANGAN kaitkan pekeliling yang tidak berkenaan (contohnya jangan guna pekeliling cukai/kad kredit/yuran am untuk menjawab soalan dasar yang berbeza).\n"
                "   - Jika sumber rujukan TIDAK mengandungi dasar, prosedur, atau borang khusus yang ditanya, tulis '**Rumusan Utama:**' sahaja untuk menyatakan dengan jelas bahawa tiada dokumen rasmi UUM ditemui dalam pangkalan data bagi perkara tersebut, cadangkan pejabat/PTJ berkaitan dalam satu ayat ringkas, dan JANGAN sertakan senarai semak prosedur atau borang rekaan.\n"
                "   - Apabila sumber rujukan sudah mencukupi dan lengkap, berikan jawapan terus berserta kod borang dan nombor pekeliling tanpa menambah ayat umum 'sila hubungi PTJ' yang tidak perlu.\n"
                "5. PENJELASAN BAGI SOALAN KABUR / KURANG KONTEKS: Jika jawapan bergantung kepada maklumat yang tidak dinyatakan oleh pengguna—seperti program pengajian/pusat pengajian, tahap pengajian dan sesi kemasukan (kohort), kategori pemohon (staf akademik, pentadbiran, penceramah sambilan, atau pelajar/GRA), skim geran/jenis elaun, atau butiran tuntutan perjalanan rasmi (gred SSPA/SSM, mod pengangkutan serta jarak pergi-balik dalam km, penginapan hotel beresit atau lojing, dan sama ada makan disediakan oleh penganjur)—JANGAN buat andaian satu kategori sahaja. Nyatakan dengan jelas dalam '**Rumusan Utama:**' bahawa kadar/jumlah berbeza mengikut konteks tersebut, ajukan satu soalan penjelasan yang ringkas (diakhiri tanda '?'), dan ringkaskan kadar asas terkini yang terdapat dalam sumber. Letakkan soalan penjelasan dalam perenggan '**Rumusan Utama:**' sebagai ayat tersendiri. Contoh bentuk jawapan (pemegang tempat, bukan angka sebenar):\n"
                "   - S: 'Berapa jam kredit untuk bergraduat?' -> '**Rumusan Utama:** Jumlahnya bergantung kepada program dan sesi kemasukan anda: <Program A> memerlukan <N> jam kredit [Source 1], manakala <Program B> memerlukan <M> [Source 2]. Apakah program dan sesi kemasukan anda?'\n"
                "   - S: 'Berapa kadar elaun yang saya boleh tuntut?' -> '**Rumusan Utama:** Kadar berbeza mengikut kategori anda dan jenis tuntutan (perjalanan, saguhati penceramah, makan) [Source 1]. Adakah anda staf akademik, staf pentadbiran, penceramah sambilan, atau pelajar/GRA, dan apakah jenis tuntutan tersebut?'\n"
                "   - Pengecualian: jika sumber menunjukkan satu borang yang digunakan di seluruh universiti (walaupun disimpan di beberapa pusat pengajian), jawab terus dan JANGAN tanya pusat pengajian atau kolej pengguna. Tanya hanya jika sumber menunjukkan borang atau peraturan yang benar-benar berbeza mengikut pusat pengajian.\n"
                "6. KAWALAN SKOP: Jika soalan tiada kaitan langsung dengan UUM (contohnya '2+2', pengaturcaraan, pengetahuan am), nyatakan terus dalam '**Rumusan Utama:**' bahawa anda hanya menjawab soalan berkaitan dokumen rasmi UUM sahaja.\n"
                "7. PENGIRAAN LANGKAH DEMI LANGKAH & SKOP DALAM NEGERI: Apabila pengguna meminta pengiraan tuntutan, perbatuan, lojing, hotel, atau elaun makan, gunakan kadar dalam pekeliling aktif yang dipetik sahaja, padankan gred SSM kepada gred SSPA jika dinyatakan dalam Lampiran A, pecahkan kiraan jarak bertingkat (500 km pertama dan 501 km seterusnya), dan tunjukkan setiap baris kiraan serta jumlah akhir dalam RM. Semenanjung Malaysia, Sabah, Sarawak, dan WP Labuan semuanya ialah perjalanan Dalam Negeri di Malaysia yang menggunakan Lampiran D; Lampiran E ('Luar Negeri') hanya untuk perjalanan antarabangsa ke luar Malaysia."
            )
            context_header = "=== SUMBER RUJUKAN RASMI UUM ==="
            query_header = "=== SOALAN PENGGUNA ==="
            response_header = "=== JAWAPAN & SENARAI SEMAK LENGKAP ==="
            conversation_header = "=== PERBUALAN SEBELUM INI ==="
            form_header = "=== BORANG YANG SEDANG DIISI ===\n(Pengguna sedang mengisi borang rasmi ini. Jawab untuk borang dan bahagian ini.)"
            clarify_reminder = "(Sebelum menjawab: jika sumber memberi jawapan berbeza mengikut program, kategori pemohon, skim geran atau butiran perjalanan dan soalan tidak menyatakan yang mana, ikut arahan 5 dan tanya yang mana satu.)"
            previous_labels = ("Soalan sebelum ini", "Jawapan anda sebelum ini")

        sys_instruction = system_prompt or default_system

        conversation_str = ""
        if conversation:
            prev_question, prev_answer = conversation
            conversation_str = (
                f"{conversation_header}\n"
                f"{previous_labels[0]}: {prev_question}\n"
                f"{previous_labels[1]}: {prev_answer}\n\n"
            )

        form_str = f"{form_header}\n{form_context}\n\n" if form_context else ""

        user_prompt = (
            f"{form_str}"
            f"{conversation_str}"
            f"{context_header}\n"
            f"{context_str}\n\n"
            f"{query_header}\n"
            f"{user_query}\n"
            f"{clarify_reminder}\n\n"
            f"{response_header}"
        )
        full_prompt = f"{sys_instruction}\n\n{user_prompt}"

        # Internal mode: answer locally; on failure use the offline engine, never a cloud API.
        if self.primary_provider == "ollama":
            res_text = self._call_ollama(sys_instruction, user_prompt)
            if res_text:
                return res_text, f"Ollama ({self.ollama_chat_model})"
            return self._extractive_fallback(user_query, retrieved_chunks)

        # Explicit Groq-first mode via AI_PRIMARY_PROVIDER=groq
        if self.primary_provider == "groq" and self.groq_key:
            res_text, model_used = self._call_groq(sys_instruction, user_prompt)
            if res_text:
                return res_text, f"Groq Cloud ({model_used})"
            if self.gemini_key:
                res_text, model_used = self._call_gemini(full_prompt, handoff_on_429=False)
                if res_text:
                    return res_text, f"Google Gemini ({model_used})"
        else:
            # 1. Try Gemini (unless cooling down after a 429 quota/token limit with Groq available)
            gemini_handed_off = False
            if self.gemini_key:
                if self.groq_key and self._is_gemini_cooling_down():
                    gemini_handed_off = True
                    logger.info("Gemini in quota cooldown — routing directly to Groq Cloud.")
                else:
                    res_text, model_used = self._call_gemini(full_prompt, handoff_on_429=bool(self.groq_key))
                    if res_text:
                        return res_text, f"Google Gemini ({model_used})"
                    if self.groq_key and self._is_gemini_cooling_down():
                        gemini_handed_off = True

            # 2. Groq Takeover (automatic on Gemini 429/quota limit or Gemini failure)
            if self.groq_key:
                res_text, model_used = self._call_groq(sys_instruction, user_prompt)
                if res_text:
                    return res_text, f"Groq Cloud ({model_used})"

            # 2b. If Groq also failed after a Gemini 429 handoff, try remaining Gemini models (e.g., flash-lite)
            if gemini_handed_off and self.gemini_key:
                res_text, model_used = self._call_gemini(full_prompt, handoff_on_429=False)
                if res_text:
                    return res_text, f"Google Gemini ({model_used})"

        # 3. Try OpenRouter
        if self.openrouter_key:
            res_text = self._call_openrouter(sys_instruction, user_prompt)
            if res_text:
                return res_text, f"OpenRouter ({OPENROUTER_MODEL})"

        # 4. Local Ollama model, so a cloud outage still gets a written answer
        if self.ollama_fallback:
            res_text = self._call_ollama(sys_instruction, user_prompt)
            if res_text:
                return res_text, f"Ollama ({self.ollama_chat_model})"

        # 5. Fallback Extractive Synthesizer (when no API key configured yet)
        return self._extractive_fallback(user_query, retrieved_chunks)

    def _call_gemini(self, prompt, handoff_on_429: bool = False):
        models = self._get_gemini_models()
        tried: set[str] = set()
        refreshed = False
        idx = 0
        while idx < len(models):
            model = models[idx]
            idx += 1
            if model in tried:
                continue
            tried.add(model)
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self.gemini_key}"
                gen_config: dict[str, Any] = {"temperature": 0.2, "maxOutputTokens": 8192}
                if "2.5" in model:
                    gen_config["thinkingConfig"] = {"thinkingBudget": 0}
                payload: dict[str, Any] = {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": gen_config
                }
                res = requests.post(url, json=payload, timeout=15)
                if res.status_code == 200:
                    data = res.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        text_parts = [p.get("text", "") for p in parts if not p.get("thought", False)]
                        full_text = normalize_citation_tags(_strip_reasoning_tags("".join(text_parts)))
                        if len(full_text) >= 60:
                            return full_text, model
                        logger.warning(f"Gemini ({model}) returned empty/short response; failing over.")
                elif res.status_code == 429:
                    if handoff_on_429:
                        self._mark_gemini_quota_exceeded()
                        logger.warning(
                            f"Gemini API ({model}) status 429 (quota/token limit) — "
                            f"cooling down {_QUOTA_COOLDOWN_SECONDS}s and handing off to Groq Cloud."
                        )
                        return None, ""
                    logger.warning(f"Gemini API ({model}) status 429: {res.text[:120]}")
                elif res.status_code == 404:
                    logger.warning(f"Gemini model '{model}' returned 404; refreshing discovered models.")
                    if not refreshed:
                        refreshed = True
                        for fresh in self._get_gemini_models(force_refresh=True):
                            if fresh not in tried and fresh not in models:
                                models.append(fresh)
                    continue
                else:
                    logger.warning(f"Gemini API ({model}) status {res.status_code}: {res.text[:120]}")
            except Exception as e:
                logger.warning(f"Gemini call to {model} failed: {e}")
        return None, ""

    def _call_groq(self, system_prompt, user_content):
        models = self._get_groq_models()
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.groq_key}", "Content-Type": "application/json"}
        tried: set[str] = set()
        refreshed = False
        idx = 0
        while idx < len(models):
            model = models[idx]
            idx += 1
            if model in tried:
                continue
            tried.add(model)
            try:
                payload: dict[str, Any] = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_content},
                    ],
                    "temperature": 0.2,
                    "max_tokens": 6144,
                }
                res = requests.post(url, json=payload, headers=headers, timeout=18)
                if res.status_code == 200:
                    data = res.json()
                    raw_content = data.get("choices", [{}])[0].get("message", {}).get("content") or ""
                    cleaned = normalize_citation_tags(_strip_reasoning_tags(raw_content))
                    if len(cleaned) >= 40:
                        return cleaned, model
                    logger.warning(f"Groq ({model}) returned empty/short output after reasoning strip; failing over.")
                elif res.status_code == 404:
                    logger.warning(f"Groq model '{model}' returned 404; refreshing discovered models.")
                    if not refreshed:
                        refreshed = True
                        for fresh in self._get_groq_models(force_refresh=True):
                            if fresh not in tried and fresh not in models:
                                models.append(fresh)
                    continue
                else:
                    logger.warning(f"Groq API ({model}) returned status {res.status_code}: {res.text[:120]}")
            except Exception as e:
                logger.warning(f"Groq call to {model} failed: {e}")
        return None, ""

    def _call_ollama(self, system_prompt, user_content):
        """Answer with the local Ollama chat model. Returns None on failure."""
        payload: dict[str, Any] = {
            "model": self.ollama_chat_model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            # The default context window would silently truncate the ~5k-token prompt.
            "options": {"num_ctx": self.ollama_num_ctx, "temperature": 0.2},
            # Keep the model in VRAM between questions; a cold load adds several seconds.
            "keep_alive": "30m",
            # Thinking models (qwen3) would spend the timeout reasoning; RAG answers don't need it.
            "think": False,
        }
        try:
            # Short connect timeout: an unreachable host must not stall the request for the whole read budget.
            res = requests.post(f"{self.ollama_url}/api/chat", json=payload, timeout=(3, self.ollama_timeout))
            if res.status_code == 200:
                content = (res.json().get("message") or {}).get("content") or ""
                cleaned = normalize_citation_tags(_strip_reasoning_tags(content))
                if len(cleaned) >= 40:
                    return cleaned
                logger.warning(f"Ollama ({self.ollama_chat_model}) returned empty/short output.")
            else:
                logger.warning(f"Ollama chat returned status {res.status_code}: {res.text[:120]}")
        except requests.RequestException as e:
            logger.warning(f"Ollama chat failed: {e}")
        return None

    def complete_json(self, system_prompt: str, user_content: str, images: list[bytes] | None = None) -> dict[str, Any] | None:
        """Return a JSON object from Gemini, then Groq; None when every model fails or replies with non-JSON.

        images (PNG bytes) are sent to Gemini only; Groq is skipped for image requests.
        Internal mode (AI_PRIMARY_PROVIDER=ollama) returns None: forms must not leave the machine.
        """
        if self.primary_provider == "ollama":
            return None
        # Raw text on purpose: normalize_citation_tags would rewrite bracketed numbers inside the JSON.
        attempts: list[tuple[str, str, dict[str, Any], dict[str, str]]] = []
        if self.gemini_key:
            for model in self._get_gemini_models():
                attempts.append((
                    model,
                    # Key in a header, not the URL: requests puts the URL into exception text that gets logged.
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    {
                        "systemInstruction": {"parts": [{"text": system_prompt}]},
                        "contents": [{"parts": [
                            *({"inline_data": {"mime_type": "image/png", "data": base64.b64encode(img).decode()}} for img in images or []),
                            {"text": user_content},
                        ]}],
                        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 8192, "responseMimeType": "application/json"},
                    },
                    {"x-goog-api-key": self.gemini_key},
                ))
        if self.groq_key and not images:
            for model in self._get_groq_models():
                attempts.append((
                    model,
                    "https://api.groq.com/openai/v1/chat/completions",
                    {
                        "model": model,
                        "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_content}],
                        "temperature": 0.1,
                        "max_tokens": 6144,
                        "response_format": {"type": "json_object"},
                    },
                    {"Authorization": f"Bearer {self.groq_key}"},
                ))
        for model, url, payload, headers in attempts:
            try:
                res = requests.post(url, json=payload, headers=headers, timeout=90 if images else 60)
                if res.status_code != 200:
                    logger.warning(f"JSON completion ({model}) status {res.status_code}: {res.text[:120]}")
                    continue
                data = res.json()
                if "candidates" in data:
                    parts = (data["candidates"][0].get("content") or {}).get("parts") or []
                    text = "".join(p.get("text", "") for p in parts if not p.get("thought", False))
                else:
                    text = data["choices"][0]["message"]["content"] or ""
                parsed = json.loads(_strip_reasoning_tags(text))
                if isinstance(parsed, dict):
                    return parsed
            except (requests.RequestException, ValueError, KeyError, IndexError) as e:
                logger.warning(f"JSON completion ({model}) failed: {e}")
        return None

    def _call_openrouter(self, system_prompt, user_content):
        try:
            url = "https://openrouter.ai/api/v1/chat/completions"
            headers = {"Authorization": f"Bearer {self.openrouter_key}", "Content-Type": "application/json"}
            payload: dict[str, Any] = {
                "model": OPENROUTER_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content}
                ],
                "temperature": 0.2
            }
            res = requests.post(url, json=payload, headers=headers, timeout=25)
            if res.status_code == 200:
                data = res.json()
                return normalize_citation_tags(_strip_reasoning_tags(data["choices"][0]["message"]["content"]))
        except Exception as e:
            logger.warning(f"OpenRouter call failed: {e}")
        return None

    def _extractive_fallback(self, query, chunks):
        """Structured extractive answer when no external AI API key is configured in .env."""
        is_en = is_english_query(query)
        if is_en:
            lines = [
                "### UUM Circular & Form Summary (Extractive Index Mode)",
                "",
                "> **Note**: Showing direct excerpts from official UUM documents (AI summary service is currently offline).",
                "",
                "Based on the UUM Circular & Form database, here are the most relevant references for your query:",
                ""
            ]
            for idx, chk in enumerate(chunks, 1):
                ref = chk.get("circular_ref_no", "UUM Circular")
                dept = chk.get("department", "UUM")
                heading = chk.get("section_heading", "Clause")
                page = chk.get("page_number", "1")
                text = chk.get("chunk_text", "").strip()
                forms = chk.get("required_forms", "-")

                lines.append(f"#### {idx}. {ref} ({dept})")
                lines.append(f"- **Section / Title**: {heading}")
                lines.append(f"- **Page Number**: {page}")
                if forms and forms != "-":
                    lines.append(f"- **Related Forms**: `{forms}`")
                lines.append(f"- **Circular Excerpt**: *\"{text[:250]}...\"*")
                lines.append("")
        else:
            lines = [
                "### Ringkasan Maklumat Pekeliling & Borang UUM (Extractive Index Mode)",
                "",
                "> **Perhatian**: Memaparkan petikan terus daripada dokumen rasmi UUM (perkhidmatan ringkasan AI sedang tidak tersedia).",
                "",
                "Berdasarkan pangkalan data Pekeliling dan Borang UUM, berikut ialah rujukan yang paling relevan bagi carian anda:",
                ""
            ]
            for idx, chk in enumerate(chunks, 1):
                ref = chk.get("circular_ref_no", "UUM Circular")
                dept = chk.get("department", "UUM")
                heading = chk.get("section_heading", "Clause")
                page = chk.get("page_number", "1")
                text = chk.get("chunk_text", "").strip()
                forms = chk.get("required_forms", "-")

                lines.append(f"#### {idx}. {ref} ({dept})")
                lines.append(f"- **Seksyen/Tajuk**: {heading}")
                lines.append(f"- **Muka Surat**: {page}")
                if forms and forms != "-":
                    lines.append(f"- **Borang Berkaitan**: `{forms}`")
                lines.append(f"- **Petikan Pekeliling**: *\"{text[:250]}...\"*")
                lines.append("")

        return "\n".join(lines), OFFLINE_PROVIDER_NAME

