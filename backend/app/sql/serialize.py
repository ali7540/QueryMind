import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Literal

ColumnType = Literal["number", "string", "date", "boolean"]
JsonScalar = str | int | float | bool | None


def infer_column_type(values: list[Any]) -> ColumnType:
    """Infer API column type from non-null values in a column."""
    for v in values:
        if v is None:
            continue
        if isinstance(v, bool):
            return "boolean"
        if isinstance(v, (int, float, Decimal)):
            return "number"
        if isinstance(v, (datetime, date)):
            return "date"
        return "string"
    return "string"


def serialize_value(val: Any) -> JsonScalar:
    """Convert Postgres/asyncpg scalar values to JSON-safe primitives."""
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (int, float)):
        return val
    if isinstance(val, (datetime, date, time)):
        return val.isoformat()
    if isinstance(val, uuid.UUID):
        return str(val)
    if isinstance(val, bytes):
        return val.decode("utf-8", errors="replace")
    return str(val)


def serialize_result(
    keys: list[str], raw_rows: list[tuple[Any, ...]]
) -> tuple[list[dict[str, str]], list[list[JsonScalar]]]:
    """Serialize column metadata and row matrices to JSON-safe structures."""
    columns: list[dict[str, str]] = []
    for idx, name in enumerate(keys):
        col_vals = [row[idx] for row in raw_rows]
        columns.append({"name": name, "type": infer_column_type(col_vals)})

    rows: list[list[JsonScalar]] = [[serialize_value(cell) for cell in row] for row in raw_rows]
    return columns, rows
