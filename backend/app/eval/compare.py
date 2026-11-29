import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from app.sql.serialize import JsonScalar

_ISO_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}:\d{2})?")


@dataclass(frozen=True)
class CompareResult:
    match: bool
    reason: str | None = None


def _is_number(val: JsonScalar) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _normalize_timestamp(val: str) -> str | None:
    s = val.strip()
    if not _ISO_TS_RE.match(s):
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return None


def _values_equal(a: JsonScalar, b: JsonScalar) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if _is_number(a) and _is_number(b):
        fa = float(a)
        fb = float(b)
        if math.isnan(fa) and math.isnan(fb):
            return True
        return math.isclose(fa, fb, rel_tol=1e-4, abs_tol=0.01)
    if isinstance(a, str) and isinstance(b, str):
        ta = _normalize_timestamp(a)
        tb = _normalize_timestamp(b)
        if ta is not None and tb is not None:
            return ta == tb
        return a.strip() == b.strip()
    return str(a).strip() == str(b).strip()


def _column_matches(
    gold_col: list[JsonScalar], gen_col: list[JsonScalar], *, ordered: bool
) -> bool:
    if len(gold_col) != len(gen_col):
        return False
    if ordered:
        return all(_values_equal(a, b) for a, b in zip(gold_col, gen_col, strict=True))
    # Unordered: every gold value must match a distinct generated value
    used = [False] * len(gen_col)
    for g in gold_col:
        found = False
        for idx, v in enumerate(gen_col):
            if not used[idx] and _values_equal(g, v):
                used[idx] = True
                found = True
                break
        if not found:
            return False
    return True


def _rows_equal(
    gold_rows: list[tuple[JsonScalar, ...]],
    gen_rows: list[tuple[JsonScalar, ...]],
    *,
    order_matters: bool,
) -> CompareResult:
    if order_matters:
        for idx, (gr, cr) in enumerate(zip(gold_rows, gen_rows, strict=True)):
            if not all(_values_equal(a, b) for a, b in zip(gr, cr, strict=True)):
                return CompareResult(match=False, reason=f"wrong_order_or_value_at_row_{idx}")
        return CompareResult(match=True)

    # Unordered multiset comparison
    remaining = list(gen_rows)
    for gr in gold_rows:
        matched_idx: int | None = None
        for idx, cr in enumerate(remaining):
            if all(_values_equal(a, b) for a, b in zip(gr, cr, strict=True)):
                matched_idx = idx
                break
        if matched_idx is None:
            return CompareResult(match=False, reason="wrong_values")
        remaining.pop(matched_idx)
    return CompareResult(match=True)


def compare_results(
    gold_rows: list[list[JsonScalar]],
    gen_rows: list[list[JsonScalar]],
    *,
    order_matters: bool = False,
) -> CompareResult:
    """Compare gold and generated result sets per ADR-0008 and docs/EVAL.md."""
    if len(gold_rows) != len(gen_rows):
        return CompareResult(match=False, reason="wrong_rows")
    if not gold_rows:
        return CompareResult(match=True)

    n_gold_cols = len(gold_rows[0])
    n_gen_cols = len(gen_rows[0])
    if n_gen_cols < n_gold_cols:
        return CompareResult(match=False, reason="missing_columns")

    gold_cols = [[row[c] for row in gold_rows] for c in range(n_gold_cols)]
    gen_cols = [[row[c] for row in gen_rows] for c in range(n_gen_cols)]

    # Backtracking column matching (handles extra columns and renamed columns)
    candidates: list[list[int]] = []
    for gc in gold_cols:
        cands = [
            j for j, cc in enumerate(gen_cols) if _column_matches(gc, cc, ordered=order_matters)
        ]
        if not cands:
            if order_matters and compare_results(gold_rows, gen_rows, order_matters=False).match:
                return CompareResult(match=False, reason="wrong_order")
            return CompareResult(match=False, reason="wrong_values")
        candidates.append(cands)

    # Sort by fewest candidates first for fast backtracking
    order = sorted(range(n_gold_cols), key=lambda i: len(candidates[i]))
    chosen = [-1] * n_gold_cols
    used_gen: set[int] = set()

    def _backtrack(pos: int) -> bool:
        if pos == n_gold_cols:
            projected_gen = [tuple(row[chosen[c]] for c in range(n_gold_cols)) for row in gen_rows]
            projected_gold = [tuple(row) for row in gold_rows]
            return _rows_equal(projected_gold, projected_gen, order_matters=order_matters).match

        col_idx = order[pos]
        for gen_idx in candidates[col_idx]:
            if gen_idx in used_gen:
                continue
            used_gen.add(gen_idx)
            chosen[col_idx] = gen_idx
            if _backtrack(pos + 1):
                return True
            used_gen.remove(gen_idx)
            chosen[col_idx] = -1
        return False

    if _backtrack(0):
        return CompareResult(match=True)

    # Check if unordered matches when order_matters=True to distinguish wrong_order vs wrong_values
    if order_matters:
        unordered = compare_results(gold_rows, gen_rows, order_matters=False)
        if unordered.match:
            return CompareResult(match=False, reason="wrong_order")

    _ = Counter()
    return CompareResult(match=False, reason="wrong_values")
