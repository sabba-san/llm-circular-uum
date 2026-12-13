"""
UUM Experts (https://experts.uum.edu.my) Directory & Profile Client.

Provides UI-agnostic, stdlib-only search and profile retrieval for UUM academic staff
to auto-populate Grant Application Forms (Name, Staff ID / No.Per., School, Position,
Contact Details, Co-Researchers, 3-Year Research Grants, and Academic Publications).

Security invariants:
- Strictly pinned to `https://experts.uum.edu.my` (never fetches user-supplied URLs).
- Enforces numeric validation on `nopkj` (Staff ID) and explicit socket timeouts.
- Zero fabrication: fields absent on UUM Experts (e.g., Grant End Date / Status) stay empty.
"""

from __future__ import annotations

import datetime
import html
import logging
import os
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

logger = logging.getLogger(__name__)

UUM_EXPERT_BASE_URL = "https://experts.uum.edu.my"
DEFAULT_TIMEOUT_SECONDS = 15.0
_CACHE_TTL_SECONDS = 900.0
_CACHE_MAX_SIZE = 128
_INTERMEDIATE_CA_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "certs",
    "geotrust_tls_rsa_ca_g1.pem",
)

_STAFF_ID_RE = re.compile(r"^\d{1,10}$")
_CACHE: dict[str, tuple[float, Any]] = {}
_SSL_CONTEXT: ssl.SSLContext | None = None


def _build_ssl_context() -> ssl.SSLContext:
    """Build a strictly verified TLS context supplemented with GeoTrust TLS RSA CA G1.

    experts.uum.edu.my currently sends an unrelated intermediate cert in its TLS handshake
    instead of GeoTrust TLS RSA CA G1 (which chains to DigiCert Global Root G2). Loading
    the missing public intermediate preserves full CERT_REQUIRED + hostname verification.
    """
    global _SSL_CONTEXT
    if _SSL_CONTEXT is not None:
        return _SSL_CONTEXT

    ctx = ssl.create_default_context()
    ctx.check_hostname = True
    ctx.verify_mode = ssl.CERT_REQUIRED
    if os.path.isfile(_INTERMEDIATE_CA_PATH):
        ctx.load_verify_locations(cafile=_INTERMEDIATE_CA_PATH)
    _SSL_CONTEXT = ctx
    return ctx


class UUMExpertsError(RuntimeError):
    """Raised when experts.uum.edu.my cannot be reached or returns an invalid response."""


def clear_uum_experts_cache() -> None:
    """Clear in-memory UUM Experts lookup cache (used in tests and manual refreshes)."""
    _CACHE.clear()


def _cache_get(key: str) -> Any | None:
    entry = _CACHE.get(key)
    if entry is None:
        return None
    expires_at, payload = entry
    if time.monotonic() > expires_at:
        _CACHE.pop(key, None)
        return None
    return payload


def _cache_set(key: str, payload: Any) -> None:
    if len(_CACHE) >= _CACHE_MAX_SIZE:
        oldest_key = next(iter(_CACHE))
        _CACHE.pop(oldest_key, None)
    _CACHE[key] = (time.monotonic() + _CACHE_TTL_SECONDS, payload)


def _fetch_expert_html(rel_path_and_query: str, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> str:
    """Fetch an HTML endpoint strictly under UUM_EXPERT_BASE_URL."""
    if not rel_path_and_query.startswith("/"):
        raise ValueError("UUM Experts path must start with '/'.")
    url = f"{UUM_EXPERT_BASE_URL}{rel_path_and_query}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; LLM-UUM-GrantAssistant/1.0)",
            "Accept": "text/html,application/xhtml+xml",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_build_ssl_context()) as resp:
            raw_bytes = resp.read()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.warning("UUM Experts request failed for %s: %s", rel_path_and_query, exc)
        raise UUMExpertsError("Unable to reach UUM Experts directory (experts.uum.edu.my).") from exc

    return raw_bytes.decode("utf-8", errors="ignore")


def _clean_text(raw_html: str) -> str:
    """Strip HTML tags, unescape entities, collapse whitespace, and sanitize pipe delimiters."""
    no_tags = re.sub(r"<[^>]+>", " ", raw_html)
    unescaped = html.unescape(no_tags).replace("\xa0", " ")
    collapsed = re.sub(r"\s+", " ", unescaped).strip()
    return collapsed.replace("|", "/")


def _extract_span_by_id(doc_html: str, span_id: str) -> str:
    pattern = rf'<span[^>]*\bid=["\']{re.escape(span_id)}["\'][^>]*>(.*?)</span>'
    m = re.search(pattern, doc_html, flags=re.IGNORECASE | re.DOTALL)
    return _clean_text(m.group(1)) if m else ""


def _extract_datalist_spans(doc_html: str, datalist_id: str) -> list[str]:
    """Return raw inner HTML strings for every item span inside an ASP.NET DataList."""
    pattern = rf'<span[^>]*\bid=["\']{re.escape(datalist_id)}_ctl\d+_[A-Za-z0-9_]+["\'][^>]*>(.*?)</span>'
    out: list[str] = []
    for m in re.finditer(pattern, doc_html, flags=re.IGNORECASE | re.DOTALL):
        raw = m.group(1).strip()
        if raw and _clean_text(raw):
            out.append(raw)
    return out


def infer_grant_position(title_prefix: str, full_name: str = "", subs_post: str = "") -> str:
    """Map UUM academic title / substantive position to FORM-RMC-073 Position select options."""
    hay = f"{title_prefix} {full_name} {subs_post}".lower()
    hay_norm = re.sub(r"\s+", " ", hay)

    if any(tok in hay_norm for tok in ("associate prof", "assoc. prof", "assoc prof", "prof. madya", "prof madya", "profesor madya")):
        return "Associate Professor / Prof. Madya"
    if re.search(r"\b(?:professor|profesor|prof\.?)\b", hay_norm):
        return "Professor / Profesor"
    if any(tok in hay_norm for tok in ("senior lecturer", "pensyarah kanan", "ds51", "ds52")):
        return "Senior Lecturer / Pensyarah Kanan"
    if any(tok in hay_norm for tok in ("lecturer", "pensyarah", "dr.", "dr ")):
        return "Lecturer / Pensyarah"
    return ""


def parse_search_results_html(doc_html: str, limit: int = 8) -> list[dict[str, str]]:
    """Parse researcher summary cards from list_researcher.aspx HTML."""
    results: list[dict[str, str]] = []
    seen_ids: set[str] = set()

    # Card markup changes (old <td> tables, newer <div class="rc-card">), but every card's spans share an
    # id prefix like ListView1_ctrl0[_ctl01]_ and its photo src carries nopkj=<staff id>.
    def span_text(prefix: str, suffix: str) -> re.Match[str] | None:
        return re.search(
            rf'id=["\']{re.escape(prefix)}_{suffix}["\'][^>]*>(.*?)</span>', doc_html, flags=re.IGNORECASE | re.DOTALL
        )

    for prefix_m in re.finditer(r'id=["\'](ListView1_[A-Za-z0-9_]+?)_lblname["\']', doc_html, flags=re.IGNORECASE):
        prefix = prefix_m.group(1)
        sid_m = re.search(
            rf'id=["\']{re.escape(prefix)}_img_staff["\'][^>]*?nopkj=(\d+)', doc_html, flags=re.IGNORECASE
        )
        staff_id = sid_m.group(1) if sid_m else ""
        if not staff_id or staff_id in seen_ids:
            continue

        name_m = span_text(prefix, "lblname")
        dept_m = span_text(prefix, "lblpst_pengajian")
        col_m = span_text(prefix, "Label2")
        email_m = span_text(prefix, "lblemail")

        name = _clean_text(name_m.group(1)) if name_m else ""
        if not name:
            continue
        dept = _clean_text(dept_m.group(1)) if dept_m else ""
        college = _clean_text(col_m.group(1)) if col_m else ""
        email = _clean_text(email_m.group(1)) if email_m else ""
        school_parts = list(dict.fromkeys(p for p in (dept, college) if p and p != "-"))

        seen_ids.add(staff_id)
        results.append(
            {
                "staff_id": staff_id,
                "name": name,
                "department": dept,
                "college": college,
                "school": ", ".join(school_parts),
                "email": email,
            }
        )
        if len(results) >= limit:
            break

    return results


def _normalize_grant_scheme(raw_scheme: str) -> str:
    cleaned = _clean_text(raw_scheme).strip(" .,-")
    upper = cleaned.upper()
    if upper == "KPT":
        return "KPT"
    if upper == "UNIVERSITI":
        return "Universiti"
    if upper == "INDUSTRI":
        return "Industri"
    if upper == "ANTARABANGSA":
        return "Antarabangsa"
    return cleaned.title() if cleaned.isupper() and len(cleaned) > 4 else cleaned


def _normalize_grant_role(raw_role: str) -> str:
    low = _clean_text(raw_role).lower()
    if low.startswith("leader") or "ketua" in low:
        return "Ketua"
    if "member" in low or "ahli" in low:
        return "Ahli"
    return _clean_text(raw_role)


def parse_research_projects(
    raw_items: list[str],
    min_year: int | None = None,
    max_rows: int = 7,
) -> list[dict[str, str]]:
    """
    Parse UUM Experts research project lines of the form:
    `<TITLE> (<YYYY>), <Role>, <GrantCategory>`
    """
    line_re = re.compile(
        r"^(?P<title>.+?)\s*\((?P<year>\d{4})\)\s*,\s*(?P<role>[^,]+?)\s*,\s*(?P<grant>.+?)$",
        flags=re.DOTALL,
    )
    parsed: list[tuple[int, int, dict[str, str]]] = []
    seen_keys: set[str] = set()

    for idx, raw in enumerate(raw_items):
        txt = _clean_text(raw)
        if not txt:
            continue
        m = line_re.match(txt)
        if not m:
            continue
        year_int = int(m.group("year"))
        if min_year is not None and year_int < min_year:
            continue

        title = m.group("title").strip(" -.,")
        grant_name = _normalize_grant_scheme(m.group("grant"))
        role = _normalize_grant_role(m.group("role"))
        dedup_key = f"{title.lower()}::{year_int}"
        if not title or dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)

        parsed.append(
            (
                year_int,
                -idx,
                {
                    "title": title,
                    "grant_name": grant_name,
                    "role": role,
                    "start_year": str(year_int),
                    "end_year": "",
                    "status": "",
                },
            )
        )

    parsed.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in parsed[:max_rows]]


def _parse_single_publication(raw_html: str, category: str) -> dict[str, str] | None:
    """Extract {title, venue, year, category} from a UUM Experts citation HTML span."""
    year_m = re.search(r"\((\d{4})\)\s*\.?", raw_html)
    if not year_m:
        return None
    year_str = year_m.group(1)
    after_year_html = raw_html[year_m.end() :].strip()
    if not after_year_html:
        return None

    italic_m = re.search(r"<i\b[^>]*>(.*?)</i>", after_year_html, flags=re.IGNORECASE | re.DOTALL)
    if category == "book" and italic_m:
        # Book format: `(2021). <i>BUDAYA ORGANISASI...</i>, TANJONG MALIM, PERAK:UPSI PRESS`
        title = _clean_text(italic_m.group(1)).strip(" .,")
        tail = _clean_text(after_year_html[italic_m.end() :]).strip(" ,.")
        if ":" in tail:
            pub_part = tail.split(":", 1)[1].strip(" ,.")
            venue = pub_part if pub_part else tail.replace(":", "").strip(" ,.")
        else:
            venue = tail
        if not venue:
            venue = "Book"
        return {"title": title, "venue": venue, "year": year_str, "category": category} if title else None

    if italic_m:
        before_italic = _clean_text(after_year_html[: italic_m.start()]).strip()
        # Strip trailing `.` or `..` and optional `In` before book title in book chapters
        before_italic = re.sub(r"\s+\bIn\b\s*$", "", before_italic, flags=re.IGNORECASE)
        before_italic = re.sub(r"\.+$\s*", "", before_italic).strip(" ,")
        italic_txt = _clean_text(italic_m.group(1)).strip(" .,")

        if before_italic and len(before_italic) >= 4:
            return {"title": before_italic, "venue": italic_txt or "Journal", "year": year_str, "category": category}
        if italic_txt:
            tail = _clean_text(after_year_html[italic_m.end() :]).strip(" ,.:")
            return {"title": italic_txt, "venue": tail or category.title(), "year": year_str, "category": category}

    # Plain-text citation without <i> tags (e.g., DataList7 Proceedings):
    # `Title. Conference/Journal Name, Vol(Issue), Pages.`
    plain_after = _clean_text(after_year_html).strip()
    plain_after = re.sub(r"\.\.+", ".", plain_after)
    if ". " in plain_after:
        title_part, rest = plain_after.split(". ", 1)
        venue_part = re.split(r",\s*(?:\d*\s*\(|\d+\s*-\s*\d+)", rest, maxsplit=1)[0].strip(" ,.")
        title_clean = title_part.strip(" .,")
        if title_clean:
            return {
                "title": title_clean,
                "venue": venue_part or "Proceeding / Journal",
                "year": year_str,
                "category": category,
            }

    return None


def parse_publications(
    journal_items: list[str],
    book_items: list[str] | None = None,
    chapter_items: list[str] | None = None,
    proceeding_items: list[str] | None = None,
    min_year: int | None = None,
    max_rows: int = 5,
) -> list[dict[str, str]]:
    """
    Parse UUM Experts publication lists across Journals, Books, Book Chapters, and Proceedings,
    returning newest-first records ready for Section D(ii).
    """
    buckets: list[tuple[int, str, list[str]]] = [
        (3, "journal", journal_items),
        (2, "book", book_items or []),
        (2, "chapter", chapter_items or []),
        (1, "proceeding", proceeding_items or []),
    ]
    candidates: list[tuple[int, int, int, dict[str, str]]] = []
    seen_titles: set[str] = set()
    seq = 0

    for cat_priority, cat_name, items in buckets:
        for raw in items:
            seq += 1
            rec = _parse_single_publication(raw, cat_name)
            if not rec:
                continue
            year_int = int(rec["year"])
            if min_year is not None and year_int < min_year:
                continue
            norm_title = re.sub(r"[^a-z0-9]+", "", rec["title"].lower())
            if not norm_title or norm_title in seen_titles:
                continue
            seen_titles.add(norm_title)
            candidates.append((year_int, cat_priority, -seq, rec))

    candidates.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
    return [item[3] for item in candidates[:max_rows]]


def parse_expert_profile_html(
    staff_id: str,
    info_html: str,
    print_html: str = "",
    years_window: int = 3,
    current_year: int | None = None,
) -> dict[str, Any]:
    """Combine researcher_info.aspx and researcher_print.aspx HTML into structured profile & form values."""
    ref_year = current_year if current_year is not None else datetime.date.today().year
    min_year = (ref_year - years_window) if years_window > 0 else None

    gelaran = _extract_span_by_id(info_html, "lblgelaran") if info_html else ""
    raw_name = _extract_span_by_id(info_html, "lblname") or _extract_span_by_id(print_html, "lblname")
    if not raw_name:
        raise UUMExpertsError(f"No researcher profile found on UUM Experts for Staff ID {staff_id}.")

    if gelaran and not raw_name.lower().startswith(gelaran.lower()):
        full_name = f"{gelaran} {raw_name}".strip()
    else:
        full_name = raw_name

    college = _extract_span_by_id(info_html, "lblschool") or _extract_span_by_id(print_html, "lblschool")
    dept = _extract_span_by_id(info_html, "lblcurrent_dept") or _extract_span_by_id(print_html, "lblcurrent_dept")
    email = _extract_span_by_id(info_html, "lblemail") or _extract_span_by_id(print_html, "lblemail")
    phone = _extract_span_by_id(info_html, "lblphone") or _extract_span_by_id(print_html, "lblphone")
    subs_post = _extract_span_by_id(print_html, "lblsubs_post") if print_html else ""

    school_parts = list(dict.fromkeys(p for p in (dept, college) if p and p != "-"))
    school_combined = ", ".join(school_parts)
    position = infer_grant_position(gelaran, full_name, subs_post)

    # Research projects: prefer DataList10 (researcher_print.aspx) or DataList3 (researcher_info.aspx)
    raw_research = _extract_datalist_spans(print_html, "DataList10") if print_html else []
    if not raw_research and info_html:
        raw_research = _extract_datalist_spans(info_html, "DataList3")

    # Publications: prefer categorized DataList6/7/8/9 from researcher_print.aspx; fallback to DataList2
    if print_html and ("DataList6" in print_html or "DataList8" in print_html):
        journals = _extract_datalist_spans(print_html, "DataList6")
        proceedings = _extract_datalist_spans(print_html, "DataList7")
        books = _extract_datalist_spans(print_html, "DataList8")
        chapters = _extract_datalist_spans(print_html, "DataList9")
    else:
        journals = _extract_datalist_spans(info_html, "DataList2") if info_html else []
        proceedings, books, chapters = [], [], []

    projects = parse_research_projects(raw_research, min_year=min_year, max_rows=7)
    publications = parse_publications(
        journals,
        book_items=books,
        chapter_items=chapters,
        proceeding_items=proceedings,
        min_year=min_year,
        max_rows=5,
    )

    # Also compute total available counts (all years) so UI can inform user if older records exist
    all_projects_count = len(parse_research_projects(raw_research, min_year=None, max_rows=50))
    all_pubs_count = len(
        parse_publications(
            journals,
            book_items=books,
            chapter_items=chapters,
            proceeding_items=proceedings,
            min_year=None,
            max_rows=50,
        )
    )

    grant_track_rows = "\n".join(
        f"{p['title']} | {p['grant_name']} | {p['role']} | {p['start_year']} | {p['end_year']} | {p['status']}"
        for p in projects
    )
    publication_rows = "\n".join(f"{pub['title']} | {pub['venue']} | {pub['year']}" for pub in publications)

    return {
        "staff_id": staff_id,
        "name": full_name,
        "title_prefix": gelaran,
        "department": dept,
        "college": college,
        "school": school_combined,
        "position": position,
        "office_phone": phone,
        "email": email,
        "years_window": years_window,
        "min_year": min_year,
        "research_projects": projects,
        "publications": publications,
        "total_projects_all_years": all_projects_count,
        "total_publications_all_years": all_pubs_count,
        "profile_url": f"{UUM_EXPERT_BASE_URL}/researcher_info.aspx?nopkj={staff_id}",
        "form_values": {
            "leader_name": full_name,
            "pi_name": full_name,
            "staff_id": staff_id,
            "school": school_combined,
            "position": position,
            "office_phone": phone,
            "email": email,
            "pi_email": email,
            "grant_track_rows": grant_track_rows,
            "publication_rows": publication_rows,
        },
    }


_STAFF_ID_PREFIX_RE = re.compile(
    r"^(?:(?:staff\s*id|id\s*staf|no\.?\s*per(?:kerja|\.?)|no\.?\s*staf|nopkj|id|#)\s*[:=#-]?\s*)?(\d{1,10})$",
    re.IGNORECASE,
)
_ACADEMIC_TITLE_PREFIX_RE = re.compile(
    r"^(?:"
    r"associate\s+prof(?:essor|\.?)|assoc\.?\s*prof(?:essor|\.?)"
    r"|prof(?:esor|\.?)\s+madya|prof(?:essor|esor|\.?)"
    r"|tan\s+sri|puan\s+sri|dato['’]?\s*seri|dato['’]?|datuk|datin"
    r"|dr\.?|ts\.?|ir\.?|sr\.?|ar\.?|chm\.?"
    r"|haji|hajah|hj\.?|hjh\.?|encik|en\.?|puan|pn\.?|cik|mr\.?|mrs\.?|ms\.?"
    r")(?:\s+|(?=dr\.?\b))",
    re.IGNORECASE,
)
_UUM_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9-]+\.)*uum\.edu\.my$", re.IGNORECASE)


def extract_staff_id_token(raw: str) -> str:
    """Extract a numeric UUM Staff ID from bare digits or prefixed labels like 'Staff ID: 5698'."""
    q = (raw or "").strip()
    if not q:
        return ""
    m = _STAFF_ID_PREFIX_RE.match(q)
    return m.group(1) if m else ""


def strip_academic_titles(name: str) -> str:
    """Strip leading academic/honorific prefixes so UUM Experts name search matches lblname."""
    cleaned = re.sub(r"\s+", " ", (name or "").strip())
    for _ in range(6):
        updated = _ACADEMIC_TITLE_PREFIX_RE.sub("", cleaned).strip(" ,.-")
        if updated == cleaned or not updated:
            break
        cleaned = updated
    return cleaned


def _norm_person_name(name: str) -> str:
    base = strip_academic_titles(name).lower()
    base = re.sub(r"\b(?:bin|binti|b\.|bt\.?|a/l|a/p)\b", " ", base)
    return re.sub(r"[^a-z0-9]+", " ", base).strip()


def search_uum_experts(query: str, limit: int = 8) -> list[dict[str, str]]:
    """Search UUM Experts by staff name (with or without title), @uum.edu.my email, or Staff ID."""
    q = query.strip()
    sid = extract_staff_id_token(q)
    is_staff_id = bool(sid)
    if not q or len(q) > 100 or (not is_staff_id and len(q) < 2):
        raise ValueError("Search query must be a numeric Staff ID or at least 2 characters.")

    cache_key = f"search::{q.lower()}::{limit}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return list(cached)

    if is_staff_id:
        info_html = _fetch_expert_html(f"/researcher_info.aspx?nopkj={sid}")
        raw_name = _extract_span_by_id(info_html, "lblname")
        if not raw_name:
            _cache_set(cache_key, [])
            return []
        gelaran = _extract_span_by_id(info_html, "lblgelaran")
        full_name = f"{gelaran} {raw_name}".strip() if gelaran and not raw_name.lower().startswith(gelaran.lower()) else raw_name
        dept = _extract_span_by_id(info_html, "lblcurrent_dept")
        college = _extract_span_by_id(info_html, "lblschool")
        email = _extract_span_by_id(info_html, "lblemail")
        school_parts = list(dict.fromkeys(p for p in (dept, college) if p and p != "-"))
        single = [
            {
                "staff_id": sid,
                "name": full_name,
                "department": dept,
                "college": college,
                "school": ", ".join(school_parts),
                "email": email,
            }
        ]
        _cache_set(cache_key, single)
        return single

    # Email search: list_researcher.aspx?kat=1 only indexes lblname, so query local-part tokens and match exact email
    if _UUM_EMAIL_RE.match(q):
        local_part = q.split("@", 1)[0]
        tokens = sorted(
            {tok for tok in re.split(r"[._-]+", local_part) if len(tok) >= 3 and tok.isalpha()},
            key=len,
            reverse=True,
        )
        exact_hits: list[dict[str, str]] = []
        fallback_hits: list[dict[str, str]] = []
        seen_ids: set[str] = set()
        for tok in tokens[:3]:
            encoded_tok = urllib.parse.quote(tok)
            search_html = _fetch_expert_html(f"/list_researcher.aspx?kat=1&kod={encoded_tok}")
            batch = parse_search_results_html(search_html, limit=25)
            for item in batch:
                if item.get("email", "").strip().lower() == q.lower():
                    if item["staff_id"] not in seen_ids:
                        exact_hits.append(item)
                        seen_ids.add(item["staff_id"])
                elif len(fallback_hits) < limit:
                    fallback_hits.append(item)
            if exact_hits:
                break
        final_res = exact_hits[:limit] if exact_hits else fallback_hits[:limit]
        _cache_set(cache_key, final_res)
        return final_res

    clean_name = strip_academic_titles(q)
    search_term = clean_name if len(clean_name) >= 2 else q
    encoded_q = urllib.parse.quote(search_term)
    search_html = _fetch_expert_html(f"/list_researcher.aspx?kat=1&kod={encoded_q}")
    results = parse_search_results_html(search_html, limit=limit)
    _cache_set(cache_key, results)
    return results


def get_uum_expert_profile(
    staff_id: str,
    years_window: int = 3,
    current_year: int | None = None,
) -> dict[str, Any]:
    """Fetch and parse a researcher's full UUM Experts profile & 3-year track record by Staff ID (nopkj)."""
    sid = extract_staff_id_token(staff_id)
    if not sid or not _STAFF_ID_RE.match(sid):
        raise ValueError("Invalid UUM Staff ID (expected numeric No. Pekerja).")
    if years_window < 0 or years_window > 30:
        raise ValueError("years_window must be between 0 and 30.")

    cache_key = f"profile::{sid}::{years_window}::{current_year or 'auto'}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return dict(cached)

    info_html = _fetch_expert_html(f"/researcher_info.aspx?nopkj={sid}")
    print_html = ""
    try:
        print_html = _fetch_expert_html(f"/researcher_print.aspx?nopkj={sid}")
    except UUMExpertsError as exc:
        logger.debug("UUM Experts print view unavailable for Staff ID %s; using info page only: %s", sid, exc)

    profile = parse_expert_profile_html(
        staff_id=sid,
        info_html=info_html,
        print_html=print_html,
        years_window=years_window,
        current_year=current_year,
    )
    _cache_set(cache_key, profile)
    return profile


def resolve_uum_expert_identity(
    staff_id: str = "",
    email: str = "",
    name: str = "",
    years_window: int = 3,
    current_year: int | None = None,
) -> dict[str, Any] | None:
    """Resolve an unambiguous UUM Experts profile from Staff ID, @uum.edu.my email, or full name.

    Returns None whenever offline or when a partial name matches multiple lecturers (never guesses).
    """
    sid = extract_staff_id_token(staff_id)
    if sid:
        try:
            return get_uum_expert_profile(sid, years_window=years_window, current_year=current_year)
        except (UUMExpertsError, ValueError):
            return None

    clean_email = (email or "").strip().lower()
    if clean_email and _UUM_EMAIL_RE.match(clean_email):
        try:
            matches = search_uum_experts(clean_email, limit=5)
            exact = [m for m in matches if m.get("email", "").strip().lower() == clean_email and m.get("staff_id")]
            if len(exact) == 1:
                return get_uum_expert_profile(
                    exact[0]["staff_id"], years_window=years_window, current_year=current_year
                )
        except (UUMExpertsError, ValueError):
            pass

    clean_name = strip_academic_titles(name)
    name_tokens = [t for t in re.split(r"\s+", clean_name) if len(t) >= 2]
    if len(name_tokens) >= 2:
        try:
            candidates = search_uum_experts(clean_name, limit=8)
            if not candidates and len(name_tokens) > 2:
                candidates = search_uum_experts(" ".join(name_tokens[:2]), limit=8)
            target_norm = _norm_person_name(clean_name)
            exact_name = [
                c for c in candidates if c.get("staff_id") and _norm_person_name(c.get("name", "")) == target_norm
            ]
            if len(exact_name) == 1:
                return get_uum_expert_profile(
                    exact_name[0]["staff_id"], years_window=years_window, current_year=current_year
                )
            if len(candidates) == 1 and candidates[0].get("staff_id"):
                return get_uum_expert_profile(
                    candidates[0]["staff_id"], years_window=years_window, current_year=current_year
                )
        except (UUMExpertsError, ValueError):
            return None

    return None
