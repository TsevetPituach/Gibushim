from __future__ import annotations

from pathlib import Path

from etl_sql.io_utils import iter_raw_rows
from etl_sql.transformer import iter_assessment_rows
from etl_sql.sql_generator import generate_insert_statements
import logging


def test_valid_csv_transform_and_sql(tmp_path: Path) -> None:
    logger = logging.getLogger("test")
    logger.addHandler(logging.NullHandler())

    # Use provided example CSV
    repo_root = Path(__file__).resolve().parents[1]
    csv_path = repo_root / "examples" / "sample.csv"

    raw = list(iter_raw_rows(csv_path, None, logger))
    # One input row expected
    assert len(raw) == 1

    assessments = list(iter_assessment_rows(raw, force=False, logger=logger))
    assert len(assessments) == 2
    assert assessments[0].group_number == 101
    assert assessments[0].chest_number == 555
    assert assessments[0].assessor_name == "John"
    assert assessments[0].assesor_grade == 95
    assert assessments[0].text == "Great"

    assert assessments[1].group_number == 102
    assert assessments[1].chest_number == 777
    assert assessments[1].assessor_name == "Alice"
    assert assessments[1].assesor_grade == 88
    assert assessments[1].text == "Good potential"

    sql = list(
        generate_insert_statements(
            assessments,
            table="public.assessments",
            conflict_target="group_number, chest_number",
            on_conflict="update",
            batch_size=1000,
            logger=logger,
        )
    )
    assert len(sql) == 1
    out = sql[0]
    assert "INSERT INTO \"public\".\"assessments\"" in out
    assert "(101, 555, 'John', 95, 'Great')" in out
    assert "(102, 777, 'Alice', 88, 'Good potential')" in out
    assert "ON CONFLICT (\"group_number\", \"chest_number\") DO UPDATE SET" in out

