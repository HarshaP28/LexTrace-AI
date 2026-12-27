"""Authentication endpoints: register, login, logout, and current session info."""

from __future__ import annotations

# pyrefly: ignore[missing-import]
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
# pyrefly: ignore[missing-import]
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.db.database import get_connection
from app.security.auth import (
    SESSION_COOKIE_NAME,
    AuthUser,
    create_session,
    create_user,
    get_current_user,
    require_csrf,
    revoke_session,
    verify_password,
)
from app.security.rate_limit import auth_limiter, client_key

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=180)
    password: str = Field(..., min_length=6, max_length=128)


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=180)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)


def _set_session_cookie(response: Response, raw_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )


@router.post("/register", status_code=201)
def register(payload: RegisterRequest, request: Request, response: Response) -> dict[str, object]:
    auth_limiter.check(client_key(request, "register"))
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=422, detail="Please enter a valid email address.")
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        exists = conn.execute("SELECT id FROM users WHERE LOWER(email) = ?", (email,)).fetchone()
        if exists:
            raise HTTPException(status_code=409, detail="An account with this email already exists.")
        user_id = create_user(conn, email=email, password=payload.password, full_name=payload.full_name, role="associate")
        raw_token, csrf_token, expires_at = create_session(conn, user_id, settings.session_ttl_hours)
    _set_session_cookie(response, raw_token)
    return {
        "user": {"id": user_id, "email": email, "full_name": payload.full_name.strip(), "role": "associate"},
        "csrf_token": csrf_token,
        "expires_at": expires_at,
    }


@router.post("/login")
def login(payload: LoginRequest, request: Request, response: Response) -> dict[str, object]:
    auth_limiter.check(client_key(request, "login"))
    email = payload.email.strip().lower()
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        row = conn.execute(
            "SELECT id, email, password_hash, full_name, role FROM users WHERE LOWER(email) = ?",
            (email,),
        ).fetchone()
        if not row or not verify_password(payload.password, row["password_hash"]):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
        raw_token, csrf_token, expires_at = create_session(conn, row["id"], settings.session_ttl_hours)
    _set_session_cookie(response, raw_token)
    return {
        "user": {"id": row["id"], "email": row["email"], "full_name": row["full_name"], "role": row["role"]},
        "csrf_token": csrf_token,
        "expires_at": expires_at,
    }


@router.post("/logout")
def logout(
    response: Response,
    _user: AuthUser = Depends(require_csrf),
    lextrace_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> dict[str, str]:
    settings = get_settings()
    if lextrace_session:
        with get_connection(settings.db_path) as conn:
            revoke_session(conn, lextrace_session)
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"status": "logged_out"}


@router.get("/me")
def me(user: AuthUser = Depends(get_current_user)) -> dict[str, object]:
    return {
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role},
        "csrf_token": user.csrf_token,
    }
