---
trigger: model_decision
description: Apply when working on authentication, tokens, cookies, CSV uploads, CORS, secrets, rate limits or deployment configuration.
---

# Security rules

## Auth
- Passwords hashed with argon2 (`argon2-cffi`). Minimum length 8.
- Access token: JWT (HS256), 15-minute expiry, sent as `Authorization: Bearer`.
  Kept in memory on the frontend — never in localStorage.
- Refresh token: random 256-bit value, stored **hashed** in `app.refresh_tokens`, sent as an
  httpOnly, Secure, SameSite=Lax cookie scoped to `/api/auth`. Rotated on every refresh;
  reuse of a revoked token revokes the whole family for that user.
- Google login: verify the Google ID token server-side with `google-auth` (audience =
  GOOGLE_CLIENT_ID). Link by verified email.
- The frontend reaches the backend through a Next.js rewrite (`/api/*` → backend), so
  cookies are first-party. Keep CORS restricted to the frontend origin anyway.

## Authorization
- Every data-access query filters by `user_id` from the token. A user can only see their own
  conversations, saved queries, uploads. Return 404 (not 403) for other users' resources.
- Eval run creation (`POST /api/eval/runs`) requires role `admin`.

## CSV uploads
- Max 10 MB, max 200,000 rows, max 50 columns, `.csv` only, UTF-8 (fallback latin-1).
- Sanitize table/column names to `^[a-z_][a-z0-9_]{0,62}$`; never interpolate raw names.
- Load via `COPY ... FROM STDIN` with parameterless identifiers quoted by `psycopg.sql`/
  asyncpg `copy_records_to_table`. Each upload gets its own schema `u_<short_uuid>`.
- Max 5 uploads per user.

## Secrets & config
- Secrets only in environment variables (Render/Vercel dashboards, local `.env`).
- `.env` is git-ignored; `.env.example` lists every variable with a fake value.

## Rate limits (slowapi)
- `/api/conversations/*/ask` and `/api/query/run`: 20/minute and 300/day per user.
- `/api/auth/login` and `/register`: 10/minute per IP.
