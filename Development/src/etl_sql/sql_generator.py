from __future__ import annotations

import logging
from typing import Iterable, Iterator, List, Literal, Optional, Sequence

from .transformer import AssessmentRow


OnConflictMode = Literal["do_nothing", "update"]


COL_ORDER: Sequence[str] = (
    "group_number",
    "chest_number",
    "assessor_name",
    "assesor_grade",
    "text",
)


def _escape_literal(value: str) -> str:
    return value.replace("'", "''")


def _format_value(value: Optional[object]) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int,)):
        return str(value)
    # For any other type, treat as string
    s = str(value)
    return f"'{_escape_literal(s)}'"


def _values_tuple(row: AssessmentRow) -> str:
    values = [
        _format_value(row.group_number),
        _format_value(row.chest_number),
        _format_value(row.assessor_name),
        _format_value(row.assesor_grade),
        _format_value(row.text),
    ]
    return f"({', '.join(values)})"


def _quote_ident(ident: str) -> str:
    return '"' + ident.replace('"', '""') + '"'


def _quote_table(table: str) -> str:
    parts = [p for p in table.split(".") if p]
    if not parts:
        raise ValueError("Invalid table name.")
    return ".".join(_quote_ident(p) for p in parts)


def _format_conflict(conflict_target: Optional[str], mode: OnConflictMode) -> str:
    if not conflict_target:
        return ""
    # Split target by comma to safely quote identifiers
    cols = [c.strip() for c in conflict_target.split(",") if c.strip()]
    if not cols:
        raise ValueError("conflict-target provided but no columns parsed")
    target = ", ".join(_quote_ident(c) for c in cols)
    if mode == "do_nothing":
        return f" ON CONFLICT ({target}) DO NOTHING"
    # update
    # Only update non-key columns: assessor_name, assesor_grade, text
    set_cols = [
        f"{_quote_ident('assessor_name')} = EXCLUDED.{_quote_ident('assessor_name')}",
        f"{_quote_ident('assesor_grade')} = EXCLUDED.{_quote_ident('assesor_grade')}",
        f"{_quote_ident('text')} = EXCLUDED.{_quote_ident('text')}",
    ]
    return f" ON CONFLICT ({target}) DO UPDATE SET\n  " + ",\n  ".join(set_cols)


def generate_insert_statements(
    rows: Iterable[AssessmentRow],
    *,
    table: str,
    conflict_target: Optional[str],
    on_conflict: OnConflictMode,
    batch_size: int,
    logger: logging.Logger,
) -> Iterator[str]:
    if batch_size <= 0:
        raise ValueError("batch-size must be positive")

    qtable = _quote_table(table)
    col_list = ", ".join(_quote_ident(c) for c in COL_ORDER)
    conflict_clause = _format_conflict(conflict_target, on_conflict)

    batch: List[str] = []
    count = 0
    for row in rows:
        batch.append(_values_tuple(row))
        count += 1
        if len(batch) >= batch_size:
            values_sql = ",\n  ".join(batch)
            sql = f"INSERT INTO {qtable} ({col_list})\nVALUES\n  {values_sql}{conflict_clause};"
            yield sql
            batch.clear()

    if batch:
        values_sql = ",\n  ".join(batch)
        sql = f"INSERT INTO {qtable} ({col_list})\nVALUES\n  {values_sql}{conflict_clause};"
        yield sql
        batch.clear()

    logger.info("Generated SQL for %d rows", count)

