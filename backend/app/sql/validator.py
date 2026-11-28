from dataclasses import dataclass

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

from app.core.errors import AppError

_DML_DDL_TYPES: tuple[type[exp.Expression], ...] = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Merge,
    exp.Create,
    exp.Drop,
    exp.Alter,
    exp.Command,
    exp.Transaction,
    exp.Commit,
    exp.Rollback,
    exp.TruncateTable,
    exp.Grant,
    exp.Set,
)

_DENIED_FUNC_EXACT = frozenset(
    {
        "pg_read_file",
        "pg_read_binary_file",
        "pg_ls_dir",
        "pg_stat_file",
        "set_config",
        "current_setting",
        "pg_terminate_backend",
        "pg_cancel_backend",
        "pg_reload_conf",
        "query_to_xml",
    }
)

_DENIED_FUNC_PREFIXES = ("pg_sleep", "lo_", "dblink", "copy", "pg_")
_ALLOWED_PG_FUNCS: frozenset[str] = frozenset()


@dataclass(frozen=True)
class ValidatedSQL:
    """SQL that has passed all 8 AST safety layers and been re-rendered."""

    sql: str
    tables: tuple[str, ...]


class SQLRejected(AppError):
    """Raised when SQL fails any safety validation layer."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(
            message,
            code="SQL_REJECTED",
            status_code=422,
            details={"reason": reason},
        )
        self.reason = reason


def _is_denied_function(name: str) -> bool:
    low = name.lower()
    if low in _ALLOWED_PG_FUNCS:
        return False
    if low in _DENIED_FUNC_EXACT:
        return True
    return any(low.startswith(prefix) for prefix in _DENIED_FUNC_PREFIXES)


def validate_sql(
    sql: str,
    *,
    allowed_schema: str,
    allowed_tables: set[str] | None = None,
    max_rows: int = 500,
) -> ValidatedSQL:
    """Validate SQL through all 8 safety layers and return re-rendered ValidatedSQL."""
    if not sql or not sql.strip():
        raise SQLRejected("EMPTY", "SQL query is empty.")

    # Layer 1: Parse with sqlglot (postgres dialect)
    try:
        parsed = sqlglot.parse(sql, read="postgres")
    except ParseError as exc:
        raise SQLRejected("PARSE_ERROR", f"Invalid SQL syntax: {exc}") from exc

    statements = [stmt for stmt in parsed if stmt is not None]
    if not statements:
        raise SQLRejected("EMPTY", "SQL query is empty.")

    # Layer 2: Exactly one statement
    if len(statements) != 1:
        raise SQLRejected("MULTIPLE_STATEMENTS", "Only a single SQL statement is allowed.")

    tree = statements[0]

    # Layer 3: Root node must be a read query
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise SQLRejected("NOT_SELECT", "Only read-only SELECT queries are allowed.")

    # Layer 4: Walk whole tree for DML/DDL anywhere (e.g. data-modifying CTEs)
    for node in tree.walk():
        if isinstance(node, _DML_DDL_TYPES):
            raise SQLRejected("DML_IN_TREE", "Modifying or DDL statements are not allowed.")

    # Layer 6a: SELECT ... INTO and locking clauses (FOR UPDATE / FOR SHARE)
    if tree.find(exp.Into) is not None:
        raise SQLRejected("SELECT_INTO", "SELECT ... INTO is not allowed.")
    if tree.find(exp.Lock) is not None:
        raise SQLRejected("LOCKING_CLAUSE", "Locking clauses (FOR UPDATE/SHARE) are not allowed.")

    # Layer 6b: Function denylist
    for fn in tree.find_all(exp.Func):
        fn_name = fn.sql_name() if hasattr(fn, "sql_name") else ""
        if isinstance(fn, exp.Anonymous):
            fn_name = fn.name
        if fn_name and _is_denied_function(fn_name):
            raise SQLRejected("FUNCTION_NOT_ALLOWED", f"Function '{fn_name}' is not allowed.")

    # Layer 5: Table allowlist + schema qualification
    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE) if cte.alias_or_name}
    referenced_tables: set[str] = set()
    allowed_schema_low = allowed_schema.lower()
    allowed_tables_low = {t.lower() for t in allowed_tables} if allowed_tables is not None else None

    for table in tree.find_all(exp.Table):
        t_name = table.name.lower() if table.name else ""
        t_schema = table.db.lower() if table.db else ""

        if not t_schema and t_name in cte_names:
            continue

        if t_schema and t_schema != allowed_schema_low:
            raise SQLRejected(
                "SCHEMA_NOT_ALLOWED",
                f"Schema '{table.db}' is not allowed for this data source.",
            )

        if allowed_tables_low is not None and t_name not in allowed_tables_low:
            raise SQLRejected(
                "TABLE_NOT_ALLOWED",
                f"Table '{table.name}' is not available in this data source.",
            )

        if t_name:
            referenced_tables.add(t_name)
        table.set("db", exp.to_identifier(allowed_schema))

    # Layer 7: Enforce LIMIT <= max_rows
    limit_node = tree.args.get("limit")
    if isinstance(limit_node, exp.Limit) and isinstance(limit_node.expression, exp.Literal):
        try:
            current_limit = int(limit_node.expression.this)
            if current_limit > max_rows or current_limit <= 0:
                tree.limit(max_rows, copy=False)
        except ValueError:
            tree.limit(max_rows, copy=False)
    else:
        tree.limit(max_rows, copy=False)

    # Layer 8: Re-render SQL from AST (strip comments)
    rendered = tree.sql(dialect="postgres", comments=False)
    return ValidatedSQL(sql=rendered, tables=tuple(sorted(referenced_tables)))
