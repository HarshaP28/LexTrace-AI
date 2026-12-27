# Security Policy & Controls — LexTrace AI

## Implemented Security Controls

1. **Authentication & Sessions**
   - Passwords hashed with **Argon2id** (`argon2-cffi`, `time_cost=2, memory_cost=32768`).
   - Session tokens are 256-bit random values (`secrets.token_urlsafe(32)`); only their **SHA-256 hash** is stored in SQLite.
   - Cookies are `HttpOnly`, `SameSite=Lax`, and configurable `Secure` (`SESSION_COOKIE_SECURE=true` in HTTPS production).
   - Logout deletes the server-side session row immediately.
2. **CSRF Protection**
   - Every state-changing request (`POST`, `PUT`, `PATCH`, `DELETE`) requires an exact constant-time match (`secrets.compare_digest`) between the `X-CSRF-Token` header and the DB session's CSRF token.
3. **Per-User Authorization**
   - Every matter, thread, message, pin, search, export, and delete SQL query scopes strictly by `user_id`. Cross-user access returns `404`.
4. **Input, Upload & Injection Hardening**
   - FTS5 user tokens are double-quoted so operators (`AND`/`OR`/`NOT`/`NEAR`) cannot break query syntax.
   - All SQL uses parameterized placeholders (`?`) — zero string interpolation of user input.
   - Uploads verify extension, **magic bytes (`%PDF-`)**, size limit (`MAX_UPLOAD_MB`), and sanitize filenames against path traversal (`../../`).
   - Uploaded HTML strips `<script>`, `<iframe>`, `<object>`, `<embed>`, `<svg>`, `<form>`.
   - Printable HTML exports escape every field via `html.escape()` and enforce a restrictive `Content-Security-Policy`.
   - Prompt-injection guard blocks instruction-override attempts before reaching any LLM; statutory/uploaded content is wrapped inside `<evidence>` tags with closing-tag escaping.
5. **Rate Limiting & Headers**
   - Sliding-window rate limiters on auth, research, and upload routes.
   - Security headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`.
6. **Secret & Privacy Hygiene**
   - API keys live exclusively in `.env` (gitignored); `/api/system/status` never returns keys.
   - Structured JSON logs scrub sensitive keys (`password`, `api_key`, `cookie`, `secret`, `token`, `csrf_token`).
   - External LLM usage is explicitly disclosed in the UI; default mode is 100% offline Extractive Mode.
   - `audit_logs` records operational telemetry only — never raw private legal text.

## Production Recommendations

- Replace `APP_SECRET_KEY`, `SEED_ADMIN_EMAIL`, and `SEED_ADMIN_PASSWORD` in `.env`.
- Terminate TLS (HTTPS) in front of Nginx and set `SESSION_COOKIE_SECURE=true`.
- Do not upload privileged client documents when an external LLM provider (`gemini` / `openai_compat`) is enabled without client consent.
