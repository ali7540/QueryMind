from pathlib import Path

from pydantic import BaseModel

from app.core.config import get_settings
from app.llm.router import LLMRouter
from app.sql.validator import validate_sql


class ExplanationOut(BaseModel):
    explanation: str


async def explain_sql(
    sql: str,
    *,
    schema_name: str,
    allowed_tables: set[str] | None,
    router: LLMRouter,
) -> str:
    """Validate SQL (without executing) and generate a plain-English explanation."""
    settings = get_settings()
    validated = validate_sql(
        sql,
        allowed_schema=schema_name,
        allowed_tables=allowed_tables,
        max_rows=settings.max_rows,
    )
    prompt_path = Path(__file__).resolve().parent / "prompts" / "explain_v1.md"
    system_prompt = prompt_path.read_text(encoding="utf-8")
    res = await router.generate_json(
        system_prompt,
        f"Explain this SQL query:\n```sql\n{validated.sql}\n```",
        ExplanationOut,
    )
    return res.data.explanation
