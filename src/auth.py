#!/usr/bin/env python3
"""
Inclusive Authentication, Session Management & Server-Synced User Workspace State.

Pure UI-agnostic service module (never imports web frameworks).
- Password hashing: Python stdlib hashlib.scrypt (memory-hard, unique 16-byte salt per user).
- Sessions: Opaque 32-byte tokens stored as SHA-256 hashes in user_sessions with finite expiry.
- Authorization: Every thread/bookmark/draft query is strictly scoped to the verified user_id.
- Role policy: Public self-registration only permits student | lecturer | staff | other (no admin).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import threading
import time
from typing import Any

from src.db import open_users_db

logger = logging.getLogger("UUMAuth")

# TODO(security): Integrate institutional UUM OIDC/SAML SSO, optional MFA, and leaked-password
# detection in a dedicated university IdP security milestone.

ALLOWED_PUBLIC_ROLES = frozenset({"student", "lecturer", "staff", "other"})
ALLOWED_PTJ_CODES = frozenset(
    {"All", "CAS", "COB", "COLGIS", "HEA", "RMC", "Bendahari", "ICC", "JUU", "CoPED"}
)

MIN_PASSWORD_LEN = 8
MAX_PASSWORD_LEN = 128
SESSION_TTL_DEFAULT_SEC = 7 * 24 * 60 * 60
SESSION_TTL_REMEMBER_SEC = 30 * 24 * 60 * 60
FORM_DRAFT_MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000

MAX_SYNC_THREADS = 25
MAX_SYNC_SAVED_ITEMS = 200
MAX_SYNC_FORM_DRAFTS = 30

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32


class AuthError(Exception):
    """Structured authentication or validation error safe to return to clients."""

    def __init__(self, message: str, status_code: int = 400, field: str = "", code: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.field = field
        self.code = code


def _ph(is_postgres: bool) -> str:
    return "%s" if is_postgres else "?"


def _now_sec() -> int:
    return int(time.time())


def _now_ms() -> int:
    return int(time.time() * 1000)


def hash_password(plain_password: str) -> str:
    """Hash a password with stdlib scrypt and a unique 16-byte random salt."""
    salt = os.urandom(16)
    dk = hashlib.scrypt(
        plain_password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt.hex()}${dk.hex()}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored scrypt hash in constant time."""
    if not plain_password or not stored_hash:
        return False
    parts = stored_hash.split("$")
    if len(parts) != 6 or parts[0] != "scrypt":
        return False
    try:
        n_val = int(parts[1])
        r_val = int(parts[2])
        p_val = int(parts[3])
        salt = bytes.fromhex(parts[4])
        expected = bytes.fromhex(parts[5])
    except ValueError:
        return False
    derived = hashlib.scrypt(
        plain_password.encode("utf-8"),
        salt=salt,
        n=n_val,
        r=r_val,
        p=p_val,
        dklen=len(expected),
    )
    return hmac.compare_digest(derived, expected)


def hash_session_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of an opaque session token for safe database storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    """Generate a cryptographically secure CSRF token."""
    return secrets.token_urlsafe(32)


def verify_csrf_tokens(cookie_token: str, submitted_token: str) -> bool:
    """Constant-time verification of Double-Submit CSRF tokens."""
    if not cookie_token or not submitted_token:
        return False
    return hmac.compare_digest(cookie_token.strip(), submitted_token.strip())


def mask_email(email: str) -> str:
    """Mask email local-part for UI display (PII minimization)."""
    cleaned = (email or "").strip()
    if "@" not in cleaned:
        return "***"
    local, domain = cleaned.split("@", 1)
    if len(local) <= 2:
        masked_local = f"{local[:1]}***"
    else:
        masked_local = f"{local[:2]}***{local[-1:]}"
    return f"{masked_local}@{domain}"


def _format_public_user(row: tuple[Any, ...]) -> dict[str, str]:
    uid, email, full_name, role, staff_matric_no, ptj_code = row
    return {
        "id": str(uid),
        "full_name": str(full_name),
        "email_masked": mask_email(str(email)),
        "role": str(role),
        "staff_matric_no": str(staff_matric_no or ""),
        "ptj_code": str(ptj_code or "All"),
    }


def validate_registration_input(
    email: str,
    password: str,
    full_name: str,
    role: str = "student",
    staff_matric_no: str = "",
    ptj_code: str = "All",
) -> dict[str, str]:
    """Validate and normalize public registration fields against strict allow-lists."""
    clean_email = (email or "").strip().lower()
    if not clean_email or len(clean_email) > 254 or not _EMAIL_RE.match(clean_email):
        raise AuthError("Enter a valid email address.", status_code=400, field="email", code="email_invalid")

    clean_name = " ".join((full_name or "").strip().split())
    if len(clean_name) < 2 or len(clean_name) > 150:
        raise AuthError("Enter your full name (2 to 150 characters).", status_code=400, field="full_name", code="name_invalid")

    if not password or len(password) < MIN_PASSWORD_LEN:
        raise AuthError(
            f"Password must be at least {MIN_PASSWORD_LEN} characters.",
            status_code=400,
            field="password",
            code="password_short",
        )
    if len(password) > MAX_PASSWORD_LEN:
        raise AuthError(
            f"Password cannot exceed {MAX_PASSWORD_LEN} characters.",
            status_code=400,
            field="password",
            code="password_long",
        )

    clean_role = (role or "student").strip().lower()
    if clean_role not in ALLOWED_PUBLIC_ROLES:
        raise AuthError(
            "Select a valid role (student, lecturer, staff, or other).",
            status_code=400,
            field="role",
            code="role_invalid",
        )

    clean_ptj = (ptj_code or "All").strip()
    if clean_ptj not in ALLOWED_PTJ_CODES:
        clean_ptj = "All"

    clean_staff = (staff_matric_no or "").strip()[:60]

    return {
        "email": clean_email,
        "full_name": clean_name,
        "role": clean_role,
        "staff_matric_no": clean_staff,
        "ptj_code": clean_ptj,
    }


class AuthRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by client IP and action bucket."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: dict[str, list[float]] = {}

    def check_and_record(
        self,
        bucket: str,
        key: str,
        max_attempts: int,
        window_seconds: int = 900,
    ) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - float(window_seconds)
        composite = f"{bucket}:{key}"
        with self._lock:
            existing = self._events.get(composite, [])
            recent = [ts for ts in existing if ts > cutoff]
            if len(recent) >= max_attempts:
                retry_after = max(1, int(recent[0] + window_seconds - now))
                self._events[composite] = recent
                return False, retry_after
            recent.append(now)
            self._events[composite] = recent
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


def register_user(
    email: str,
    password: str,
    full_name: str,
    role: str = "student",
    staff_matric_no: str = "",
    ptj_code: str = "All",
    db_path: str | None = None,
) -> dict[str, str]:
    """Create a new user account and return public user fields."""
    fields = validate_registration_input(
        email=email,
        password=password,
        full_name=full_name,
        role=role,
        staff_matric_no=staff_matric_no,
        ptj_code=ptj_code,
    )
    pw_hash = hash_password(password)
    user_id = f"usr_{secrets.token_hex(12)}"
    now_s = _now_sec()

    con, is_pg = open_users_db(db_path)
    p = _ph(is_pg)
    try:
        cur = con.cursor()
        cur.execute(f"SELECT id FROM users WHERE email = {p};", (fields["email"],))
        if cur.fetchone() is not None:
            raise AuthError("An account with this email already exists.", status_code=409, field="email", code="email_taken")

        cur.execute(
            f"INSERT INTO users (id, email, password_hash, full_name, role, staff_matric_no, ptj_code, created_at, updated_at) "
            f"VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p});",
            (
                user_id,
                fields["email"],
                pw_hash,
                fields["full_name"],
                fields["role"],
                fields["staff_matric_no"],
                fields["ptj_code"],
                now_s,
                now_s,
            ),
        )
        con.commit()
        cur.close()
        return _format_public_user(
            (
                user_id,
                fields["email"],
                fields["full_name"],
                fields["role"],
                fields["staff_matric_no"],
                fields["ptj_code"],
            )
        )
    finally:
        con.close()


def authenticate_user(
    email: str,
    password: str,
    db_path: str | None = None,
) -> dict[str, str]:
    """Verify email and password, returning public user profile or raising AuthError(401)."""
    clean_email = (email or "").strip().lower()
    if not clean_email or not password:
        raise AuthError("Enter both your email and password.", status_code=400, code="login_missing")

    con, is_pg = open_users_db(db_path)
    p = _ph(is_pg)
    try:
        cur = con.cursor()
        cur.execute(
            f"SELECT id, email, password_hash, full_name, role, staff_matric_no, ptj_code "
            f"FROM users WHERE email = {p};",
            (clean_email,),
        )
        row = cur.fetchone()
        cur.close()
    finally:
        con.close()

    if row is None or not verify_password(password, str(row[2])):
        raise AuthError("Invalid email or password.", status_code=401, code="login_invalid")

    return _format_public_user((row[0], row[1], row[3], row[4], row[5], row[6]))


def create_session(
    user_id: str,
    remember_me: bool = False,
    db_path: str | None = None,
) -> tuple[str, int]:
    """Create a new server-side session and return (raw_token, max_age_seconds)."""
    raw_token = secrets.token_urlsafe(32)
    tok_hash = hash_session_token(raw_token)
    ttl = SESSION_TTL_REMEMBER_SEC if remember_me else SESSION_TTL_DEFAULT_SEC
    now_s = _now_sec()
    expires_at = now_s + ttl

    con, is_pg = open_users_db(db_path)
    p = _ph(is_pg)
    try:
        cur = con.cursor()
        cur.execute(
            f"INSERT INTO user_sessions (token_hash, user_id, created_at, expires_at, revoked_at) "
            f"VALUES ({p}, {p}, {p}, {p}, NULL);",
            (tok_hash, user_id, now_s, expires_at),
        )
        con.commit()
        cur.close()
    finally:
        con.close()
    return raw_token, ttl


def resolve_session(raw_token: str, db_path: str | None = None) -> dict[str, str] | None:
    """Resolve an opaque session cookie token to its active user, or None if invalid/expired."""
    if not raw_token or len(raw_token) < 16:
        return None
    tok_hash = hash_session_token(raw_token)
    now_s = _now_sec()

    con, is_pg = open_users_db(db_path)
    p = _ph(is_pg)
    try:
        cur = con.cursor()
        cur.execute(
            f"SELECT u.id, u.email, u.full_name, u.role, u.staff_matric_no, u.ptj_code, s.expires_at, s.revoked_at "
            f"FROM user_sessions s "
            f"JOIN users u ON u.id = s.user_id "
            f"WHERE s.token_hash = {p};",
            (tok_hash,),
        )
        row = cur.fetchone()
        cur.close()
    finally:
        con.close()

    if row is None:
        return None
    expires_at = int(row[6] or 0)
    revoked_at = row[7]
    if revoked_at is not None or expires_at <= now_s:
        return None
    return _format_public_user((row[0], row[1], row[2], row[3], row[4], row[5]))


def revoke_all_user_sessions(user_id: str, db_path: str | None = None) -> None:
    """Invalidate all active sessions for a user (mandatory on logout/account deactivation)."""
    if not user_id:
        return
    now_s = _now_sec()
    con, is_pg = open_users_db(db_path)
    p = _ph(is_pg)
    try:
        cur = con.cursor()
        cur.execute(
            f"UPDATE user_sessions SET revoked_at = {p} WHERE user_id = {p} AND revoked_at IS NULL;",
            (now_s, user_id),
        )
        con.commit()
        cur.close()
    finally:
        con.close()


def get_user_workspace_state(user_id: str, db_path: str | None = None) -> dict[str, Any]:
    """Load strictly owner-scoped threads, saved items, and non-expired form drafts."""
    cutoff_ms = _now_ms() - FORM_DRAFT_MAX_AGE_MS
    con, is_pg = open_users_db(db_path)
    p = _ph(is_pg)
    threads: list[dict[str, Any]] = []
    saved_items: list[dict[str, Any]] = []
    form_drafts: dict[str, dict[str, Any]] = {}

    try:
        cur = con.cursor()

        cur.execute(
            f"SELECT payload_json FROM user_threads WHERE user_id = {p} "
            f"ORDER BY pinned DESC, updated_at DESC LIMIT {MAX_SYNC_THREADS};",
            (user_id,),
        )
        for (raw_json,) in cur.fetchall():
            try:
                parsed = json.loads(raw_json)
                if isinstance(parsed, dict):
                    threads.append(parsed)
            except (ValueError, TypeError) as exc:
                logger.debug("Skipping malformed thread JSON for user %s: %s", user_id, exc)

        cur.execute(
            f"SELECT payload_json FROM user_saved_items WHERE user_id = {p} "
            f"ORDER BY created_at DESC LIMIT {MAX_SYNC_SAVED_ITEMS};",
            (user_id,),
        )
        for (raw_json,) in cur.fetchall():
            try:
                parsed = json.loads(raw_json)
                if isinstance(parsed, dict):
                    saved_items.append(parsed)
            except (ValueError, TypeError) as exc:
                logger.debug("Skipping malformed saved item JSON for user %s: %s", user_id, exc)

        cur.execute(
            f"DELETE FROM user_form_drafts WHERE user_id = {p} AND updated_at < {p};",
            (user_id, cutoff_ms),
        )
        cur.execute(
            f"SELECT doc_id, payload_json FROM user_form_drafts WHERE user_id = {p} "
            f"ORDER BY updated_at DESC LIMIT {MAX_SYNC_FORM_DRAFTS};",
            (user_id,),
        )
        for doc_id, raw_json in cur.fetchall():
            try:
                parsed = json.loads(raw_json)
                if isinstance(parsed, dict):
                    form_drafts[str(doc_id)] = parsed
            except (ValueError, TypeError) as exc:
                logger.debug("Skipping malformed draft JSON for user %s: %s", user_id, exc)

        con.commit()
        cur.close()
    finally:
        con.close()

    return {
        "threads": threads,
        "saved_items": saved_items,
        "form_drafts": form_drafts,
    }


def sync_user_workspace_state(
    user_id: str,
    threads: Any = None,
    saved_items: Any = None,
    form_drafts: Any = None,
    db_path: str | None = None,
) -> dict[str, Any]:
    """Replace owner-scoped synced collections atomically for the authenticated user_id."""
    now_ms = _now_ms()
    cutoff_ms = now_ms - FORM_DRAFT_MAX_AGE_MS
    con, is_pg = open_users_db(db_path)
    p = _ph(is_pg)

    try:
        cur = con.cursor()

        if isinstance(threads, list):
            cur.execute(f"DELETE FROM user_threads WHERE user_id = {p};", (user_id,))
            seen_tids: set[str] = set()
            for item in threads[:MAX_SYNC_THREADS]:
                if not isinstance(item, dict):
                    continue
                tid = str(item.get("id") or "").strip()[:120]
                if not tid or tid in seen_tids:
                    continue
                seen_tids.add(tid)
                title = str(item.get("title") or "UUM Guide & Forms").strip()[:240]
                pinned = 1 if item.get("pinned") else 0
                raw_ts = item.get("updatedAt")
                updated_at = int(raw_ts) if isinstance(raw_ts, (int, float)) else now_ms
                cur.execute(
                    f"INSERT INTO user_threads (user_id, thread_id, title, pinned, payload_json, updated_at) "
                    f"VALUES ({p}, {p}, {p}, {p}, {p}, {p});",
                    (user_id, tid, title, pinned, json.dumps(item, ensure_ascii=False), updated_at),
                )

        if isinstance(saved_items, list):
            cur.execute(f"DELETE FROM user_saved_items WHERE user_id = {p};", (user_id,))
            seen_keys: set[str] = set()
            for idx, item in enumerate(saved_items[:MAX_SYNC_SAVED_ITEMS]):
                if not isinstance(item, dict):
                    continue
                ikey = str(item.get("chunk_id") or item.get("doc_id") or "").strip()[:240]
                if not ikey or ikey in seen_keys:
                    continue
                seen_keys.add(ikey)
                cur.execute(
                    f"INSERT INTO user_saved_items (user_id, item_key, payload_json, created_at) "
                    f"VALUES ({p}, {p}, {p}, {p});",
                    (user_id, ikey, json.dumps(item, ensure_ascii=False), now_ms - idx),
                )

        if isinstance(form_drafts, dict):
            cur.execute(f"DELETE FROM user_form_drafts WHERE user_id = {p};", (user_id,))
            count = 0
            for raw_doc_id, draft_obj in form_drafts.items():
                if count >= MAX_SYNC_FORM_DRAFTS:
                    break
                did = str(raw_doc_id or "").strip()[:120]
                if not did or not isinstance(draft_obj, dict):
                    continue
                raw_ts = draft_obj.get("updatedAt")
                updated_at = int(raw_ts) if isinstance(raw_ts, (int, float)) else now_ms
                if updated_at < cutoff_ms:
                    continue
                cur.execute(
                    f"INSERT INTO user_form_drafts (user_id, doc_id, payload_json, updated_at) "
                    f"VALUES ({p}, {p}, {p}, {p});",
                    (user_id, did, json.dumps(draft_obj, ensure_ascii=False), updated_at),
                )
                count += 1

        con.commit()
        cur.close()
    finally:
        con.close()

    return get_user_workspace_state(user_id, db_path=db_path)
