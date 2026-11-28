from typing import Literal

from pydantic import BaseModel, Field

from app.sql.serialize import JsonScalar

ChartType = Literal["table", "number", "bar", "line", "pie", "scatter"]


class ChartHint(BaseModel):
    type: ChartType = "table"
    x: str | None = None
    y: list[str] = Field(default_factory=list)
    series: str | None = None


class ChartSpec(BaseModel):
    type: ChartType
    x: str | None = None
    y: list[str] = Field(default_factory=list)
    series: str | None = None
    title: str | None = None


def select_chart(
    columns: list[dict[str, str]],
    rows: list[list[JsonScalar]],
    hint: ChartHint | None = None,
    *,
    title: str | None = None,
) -> ChartSpec:
    """Choose a valid ChartSpec from the actual result shape, overriding invalid hints."""
    if not columns or not rows:
        return ChartSpec(type="table", title=title)

    num_cols = [c["name"] for c in columns if c["type"] == "number"]
    date_cols = [c["name"] for c in columns if c["type"] == "date"]
    text_cols = [c["name"] for c in columns if c["type"] == "string"]
    n_rows = len(rows)

    # 1. 1 row x 1 numeric column -> number
    if n_rows == 1 and len(columns) == 1 and len(num_cols) == 1:
        return ChartSpec(type="number", y=[num_cols[0]], title=title)

    # 2. date/timestamp column + >= 1 numeric, >= 3 rows -> line
    if date_cols and num_cols and n_rows >= 3:
        x_col = hint.x if (hint and hint.x in date_cols) else date_cols[0]
        y_cols = _pick_y_cols(num_cols, hint)
        return ChartSpec(
            type="line",
            x=x_col,
            y=y_cols,
            series=hint.series if hint else None,
            title=title,
        )

    # 3. 1 text column + >= 1 numeric, 2..25 rows -> bar (or pie if hint=pie, <=6 rows, >=0)
    if len(text_cols) == 1 and num_cols and 2 <= n_rows <= 25:
        x_col = text_cols[0]
        y_cols = _pick_y_cols(num_cols, hint)
        if hint and hint.type == "pie" and n_rows <= 6 and len(y_cols) == 1:
            y_idx = next(i for i, c in enumerate(columns) if c["name"] == y_cols[0])
            vals = [row[y_idx] for row in rows if row[y_idx] is not None]
            if vals and all(isinstance(v, (int, float)) and v >= 0 for v in vals):
                return ChartSpec(type="pie", x=x_col, y=[y_cols[0]], title=title)
        return ChartSpec(type="bar", x=x_col, y=y_cols, title=title)

    # 4. 2 numeric columns (and no date/text), >= 5 rows -> scatter
    if len(num_cols) >= 2 and not date_cols and not text_cols and n_rows >= 5:
        x_col = hint.x if (hint and hint.x in num_cols) else num_cols[0]
        remaining = [c for c in num_cols if c != x_col]
        return ChartSpec(type="scatter", x=x_col, y=[remaining[0]], title=title)

    # 5. anything else / > 25 categories -> table
    return ChartSpec(type="table", title=title)


def _pick_y_cols(num_cols: list[str], hint: ChartHint | None) -> list[str]:
    if hint and hint.y:
        valid = [c for c in hint.y if c in num_cols]
        if valid:
            return valid[:3]
    return num_cols[:3]
