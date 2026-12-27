"""Argon2id password hashing, opaque DB-backed sessions, CSRF tokens, and per-user auth dependencies."""

from __future__ import annotations

import hashlib
import secrets
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

# pyrefly: ignore[missing-import]
from argon2 import PasswordHasher
# pyrefly: ignore[missing-import]
from argon2.exceptions import VerifyMismatchError
# pyrefly: ignore[missing-import]
from fastapi import Cookie, Header, HTTPException, Request, status

from app.core.config import get_settings
from app.db.database import get_connection

_hasher = PasswordHasher(time_cost=2, memory_cost=32768, parallelism=1)  # tuned for 8 GB laptops, still Argon2id!
SESSION_COOKIE_NAME = "lextrace_session"
CSRF_HEADER_NAME = "x-csrf-token"


@dataclass
class AuthUser:
    id: str
    email: str
    full_name: str
    role: str
    session_id: str
    csrf_token: str


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_user(
    conn: sqlite3.Connection, email: str, password: str, full_name: str, role: str = "associate"
) -> str:
    user_id = f"usr_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO users (id, email, password_hash, full_name, role, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_id, email.strip().lower(), hash_password(password), full_name.strip(), role, now),
    )
    return user_id


def ensure_seed_user(conn: sqlite3.Connection) -> None:
    settings = get_settings()
    existing = conn.execute("SELECT id FROM users WHERE LOWER(email) = ?", (settings.seed_admin_email.lower(),)).fetchone()
    if not existing:
        create_user(
            conn,
            email=settings.seed_admin_email,
            password=settings.seed_admin_password,
            full_name=settings.seed_admin_name,
            role="admin",
        )


def create_session(conn: sqlite3.Connection, user_id: str, ttl_hours: int = 24) -> tuple[str, str, str]:
    """Return (raw_session_token, csrf_token, expires_at_iso)."""
    raw_token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(24)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=ttl_hours)
    conn.execute(
        """
        INSERT INTO sessions (id, token_hash, csrf_token, user_id, expires_at, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            f"ses_{uuid.uuid4().hex[:12]}",
            hash_session_token(raw_token),
            csrf_token,
            user_id,
            expires.isoformat(),
            now.isoformat(),
        ),
    )
    return raw_token, csrf_token, expires.isoformat()


def revoke_session(conn: sqlite3.Connection, raw_token: str) -> None:
    conn.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_session_token(raw_token),))


def _load_user_from_token(raw_token: str | None) -> AuthUser | None:
    if not raw_token:
        return None
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        row = conn.execute(
            """
            SELECT u.id, u.email, u.full_name, u.role, s.id AS session_id, s.csrf_token, s.expires_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ?
            """,
            (hash_session_token(raw_token),),
        ).fetchone()
        if not row:
            return None
        expires = datetime.fromisoformat(row["expires_at"])
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires < datetime.now(timezone.utc):
            conn.execute("DELETE FROM sessions WHERE id = ?", (row["session_id"],))
            return None
        return AuthUser(
            id=row["id"],
            email=row["email"],
            full_name=row["full_name"],
            role=row["role"],
            session_id=row["session_id"],
            csrf_token=row["csrf_token"],
        )


def get_current_user(
    lextrace_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> AuthUser:
    user = _load_user_from_token(lextrace_session)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    return user


def require_csrf(
    request: Request,
    lextrace_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    x_csrf_token: str | None = Header(default=None, alias=CSRF_HEADER_NAME),
) -> AuthUser:
    """Validate both session cookie AND matching CSRF header for state-changing endpoints."""
    user = _load_user_from_token(lextrace_session)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        if not x_csrf_token or not secrets.compare_digest(x_csrf_token, user.csrf_token):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or missing CSRF token.")
    return user
