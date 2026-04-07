"""
split_by_field_l0_fixed.py

Split OSP_gap_calculation.csv into one CSV file per Field_L0 value.

Steps:
  1. Scan the input file to discover all unique Field_L0 values.
  2. Open one output file handle per field and write the header.
  3. Stream the input in chunks; for each chunk filter by field and append rows.
  4. Close all handles and report per-field row counts.

Output files: OSP_gap_calculation_<Field>.csv  (same directory as input)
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
# Input: one-row-per-SID OSP gap calculation file (from 03_data_merging)
INPUT_FILE = r"D:\CapstoneData\OSP\processed\OSP&ScisciNet_SS_Cleaned\OSP_gap_calculation.csv"
# Output directory: split files are written here (same folder as input by default)
OUTPUT_DIR = r"D:\CapstoneData\OSP\processed\OSP&ScisciNet_SS_Cleaned"

CHUNK_SIZE = 10_000
# ───────────────────────────────────────────────────────────────────────────────


def _safe_filename(value: str) -> str:
    """Replace filesystem-unsafe characters with underscores."""
    for ch in r'/\:*?"<>|':
        value = value.replace(ch, "_")
    return value


def split_by_field_l0() -> bool:
    """Split INPUT_FILE into one CSV per Field_L0 value."""

    log.info("=== Splitting by Field_L0 ===")
    log.info("Input:  %s", INPUT_FILE)
    log.info("Output: %s", OUTPUT_DIR)

    # Step 1: discover all unique Field_L0 values
    log.info("Scanning for unique Field_L0 values ...")
    unique_fields: set = set()
    for chunk in pd.read_csv(INPUT_FILE, chunksize=CHUNK_SIZE, usecols=["Field_L0"]):
        unique_fields.update(chunk["Field_L0"].dropna().unique())
    unique_fields_sorted = sorted(unique_fields)
    log.info("Found %d Field_L0 values: %s", len(unique_fields_sorted), unique_fields_sorted)

    # Step 2: open one file handle per field, write header
    sample_df = pd.read_csv(INPUT_FILE, nrows=1)
    header_line = ",".join(sample_df.columns) + "\n"

    file_handles: dict = {}
    output_paths: dict = {}

    for field in unique_fields_sorted:
        fname = f"OSP_gap_calculation_{_safe_filename(str(field))}.csv"
        path = os.path.join(OUTPUT_DIR, fname)
        output_paths[field] = path
        fh = open(path, "w", encoding="utf-8")
        fh.write(header_line)
        file_handles[field] = fh

    # Step 3: stream input and write each row to the matching output file
    log.info("Splitting data ...")
    total_rows = 0
    chunk_count = 0
    field_counts: dict = {f: 0 for f in unique_fields_sorted}

    try:
        for chunk in pd.read_csv(INPUT_FILE, chunksize=CHUNK_SIZE):
            chunk_count += 1
            total_rows += len(chunk)

            for field in unique_fields_sorted:
                subset = chunk[chunk["Field_L0"] == field]
                if not subset.empty:
                    file_handles[field].write(subset.to_csv(index=False, header=False))
                    field_counts[field] += len(subset)

            if chunk_count % 10 == 0:
                log.info("  Processed %d rows (chunk %d) ...", total_rows, chunk_count)

    finally:
        for fh in file_handles.values():
            try:
                fh.close()
            except Exception as exc:
                log.warning("Error closing file handle: %s", exc)

    # Step 4: report results
    total_saved = sum(field_counts.values())
    log.info("=== Split complete ===")
    log.info("Input rows:  %d", total_rows)
    log.info("Output rows: %d", total_saved)

    for field in unique_fields_sorted:
        pct = field_counts[field] / total_rows * 100 if total_rows > 0 else 0
        fsize = os.path.getsize(output_paths[field]) / 1024
        log.info("  %-30s : %d rows (%.1f%%)  %.1f KB", field, field_counts[field], pct, fsize)

    if total_rows != total_saved:
        log.warning("Row count mismatch: input=%d  output=%d", total_rows, total_saved)
        return False

    log.info("All %d rows accounted for -- OK", total_rows)
    return True


def main():
    success = split_by_field_l0()
    if success:
        log.info("=== Split finished successfully ===")
    else:
        log.error("=== Split finished with errors ===")


if __name__ == "__main__":
    main()
