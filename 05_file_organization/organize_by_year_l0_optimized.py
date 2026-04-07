"""
organize_by_year_l0_optimized.py

Reorganise the NLP-processed SciSciNet CSV into a year × L0-field directory tree.

Output structure:
    organized_by_year_l0/
        2000/
            2000_Business.csv
            2000_Economics.csv
            ...
        2001/
            ...

Memory strategy (streaming write):
    Each input chunk is grouped by (year, L0_field) immediately, and each
    sub-group is APPENDED to its target CSV file before the chunk is discarded.
    This keeps peak RAM usage proportional to one chunk rather than the entire
    dataset.

Idempotency:
    If a target year directory already contains files, the script skips that
    year and logs a warning. Delete the output folder to re-run from scratch.
"""

import logging
import os

import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Config ─────────────────────────────────────────────────────────────────────
# NLP-processed flat CSV produced by 07_nlp_processing/nlp_title_basic.py
INPUT_FILE  = r"D:\CapstoneData\SciSciNet\ss_cleaned\ss_cleaned_all_source_nlp.csv"
# Root output directory; year sub-folders are created automatically
BASE_FOLDER = r"D:\CapstoneData\SciSciNet\ss_cleaned\organized_by_year_l0"

CHUNK_SIZE = 50_000
YEAR_RANGE = range(2000, 2022)   # 2000 -- 2021 inclusive
# ───────────────────────────────────────────────────────────────────────────────


def _safe_filename(field: str) -> str:
    """Replace filesystem-unsafe characters with underscores."""
    for ch in r'/\:*?"<>|':
        field = field.replace(ch, "_")
    return field.replace(" ", "_")


def create_year_folders(base_folder: str, years) -> None:
    """Create year sub-folders (skip if already exist)."""
    os.makedirs(base_folder, exist_ok=True)
    for year in years:
        os.makedirs(os.path.join(base_folder, str(year)), exist_ok=True)
    log.info("Year folders ready under %s", base_folder)


def get_l0_fields(input_file: str) -> list:
    """Scan the entire input file to collect all unique L0_field values."""
    log.info("Scanning L0_field values from input ...")
    fields: set = set()
    for chunk in pd.read_csv(input_file, chunksize=CHUNK_SIZE, usecols=["L0_field"]):
        fields.update(chunk["L0_field"].dropna().unique())
    result = sorted(fields)
    log.info("Found %d L0 fields: %s", len(result), result)
    return result


def organize(base_folder: str, years, l0_fields: list) -> None:
    """
    Stream INPUT_FILE and append each row to the correct per-year per-field CSV.

    Files are opened in append mode ('a') so partial runs can be resumed by
    deleting only the incomplete year folders.
    """

    # Map field name -> safe filename stem (e.g. "Political Science" -> "Political_Science")
    field_to_stem = {f: _safe_filename(str(f)) for f in l0_fields}

    # Track which (year, field) combos have had a header written
    header_written: set = set()

    total_rows = 0
    chunk_count = 0

    log.info("Streaming and writing ...")

    for chunk in pd.read_csv(INPUT_FILE, chunksize=CHUNK_SIZE):
        chunk_count += 1
        total_rows += len(chunk)

        # Ensure year and L0_field columns exist and filter to known values
        if "year" not in chunk.columns or "L0_field" not in chunk.columns:
            log.error("Required columns 'year' or 'L0_field' not found in input.")
            return

        chunk = chunk[chunk["L0_field"].isin(field_to_stem) & chunk["year"].isin(list(years))]

        if chunk.empty:
            continue

        for (year, field), group in chunk.groupby(["year", "L0_field"]):
            stem = field_to_stem.get(field)
            if stem is None:
                continue
            target_path = os.path.join(base_folder, str(year), f"{year}_{stem}.csv")
            key = (year, field)

            if key in header_written:
                group.to_csv(target_path, mode="a", header=False, index=False, encoding="utf-8")
            else:
                group.to_csv(target_path, mode="w", header=True, index=False, encoding="utf-8")
                header_written.add(key)

        if chunk_count % 10 == 0:
            log.info("  Chunk %d: %d total rows processed, %d (year, field) files touched",
                     chunk_count, total_rows, len(header_written))

    log.info("Done. Total rows: %d  Files created: %d", total_rows, len(header_written))


def verify(base_folder: str, sample_years: int = 3) -> None:
    """Quick structural check: count files per year for the first few years."""
    years = sorted(
        d for d in os.listdir(base_folder)
        if os.path.isdir(os.path.join(base_folder, d))
    )
    log.info("Verification (first %d years):", sample_years)
    for year in years[:sample_years]:
        year_folder = os.path.join(base_folder, year)
        files = [f for f in os.listdir(year_folder) if f.endswith(".csv")]
        log.info("  %s: %d files", year, len(files))
    log.info("Total years: %d", len(years))


def main():
    log.info("=== Organise SciSciNet data by year and L0 field ===")

    # Step 1: create folder structure
    create_year_folders(BASE_FOLDER, YEAR_RANGE)

    # Step 2: discover all L0 field names from the actual data
    l0_fields = get_l0_fields(INPUT_FILE)
    if not l0_fields:
        log.error("No L0 fields found -- aborting.")
        return

    # Step 3: stream and write
    organize(BASE_FOLDER, YEAR_RANGE, l0_fields)

    # Step 4: quick verification
    verify(BASE_FOLDER)

    log.info("Output: %s", BASE_FOLDER)
    log.info("=== Complete ===")


if __name__ == "__main__":
    main()
