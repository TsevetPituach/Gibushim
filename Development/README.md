ETL to PostgreSQL Insert Generator
==================================

Builds SQL INSERT statements for PostgreSQL from a fixed-format CSV or XLSX.

Overview
--------
- Input: One row per candidate assessed twice (two assessors) in fixed columns.
- Output: Two rows per input line with columns: `group_number, chest_number, assessor_name, assesor_grade, text`.
- Supported files: `.csv` (UTF-8) and `.xlsx` (via `openpyxl`).
- Conflict handling: Optional `ON CONFLICT` with `DO NOTHING` or `DO UPDATE`.

Install
-------
Requires Python 3.10+.

Optional dependency for XLSX:

    pip install openpyxl

Run
---
From repo root:

    python main.py \
      --input examples/sample.csv \
      --output examples/generated.sql \
      --table public.assessments \
      --conflict-target group_number,chest_number \
      --on-conflict update \
      --batch-size 1000 \
      --verbose

CLI Options
-----------
- `--input` (required): Path to `.csv` or `.xlsx` file.
- `--output` (required): Output `.sql` file path. Use `--force` to overwrite.
- `--table` (required): Target table, e.g., `public.assessments`.
- `--conflict-target` (optional): Comma-separated columns for `ON CONFLICT (...)`.
- `--on-conflict` (optional): `do_nothing` (default) or `update`. Only applied if `--conflict-target` is set.
- `--sheet` (optional): Sheet name for XLSX input; defaults to active sheet.
- `--batch-size` (optional): Rows per `INSERT` statement (default 1000).
- `--force` (optional): Overwrite output file; also skip invalid rows instead of failing.
- `--verbose` (optional): Enable verbose logging.

Input Format
------------
Columns are fixed at these Excel letter positions:

- First assessment: `A`→group_number, `B`→chest_number, `D`→assessor_name, `E`→assesor_grade, `F`→text
- Second assessment: `P`→group_number, `Q`→chest_number, `S`→assessor_name, `T`→assesor_grade, `U`→text

Notes:
- Empty cells become `NULL` in SQL.
- Empty rows are skipped.
- A header row with literal letters (A, B, D, ...) is auto-detected and skipped.

Example
-------
`examples/sample.csv` contains:

    101,555,,John,95,Great,,,,,,,,,,102,777,,Alice,88,Good potential

Generate SQL:

    python main.py \
      --input examples/sample.csv \
      --output examples/generated.sql \
      --table public.assessments \
      --conflict-target group_number,chest_number \
      --on-conflict update

Produces `examples/generated.sql` similar to:

    INSERT INTO "public"."assessments" ("group_number", "chest_number", "assessor_name", "assesor_grade", "text")
    VALUES
      (101, 555, 'John', 95, 'Great'),
      (102, 777, 'Alice', 88, 'Good potential')
    ON CONFLICT ("group_number", "chest_number") DO UPDATE SET
      "assessor_name" = EXCLUDED."assessor_name",
      "assesor_grade" = EXCLUDED."assesor_grade",
      "text" = EXCLUDED."text";

Testing
-------
Minimal tests are included under `tests/`.

Install pytest and (optionally) openpyxl for XLSX test:

    pip install pytest openpyxl
    pytest -q

Design Notes
------------
- Fully typed code, modular design, and structured logging.
- CSV and XLSX readers stream rows; transformation yields up to two rows per input.
- SQL generation batches `INSERT` values and supports optional `ON CONFLICT`.
- Identifiers are safely quoted; string literals are escaped for SQL.

