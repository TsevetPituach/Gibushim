from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Optional

from .io_utils import iter_raw_rows
from .sql_generator import OnConflictMode, generate_insert_statements
from .transformer import iter_assessment_rows
from .db_utils import DatabaseConfig, execute_sql_file, test_connection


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

    parser.add_argument("--input", help="Path to input .csv or .xlsx")
    parser.add_argument("--output", help="Path to output .sql file")
    parser.add_argument(
        "--table",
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
    
    # Database connection arguments
    db_group = parser.add_argument_group("Database Upload Options")
    db_group.add_argument("--upload-to-db", action="store_true", 
                         help="Upload generated SQL to PostgreSQL database")
    db_group.add_argument("--db-host", default="localhost", 
                         help="Database host (default: localhost)")
    db_group.add_argument("--db-port", type=int, default=5432, 
                         help="Database port (default: 5432)")
    db_group.add_argument("--db-name", default="etl_test", 
                         help="Database name (default: etl_test)")
    db_group.add_argument("--db-user", default="royzolty", 
                         help="Database user (default: royzolty)")
    db_group.add_argument("--db-password", default="", 
                         help="Database password (default: empty)")
    db_group.add_argument("--test-connection", action="store_true", 
                         help="Test database connection and exit")
    
    parser.add_argument("--version", action="version", version="etl-sql 1.0.0")
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    args = _parse_args(argv)
    logger = _build_logger(args.verbose)

    # Handle test connection option
    if args.test_connection:
        db_config = DatabaseConfig(
            host=args.db_host,
            port=args.db_port,
            database=args.db_name,
            user=args.db_user,
            password=args.db_password
        )
        if test_connection(db_config, logger):
            logger.info("Database connection test successful!")
            return 0
        else:
            logger.error("Database connection test failed!")
            return 1

    # Validate required arguments for normal operation
    if not args.input:
        logger.error("--input is required")
        return 2
    if not args.output:
        logger.error("--output is required")
        return 2
    if not args.table:
        logger.error("--table is required")
        return 2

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
        
        # Upload to database if requested
        if args.upload_to_db:
            db_config = DatabaseConfig(
                host=args.db_host,
                port=args.db_port,
                database=args.db_name,
                user=args.db_user,
                password=args.db_password
            )
            
            logger.info("Uploading data to database...")
            if execute_sql_file(output_path, db_config, logger):
                logger.info("Data successfully uploaded to database!")
            else:
                logger.error("Failed to upload data to database!")
                return 1
        
        return 0
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

