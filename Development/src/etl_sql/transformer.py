from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Generator, Iterable, Iterator, Optional, Sequence, Tuple

from .io_utils import RawRow


@dataclass(frozen=True)
class AssessmentRow:
    group_number: Optional[int]
    chest_number: Optional[int]
    assessor_name: Optional[str]
    assesor_grade: Optional[int]
    text: Optional[str]


def _parse_int(value: Optional[str]) -> Optional[int]:
    if value is None:
        return None
    try:
        # allow floats that are integer-like (e.g., "95.0")
        if "." in value or "e" in value.lower():
            f = float(value)
            if f.is_integer():
                return int(f)
            # Non-integer floats are not accepted for int fields
            raise ValueError(f"Non-integer numeric value '{value}'")
        return int(value)
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Invalid integer value '{value}'") from exc


def _all_empty(values: Sequence[Optional[object]]) -> bool:
    return all(v is None or (isinstance(v, str) and v.strip() == "") for v in values)


def _build_assessment(
    group: Optional[str],
    chest: Optional[str],
    name: Optional[str],
    grade: Optional[str],
    text: Optional[str],
) -> AssessmentRow:
    g = _parse_int(group) if group is not None else None
    c = _parse_int(chest) if chest is not None else None
    a = name if (name is not None and name != "") else None
    gr: Optional[int]
    gr = _parse_int(grade) if grade is not None else None
    t = text if (text is not None and text != "") else None
    return AssessmentRow(group_number=g, chest_number=c, assessor_name=a, assesor_grade=gr, text=t)


def iter_assessment_rows(
    raw_rows: Iterable[RawRow],
    *,
    force: bool,
    logger: logging.Logger,
) -> Iterator[AssessmentRow]:
    """Transform raw input rows into assessment rows.

    - Produces up to 2 AssessmentRow per raw input row (first and second assessors)
    - Skips empty outputs (all fields None)
    - If parsing numeric fields fails and `force` is True, logs and skips that assessment
      (but continues with the other assessment if present). Otherwise raises.
    """
    total_in = 0
    total_out = 0
    for rr in raw_rows:
        total_in += 1

        # First assessment
        try:
            first = _build_assessment(rr.A, rr.B, rr.D, rr.E, rr.F)
            if not _all_empty([first.group_number, first.chest_number, first.assessor_name, first.assesor_grade, first.text]):
                yield first
                total_out += 1
        except ValueError as exc:
            if force:
                logger.warning("Skipping first assessment at input row %d: %s", total_in, exc)
            else:
                raise

        # Second assessment
        try:
            second = _build_assessment(rr.P, rr.Q, rr.S, rr.T, rr.U)
            if not _all_empty([second.group_number, second.chest_number, second.assessor_name, second.assesor_grade, second.text]):
                yield second
                total_out += 1
        except ValueError as exc:
            if force:
                logger.warning("Skipping second assessment at input row %d: %s", total_in, exc)
            else:
                raise

    logger.info("Transformed %d input rows into %d assessment rows", total_in, total_out)

