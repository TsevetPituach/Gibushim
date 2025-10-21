from __future__ import annotations

import csv
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional


# Required columns mapped to zero-based indices for delimited files
REQUIRED_COLUMNS: Dict[str, int] = {
    "A": 0,
    "B": 1,
    "D": 3,
    "E": 4,
    "F": 5,
    "P": 15,
    "Q": 16,
    "S": 18,
    "T": 19,
    "U": 20,
}


MAX_REQUIRED_INDEX: int = max(REQUIRED_COLUMNS.values())


@dataclass(frozen=True)
class RawRow:
    """Raw row mapping by Excel-like letters to string values (or None)."""

    A: Optional[str]
    B: Optional[str]
    D: Optional[str]
    E: Optional[str]
    F: Optional[str]
    P: Optional[str]
    Q: Optional[str]
    S: Optional[str]
    T: Optional[str]
    U: Optional[str]

    def as_dict(self) -> Dict[str, Optional[str]]:
        return {
            "A": self.A,
            "B": self.B,
            "D": self.D,
            "E": self.E,
            "F": self.F,
            "P": self.P,
            "Q": self.Q,
            "S": self.S,
            "T": self.T,
            "U": self.U,
        }


def _normalize_cell(value: object) -> Optional[str]:
    if value is None:
        return None
    s = str(value).strip()
    return s if s != "" else None


def _looks_like_letter_header(cells: List[Optional[str]]) -> bool:
    """Detect if the first row is a header with Excel letters.

    Returns True if the required positions contain their own letters.
    """
    for letter, idx in REQUIRED_COLUMNS.items():
        if idx >= len(cells):
            return False
        val = cells[idx]
        if (val or "").strip().upper() != letter:
            return False
    return True


def _validate_min_columns(ncols: int, source_desc: str) -> None:
    if ncols <= MAX_REQUIRED_INDEX:
        raise ValueError(
            f"{source_desc}: requires at least {MAX_REQUIRED_INDEX + 1} columns, got {ncols}."
        )


def _row_to_raw(cells: List[Optional[str]]) -> RawRow:
    # Ensure list long enough; missing entries become None
    extended = list(cells) + [None] * (MAX_REQUIRED_INDEX + 1 - len(cells))
    return RawRow(
        A=_normalize_cell(extended[REQUIRED_COLUMNS["A"]]),
        B=_normalize_cell(extended[REQUIRED_COLUMNS["B"]]),
        D=_normalize_cell(extended[REQUIRED_COLUMNS["D"]]),
        E=_normalize_cell(extended[REQUIRED_COLUMNS["E"]]),
        F=_normalize_cell(extended[REQUIRED_COLUMNS["F"]]),
        P=_normalize_cell(extended[REQUIRED_COLUMNS["P"]]),
        Q=_normalize_cell(extended[REQUIRED_COLUMNS["Q"]]),
        S=_normalize_cell(extended[REQUIRED_COLUMNS["S"]]),
        T=_normalize_cell(extended[REQUIRED_COLUMNS["T"]]),
        U=_normalize_cell(extended[REQUIRED_COLUMNS["U"]]),
    )


def iter_raw_rows(path: Path, sheet: Optional[str], logger: logging.Logger) -> Iterator[RawRow]:
    """Yield RawRow from CSV or XLSX file.

    - For CSV: UTF-8 (or UTF-8-SIG). Validates minimum columns.
    - For XLSX: Uses openpyxl; `sheet` can select by name; otherwise processes ALL sheets.
    - Skips header row if it looks like Excel letter header.
    """
    suffix = path.suffix.lower()
    if suffix == ".csv":
        yield from _iter_raw_rows_csv(path, logger)
    elif suffix in {".xlsx"}:
        if sheet:
            # Process specific sheet
            yield from _iter_raw_rows_xlsx(path, sheet, logger)
        else:
            # Process ALL sheets
            yield from _iter_raw_rows_xlsx_all_sheets(path, logger)
    else:
        raise ValueError(f"Unsupported input type: {path.suffix}. Use .csv or .xlsx")


def _iter_raw_rows_csv(path: Path, logger: logging.Logger) -> Iterator[RawRow]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        try:
            first = next(reader)
        except StopIteration:
            logger.info("CSV is empty: %s", path)
            return

        ncols = len(first)
        _validate_min_columns(ncols, f"CSV {path}")

        # Normalize first row
        first_cells: List[Optional[str]] = [
            _normalize_cell(c) for c in first
        ]

        header = _looks_like_letter_header(first_cells)
        if header:
            logger.debug("Detected letter header in CSV; skipping header row.")
        else:
            yield _row_to_raw(first_cells)

        for row in reader:
            cells = [_normalize_cell(c) for c in row]
            if not cells:
                continue
            yield _row_to_raw(cells)


def _iter_raw_rows_xlsx(path: Path, sheet: Optional[str], logger: logging.Logger) -> Iterator[RawRow]:
    try:
        from openpyxl import load_workbook  # type: ignore
    except Exception as exc:  # pragma: no cover - import-only path
        raise RuntimeError(
            "openpyxl is required to read .xlsx files. Install with `pip install openpyxl`."
        ) from exc

    wb = load_workbook(filename=str(path), read_only=True, data_only=True)
    ws = wb[sheet] if sheet else wb.active

    # Using iter_rows to avoid loading entire sheet in memory
    # Prepare check for header with first row
    rows_iter = ws.iter_rows(values_only=True)
    try:
        first = next(rows_iter)
    except StopIteration:
        logger.info("XLSX sheet is empty: %s", path)
        return

    first_list: List[Optional[str]] = [_normalize_cell(v) for v in list(first or [])]
    _validate_min_columns(len(first_list), f"XLSX {path} sheet '{ws.title}'")

    if _looks_like_letter_header(first_list):
        logger.debug("Detected letter header in XLSX; skipping header row.")
    else:
        yield _row_to_raw(first_list)

    for row in rows_iter:
        cells = [_normalize_cell(v) for v in list(row or [])]
        yield _row_to_raw(cells)


def _iter_raw_rows_xlsx_all_sheets(path: Path, logger: logging.Logger) -> Iterator[RawRow]:
    """Process ALL sheets in an XLSX file."""
    try:
        from openpyxl import load_workbook  # type: ignore
    except Exception as exc:  # pragma: no cover - import-only path
        raise RuntimeError(
            "openpyxl is required to read .xlsx files. Install with `pip install openpyxl`."
        ) from exc

    wb = load_workbook(filename=str(path), read_only=True, data_only=True)
    
    logger.info("Processing %d sheets in Excel file: %s", len(wb.sheetnames), path)
    
    for sheet_name in wb.sheetnames:
        logger.info("Processing sheet: %s", sheet_name)
        ws = wb[sheet_name]
        
        # Using iter_rows to avoid loading entire sheet in memory
        # Prepare check for header with first row
        rows_iter = ws.iter_rows(values_only=True)
        try:
            first = next(rows_iter)
        except StopIteration:
            logger.info("Sheet '%s' is empty, skipping", sheet_name)
            continue

        first_list: List[Optional[str]] = [_normalize_cell(v) for v in list(first or [])]
        
        # Check if this sheet has enough columns
        if len(first_list) <= MAX_REQUIRED_INDEX:
            logger.warning("Sheet '%s' has insufficient columns (%d), skipping", sheet_name, len(first_list))
            continue
            
        if _looks_like_letter_header(first_list):
            logger.debug("Detected letter header in sheet '%s'; skipping header row.", sheet_name)
        else:
            yield _row_to_raw(first_list)

        row_count = 0
        for row in rows_iter:
            cells = [_normalize_cell(v) for v in list(row or [])]
            if not cells:  # Skip empty rows
                continue
            yield _row_to_raw(cells)
            row_count += 1
            
        logger.info("Processed %d rows from sheet '%s'", row_count, sheet_name)
    
    wb.close()

