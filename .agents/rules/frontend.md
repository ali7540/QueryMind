---
trigger: glob
description: Frontend conventions for the Next.js app.
globs: "frontend/**/*.ts, frontend/**/*.tsx"
---

# Frontend rules

- Routes (App Router): `/login`, `/register`, `/chat`, `/chat/[conversationId]`, `/saved`,
  `/data`, `/eval` (plus dev-only `/dev/charts`, disabled in production). Everything except login/register is behind the auth guard in
  `src/app/(app)/layout.tsx`.
- `next.config` rewrites `/api/:path*` → `${BACKEND_URL}/api/:path*`.
- Auth state: `src/lib/auth.tsx` context holds the access token in memory; on 401 it calls
  `/api/auth/refresh` once, then retries; on failure redirect to `/login`.
- The answer card (`components/AnswerCard.tsx`) always shows, in this order:
  explanation → chart (if chart_spec.type != "table") → results table → collapsible SQL panel
  (editable, "Run" and "Explain" buttons) → actions (save, download CSV).
- Errors from the API are shown in plain language using `error.code` → message map in
  `src/lib/errors.ts`; never show stack traces.
- Charts are driven only by `chart_spec` from the API; the frontend does not guess chart types.
- Keep the UI clean and neutral: shadcn defaults, one accent colour, dark mode supported.
