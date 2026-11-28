# ADR-0006: LLM provider fallback chain

**Status:** Accepted · 2026-11-28 · Answers PRD ADR question 4

## Context
Gemini free tier has per-minute/per-day quotas and occasional errors. The plan was
"free-tier API + local model fallback", but Ollama cannot run on Render's free instances.

## Decision
A configurable chain in `LLMRouter`:
- **Production:** `gemini` (Flash) → `gemini_fallback` (Flash-Lite, separate quota) → 503 `LLM_UNAVAILABLE`.
- **Local dev / demo laptop:** `gemini` → `ollama` (e.g. qwen2.5-coder:7b).
- **Tests / load tests:** `mock`.
Retry once per provider on 429/5xx/timeout/invalid JSON, then move on. Each answer records
which provider and model produced it.
Embeddings use Gemini only; on failure retrieval degrades to full-text search.

## Why
- Keeps the "local fallback" requirement real where it can work (dev, offline demo), and
  gives production a fallback that actually runs on free hosting.
- Mock provider makes tests deterministic and free.

## Consequences
- Fallback models are weaker; accuracy may drop during fallback. Eval can be run per
  provider (`make eval PROVIDER=ollama`) to quantify this; record results below.
- Embedding vectors are tied to one model; changing `GEMINI_EMBED_MODEL` requires `make catalog`.

## Results
| provider | accuracy | p95 latency |
|---|---|---|
| gemini (primary) | _TBD_ | _TBD_ |
| gemini_fallback | _TBD_ | _TBD_ |
| ollama (local) | _TBD_ | _TBD_ |
