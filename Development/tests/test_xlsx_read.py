from __future__ import annotations

import logging
from pathlib import Path

import pytest


@pytest.mark.skipif(pytest.importorskip("openpyxl", reason="openpyxl not installed") is None, reason="openpyxl not installed")
def test_xlsx_read_and_transform(tmp_path: Path) -> None:
    import openpyxl  # type: ignore

    from etl_sql.io_utils import iter_raw_rows
    from etl_sql.transformer import iter_assessment_rows

    wb = openpyxl.Workbook()
    ws = wb.active
    # Place values at required columns: A(1), B(2), D(4), E(5), F(6), P(16), Q(17), S(19), T(20), U(21)
    ws.cell(row=1, column=1, value=101)
    ws.cell(row=1, column=2, value=555)
    ws.cell(row=1, column=4, value="John")
    ws.cell(row=1, column=5, value=95)
    ws.cell(row=1, column=6, value="Great")
    ws.cell(row=1, column=16, value=102)
    ws.cell(row=1, column=17, value=777)
    ws.cell(row=1, column=19, value="Alice")
    ws.cell(row=1, column=20, value=88)
    ws.cell(row=1, column=21, value="Good potential")

    xlsx = tmp_path / "in.xlsx"
    wb.save(str(xlsx))

    logger = logging.getLogger("test")
    logger.addHandler(logging.NullHandler())

    raw = list(iter_raw_rows(xlsx, None, logger))
    assert len(raw) == 1
    assessments = list(iter_assessment_rows(raw, force=False, logger=logger))
    assert len(assessments) == 2
    assert assessments[0].group_number == 101
    assert assessments[1].assessor_name == "Alice"

