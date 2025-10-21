from __future__ import annotations

from pathlib import Path
import io
import logging

from etl_sql.io_utils import iter_raw_rows


def test_missing_columns_csv(tmp_path: Path) -> None:
    # Create a CSV with too few columns (< 21)
    p = tmp_path / "short.csv"
    p.write_text("1,2,3,4\n", encoding="utf-8")

    logger = logging.getLogger("test")
    logger.addHandler(logging.NullHandler())

    try:
        list(iter_raw_rows(p, None, logger))
        assert False, "Expected ValueError due to insufficient columns"
    except ValueError as exc:
        assert "requires at least" in str(exc)

