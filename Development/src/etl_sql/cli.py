from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Optional

from .io_utils import iter_raw_rows
from .sql_generator import OnConflictMode, generate_insert_statements
from .transformer import iter_assessment_rows


def _build_logger(verbose: bool) -> logging.Logger:
    logger = logging.getLogger("etl_sql")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    fmt = logging.Formatter("%(levelname)s: %(message)s")
    handler.setFormatter(fmt)
    # Avoid duplicate handlers when re-running
    if not logger.handlers:
        logger.addHandler(handler)
    else:
        logger.handlers[:] = [handler]
    return logger


def _parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Read a fixed-format CSV/XLSX file, expand each row into two "
            "assessment rows, and emit PostgreSQL INSERT statements."
        )
    )

    parser.add_argument("--input", required=True, help="Path to input .csv or .xlsx")
    parser.add_argument("--output", required=True, help="Path to output .sql file")
    parser.add_argument(
        "--table",
        required=True,
        help="Target table, e.g., public.assessments",
    )
    parser.add_argument(
        "--conflict-target",
        help="Comma-separated columns for ON CONFLICT (optional)",
    )
    parser.add_argument(
        "--on-conflict",
        choices=["do_nothing", "update"],
        default="do_nothing",
        help="ON CONFLICT behavior (requires --conflict-target)",
    )
    parser.add_argument(
        "--sheet",
        help="Sheet name for XLSX inputs (defaults to active sheet)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=1000,
        help="Number of rows per INSERT statement",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help=(
            "Force mode: overwrite output file if exists; also skip invalid rows instead of failing"
        ),
    )
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")
    parser.add_argument("--version", action="version", version="etl-sql 1.0.0")
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    args = _parse_args(argv)
    logger = _build_logger(args.verbose)

    input_path = Path(args.input)
    output_path = Path(args.output)

    if not input_path.exists():
        logger.error("Input file not found: %s", input_path)
        return 2

    if output_path.exists() and not args.force:
        logger.error("Output file exists: %s (use --force to overwrite)", output_path)
        return 2

    try:
        raw_iter = iter_raw_rows(input_path, args.sheet, logger)
        assessments = iter_assessment_rows(raw_iter, force=args.force, logger=logger)
        statements = generate_insert_statements(
            assessments,
            table=args.table,
            conflict_target=args.conflict_target,
            on_conflict=args.on_conflict,  # type: ignore[arg-type]
            batch_size=args.batch_size,
            logger=logger,
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        out_count = 0
        with output_path.open("w", encoding="utf-8", newline="\n") as f:
            for stmt in statements:
                f.write(stmt)
                f.write("\n")
                out_count += 1
        logger.info("Wrote %d INSERT statement(s) to %s", out_count, output_path)
        return 0
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

