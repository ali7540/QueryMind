from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

_EXCLUDED_APP_TABLES = frozenset({"eval_runs", "eval_results", "query_audit"})
_LARGE_TABLE_THRESHOLD = 200_000


async def compute_db_checksum(db: AsyncSession) -> dict[str, str]:
    """Compute per-table and schema/role checksums for olist and app schemas."""
    checksums: dict[str, str] = {}

    tables = (
        await db.execute(
            text(
                """
                SELECT table_schema, table_name
                FROM information_schema.tables
                WHERE table_schema IN ('olist', 'app')
                  AND table_type = 'BASE TABLE'
                ORDER BY table_schema, table_name
                """
            )
        )
    ).all()

    for schema_name, table_name in tables:
        if schema_name == "app" and table_name in _EXCLUDED_APP_TABLES:
            continue
        fq = f'"{schema_name}"."{table_name}"'
        count = int((await db.scalar(text(f"SELECT COUNT(*) FROM {fq}"))) or 0)
        if count < _LARGE_TABLE_THRESHOLD:
            digest = await db.scalar(
                text(
                    f"SELECT COALESCE(md5(string_agg(t::text, '' ORDER BY t::text)), 'empty') "
                    f"FROM {fq} AS t"
                )
            )
            checksums[f"{schema_name}.{table_name}"] = f"{count}:{digest}"
        else:
            first_col = await db.scalar(
                text(
                    """
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_schema = :s AND table_name = :t
                    ORDER BY ordinal_position
                    LIMIT 1
                    """
                ),
                {"s": schema_name, "t": table_name},
            )
            if first_col:
                qc = f'"{first_col}"'
                bounds = (
                    await db.execute(text(f"SELECT MIN({qc})::text, MAX({qc})::text FROM {fq}"))
                ).one()
                checksums[f"{schema_name}.{table_name}"] = f"{count}:{bounds[0]}:{bounds[1]}"
            else:
                checksums[f"{schema_name}.{table_name}"] = f"{count}"

    roles = (
        await db.execute(
            text(
                """
                SELECT rolname, rolsuper, rolcreatedb, rolcreaterole
                FROM pg_roles
                WHERE rolname NOT LIKE 'pg_%'
                ORDER BY rolname
                """
            )
        )
    ).all()
    checksums["_roles"] = ";".join(f"{r[0]}:{r[1]}:{r[2]}:{r[3]}" for r in roles)
    checksums["_tables"] = ";".join(f"{s}.{t}" for s, t in tables)
    return checksums
