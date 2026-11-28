import asyncio

from pydantic import BaseModel

from app.core.config import get_settings
from app.llm.router import LLMRouter, build_providers


class SmokePing(BaseModel):
    ok: bool
    note: str


async def run_smoke() -> None:
    settings = get_settings()
    providers, embed_provider = build_providers(settings)
    print(f"Configured chain: {settings.llm_provider_chain}")

    for provider in providers:
        router = LLMRouter([provider], timeout_s=float(settings.llm_timeout_s))
        try:
            res = await router.generate_json(
                "Return JSON matching the schema.",
                "Respond with ok=true and a short greeting in note.",
                SmokePing,
            )
            print(
                f"[generate_json] provider={res.provider} model={res.model} "
                f"ok={res.data.ok} note={res.data.note!r}"
            )
        except Exception as exc:
            print(f"[generate_json] provider={provider.name} model={provider.model} FAILED: {exc}")

    if embed_provider is not None:
        try:
            vecs = await embed_provider.embed(["total revenue by category"], task="query")
            print(
                f"[embed] provider={embed_provider.name} model={settings.gemini_embed_model} "
                f"count={len(vecs)} dim={len(vecs[0]) if vecs else 0}"
            )
        except Exception as exc:
            print(f"[embed] provider={embed_provider.name} FAILED: {exc}")


if __name__ == "__main__":
    asyncio.run(run_smoke())
