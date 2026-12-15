"""SQL Validation Engine (SQLGlot).

Every LLM-generated query MUST pass through validate_sql() before it can touch the
database. The returned ValidationResult.sql is re-serialized from the parsed AST, and
that string (never the raw LLM output) is what the executor runs.

Design: fail closed. Anything unexpected (parser crash, unknown node, odd construct)
is a rejection, not a pass-through. The read-only DB role, statement timeout and fetch
cap in the executor are separate, independent layers behind this one.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import traverse_scope

from app.config import get_settings
from app.core import schema_catalog as catalog
from app.core.errors import SQLValidationError

logger = logging.getLogger("querypilot.validator")

DIALECT = "postgres"
MAX_SQL_LENGTH = 3000
MAX_JOINS = 6
MAX_SELECTS = 10

_MSG_GENERIC = "The generated query was rejected by the safety checks."
_MSG_READONLY = "Only a single read-only SELECT query is allowed."
_MSG_INVALID = "The generated SQL was not valid."
_MSG_TABLE = "The query refers to a table that doesn't exist in the demo database."
_MSG_COLUMN = "The query refers to a column that doesn't exist (or is ambiguous)."
_MSG_FUNCTION = "The query uses a function that isn't permitted."
_MSG_COMPLEX = "The generated query was too large or complex."


def _classes(*names: str) -> tuple[type, ...]:
    """Resolve sqlglot node classes by name, skipping any this version lacks."""
    return tuple(getattr(exp, n) for n in names if hasattr(exp, n))


# Root statement must be one of these.
_ALLOWED_ROOTS = _classes("Select", "Union", "Intersect", "Except")

# These node types are rejected anywhere in the tree (including inside CTEs/subqueries).
_FORBIDDEN_NODES = _classes(
    # DML / DDL / admin
    "Insert", "Update", "Delete", "Merge", "Create", "Drop", "Alter", "AlterTable",
    "AlterColumn", "AlterRename", "TruncateTable", "Command", "Set", "SetItem", "Use",
    "Copy", "Grant", "Revoke", "Transaction", "Commit", "Rollback", "Pragma", "Show",
    "Describe", "Analyze", "Kill", "Cache", "Uncache", "Refresh", "LoadData", "Comment",
    # SELECT ... INTO, FOR UPDATE / FOR SHARE
    "Into", "Lock",
    # Set-returning / lateral constructs and FETCH FIRST (use LIMIT instead)
    "Lateral", "Unnest", "Fetch",
    # Bind parameters / session variables: the model must emit literal SQL
    "Placeholder", "Parameter", "SessionParameter",
)

# Typed sqlglot function nodes the demo is allowed to use (by class name).
# And/Or are Func subclasses in sqlglot, hence listed.
_ALLOWED_FUNC_CLASSES = frozenset({
    # boolean connectors / predicates
    "And", "Or", "Xor", "Exists",
    # aggregates
    "Count", "Sum", "Avg", "Min", "Max", "Stddev", "StddevPop", "StddevSamp",
    "Variance", "VariancePop", "GroupConcat",
    # conditional / null handling
    "Case", "If", "Coalesce", "Nullif", "Greatest", "Least", "Cast",
    # math
    "Abs", "Ceil", "Floor", "Round", "Sqrt", "Sign", "Ln", "Log", "Exp",
    # strings
    "Lower", "Upper", "Length", "Trim", "Substring", "Concat", "ConcatWs", "Replace",
    "Left", "Right", "Initcap", "StrPosition", "SplitPart", "Lpad", "Rpad",
    # dates
    "Extract", "TimestampTrunc", "DateTrunc", "DatetimeTrunc", "TimeToStr", "ToChar",
    "CurrentDate", "CurrentTimestamp", "CurrentTime", "DateAdd", "DateSub", "DateDiff",
    "Year", "Month", "Day", "Quarter", "Week", "DayOfWeek",
    # window functions
    "RowNumber", "Rank", "DenseRank", "PercentRank", "CumeDist", "Ntile", "Lag",
    "Lead", "FirstValue", "LastValue", "NthValue",
})

# Functions sqlglot does not model (parsed as Anonymous), matched by upper-case name.
_ALLOWED_ANONYMOUS_FUNCS = frozenset({"AGE", "DATE_PART", "TRUNC"})

# CAST targets allowed (blocks things like ::regclass / ::oid).
_ALLOWED_CAST_TYPES = frozenset(
    getattr(exp.DataType.Type, n)
    for n in (
        "INT", "BIGINT", "SMALLINT", "TINYINT", "DECIMAL", "FLOAT", "DOUBLE",
        "TEXT", "VARCHAR", "CHAR", "DATE", "TIMESTAMP", "TIMESTAMPTZ", "BOOLEAN", "TIME",
    )
    if hasattr(exp.DataType.Type, n)
)


@dataclass(frozen=True)
class ValidationResult:
    sql: str                      # the ONLY string the executor may run
    original_sql: str
    tables: tuple[str, ...]
    notes: tuple[str, ...] = ()   # e.g. "Added LIMIT 100"


def _reject(detail: str, user_message: str = _MSG_GENERIC) -> SQLValidationError:
    return SQLValidationError(detail=detail, user_message=user_message)


def _ident_name(ident: exp.Identifier) -> str:
    """Postgres folds unquoted identifiers to lower case; quoted ones are exact."""
    return ident.name if ident.args.get("quoted") else ident.name.lower()


def _parse_single(text: str) -> exp.Expression:
    try:
        statements = [s for s in sqlglot.parse(text, dialect=DIALECT) if s is not None]
    except Exception as e:  # ParseError, TokenError, RecursionError, ...
        raise _reject(f"Parse failure: {type(e).__name__}: {e}", _MSG_INVALID) from e
    if not statements:
        raise _reject("No statement found", _MSG_INVALID)
    if len(statements) > 1:
        raise _reject(f"{len(statements)} statements found; exactly one is allowed", _MSG_READONLY)
    return statements[0]


def _check_root_and_forbidden(root: exp.Expression) -> None:
    if not isinstance(root, _ALLOWED_ROOTS):
        raise _reject(f"Root statement is {type(root).__name__}, not SELECT", _MSG_READONLY)

    for node in root.find_all(exp.Expression):
        if isinstance(node, _FORBIDDEN_NODES):
            raise _reject(f"Forbidden construct: {type(node).__name__}", _MSG_READONLY)
        if isinstance(node, exp.With) and node.args.get("recursive"):
            raise _reject("Recursive CTEs are not allowed", _MSG_GENERIC)


def _check_functions(root: exp.Expression) -> None:
    for node in root.find_all(exp.Func):
        if isinstance(node, exp.Anonymous):
            name = str(node.name).upper()
            if name not in _ALLOWED_ANONYMOUS_FUNCS:
                raise _reject(f"Function not allowed: {name}", _MSG_FUNCTION)
            continue
        if isinstance(node, exp.Cast):
            target = node.args.get("to")
            if not isinstance(target, exp.DataType) or target.this not in _ALLOWED_CAST_TYPES:
                raise _reject(f"Cast target not allowed: {target.sql() if target else None}", _MSG_FUNCTION)
            continue
        if type(node).__name__ not in _ALLOWED_FUNC_CLASSES:
            raise _reject(f"Function not allowed: {type(node).__name__}", _MSG_FUNCTION)


def _check_tables(root: exp.Expression) -> tuple[str, ...]:
    """Every table must be one of the five demo tables (or a CTE defined in the query)."""
    cte_names = {c.alias.lower() for c in root.find_all(exp.CTE) if c.alias}

    # Pass 1: structural check of every Table node in the tree (completeness backstop).
    for table in root.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier):
            raise _reject("Table functions are not allowed in FROM", _MSG_TABLE)
        if table.args.get("db") or table.args.get("catalog"):
            raise _reject(f"Schema-qualified table not allowed: {table.sql()}", _MSG_TABLE)
        name = _ident_name(table.this)
        if name not in catalog.CATALOG and name not in cte_names:
            raise _reject(f"Unknown table: {name}", _MSG_TABLE)

    # Pass 2: scope-aware check. A name that resolves to a *real* table at the point of
    # use must be in the catalog, even if a CTE of the same name is defined elsewhere
    # (e.g. WITH a AS (SELECT * FROM pg_user), pg_user AS (SELECT 1) ...).
    real_tables: set[str] = set()
    try:
        scopes = traverse_scope(root)
    except Exception as e:
        raise _reject(f"Scope analysis failed: {type(e).__name__}: {e}", _MSG_INVALID) from e
    for scope in scopes:
        for source in scope.sources.values():
            if isinstance(source, exp.Table):
                name = _ident_name(source.this)
                if name not in catalog.CATALOG:
                    raise _reject(f"Unknown table: {name}", _MSG_TABLE)
                real_tables.add(name)

    if not real_tables:
        raise _reject("Query does not read from any demo table", _MSG_TABLE)
    return tuple(sorted(real_tables))


def _check_complexity(root: exp.Expression) -> None:
    joins = sum(1 for _ in root.find_all(exp.Join))
    selects = sum(1 for _ in root.find_all(exp.Select))
    if joins > MAX_JOINS:
        raise _reject(f"Too many joins: {joins} > {MAX_JOINS}", _MSG_COMPLEX)
    if selects > MAX_SELECTS:
        raise _reject(f"Too many SELECTs: {selects} > {MAX_SELECTS}", _MSG_COMPLEX)


def _check_columns(root: exp.Expression) -> None:
    """Resolve every column against the catalog (handles aliases, CTEs, subqueries)."""
    schema = {
        t.name: {c.name: c.type for c in t.columns} for t in catalog.CATALOG.values()
    }
    try:
        qualify(
            root.copy(),
            schema=schema,
            dialect=DIALECT,
            validate_qualify_columns=True,
            identify=False,
        )
    except Exception as e:  # OptimizeError, SchemaError, anything unexpected -> reject
        raise _reject(f"Column resolution failed: {type(e).__name__}: {e}", _MSG_COLUMN) from e


def _enforce_limit(root: exp.Expression, max_rows: int) -> str | None:
    limit = root.args.get("limit")
    if limit is None:
        root.set("limit", exp.Limit(expression=exp.Literal.number(max_rows)))
        return f"Added LIMIT {max_rows}"
    if not isinstance(limit, exp.Limit):
        raise _reject(f"Unsupported row-limit construct: {type(limit).__name__}", _MSG_READONLY)

    count = limit.args.get("expression")
    if isinstance(count, exp.Literal) and not count.is_string and count.name.isdigit():
        if int(count.name) > max_rows:
            limit.set("expression", exp.Literal.number(max_rows))
            return f"Reduced LIMIT to {max_rows}"
        return None

    # LIMIT ALL, LIMIT NULL, LIMIT <expression>, negative numbers, ...
    limit.set("expression", exp.Literal.number(max_rows))
    return f"Replaced non-numeric LIMIT with {max_rows}"


def validate_sql(sql: str, max_rows: int | None = None) -> ValidationResult:
    """Validate LLM-generated SQL. Returns the normalized SQL to execute, or raises
    SQLValidationError (whose .detail is for logs / LLM retry, .user_message is safe
    to show to the user)."""
    if max_rows is None:
        max_rows = get_settings().max_rows

    if not isinstance(sql, str):
        raise _reject("SQL is not a string", _MSG_INVALID)
    text = sql.strip()
    if not text:
        raise _reject("Empty SQL", _MSG_INVALID)
    if "\x00" in text:
        raise _reject("NUL byte in SQL", _MSG_INVALID)
    if len(text) > MAX_SQL_LENGTH:
        raise _reject(f"SQL too long: {len(text)} > {MAX_SQL_LENGTH}", _MSG_COMPLEX)

    root = _parse_single(text)
    _check_root_and_forbidden(root)
    _check_functions(root)
    tables = _check_tables(root)
    _check_complexity(root)
    _check_columns(root)

    notes: list[str] = []
    note = _enforce_limit(root, max_rows)
    if note:
        notes.append(note)

    try:
        normalized = root.sql(dialect=DIALECT, comments=False, pretty=True)
    except Exception as e:
        raise _reject(f"Serialization failed: {type(e).__name__}: {e}", _MSG_INVALID) from e

    # Defence in depth: re-parse what we are about to run and re-check its shape.
    again = _parse_single(normalized)
    if not isinstance(again, _ALLOWED_ROOTS) or again.args.get("limit") is None:
        raise _reject("Normalized SQL failed re-check", _MSG_GENERIC)

    logger.info("SQL accepted (tables=%s, notes=%s)", tables, notes)
    return ValidationResult(sql=normalized, original_sql=sql, tables=tables, notes=tuple(notes))