"""
remove_title_column.py

Remove the raw 'title' column from every CSV under organized_by_year_l0/,
keeping only the NLP-processed 'title_nlp'.

Skips files that:
  - Already lack a 'title' column (already cleaned)
  - Lack a 'title_nlp' column (NLP not yet applied -- run 07 first)

Column order after cleaning:
  paper_id, L0_field, L1_field, year, doi, doctype, title_nlp, abstract
  (only columns that are actually present in the file are kept)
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
# Root of the year × field directory tree (output of 05_file_organization)
BASE_FOLDER = r"D:\CapstoneData\SciSciNet\ss_cleaned\organized_by_year_l0"
# ───────────────────────────────────────────────────────────────────────────────

# Desired column order after removing the raw title; only present columns are kept
COLUMNS_TO_KEEP = ["paper_id", "L0_field", "L1_field", "year", "doi", "doctype",
                   "title_nlp", "abstract"]


def remove_title_columns() -> dict:
    """Walk all CSV files and remove the 'title' column where present."""

    years = sorted(
        d for d in os.listdir(BASE_FOLDER)
        if os.path.isdir(os.path.join(BASE_FOLDER, d))
    )
    log.info("Found %d year folders.", len(years))

    total_files = total_records = 0

    for year in years:
        year_folder = os.path.join(BASE_FOLDER, year)
        csv_files = [f for f in os.listdir(year_folder) if f.endswith(".csv")]

        year_files = year_records = 0

        for csv_file in csv_files:
            file_path = os.path.join(year_folder, csv_file)

            try:
                df = pd.read_csv(file_path)

                if "title_nlp" not in df.columns:
                    log.warning("  %s/%s: 'title_nlp' missing -- run 07 first, skipping",
                                year, csv_file)
                    continue

                if "title" not in df.columns:
                    continue   # already cleaned

                # Keep only the desired columns that are present
                keep = [c for c in COLUMNS_TO_KEEP if c in df.columns]
                df_clean = df[keep]
                df_clean.to_csv(file_path, index=False, encoding="utf-8")

                year_files   += 1
                year_records += len(df_clean)

            except Exception as exc:
                log.warning("  Failed to process %s/%s: %s", year, csv_file, exc)
                continue

        total_files   += year_files
        total_records += year_records

        if year_files > 0:
            log.info("  Year %s: %d files  %d records", year, year_files, year_records)

    return {"total_files": total_files, "total_records": total_records}


def verify(sample_years: int = 3) -> None:
    """Check that 'title' is gone and 'title_nlp' is present."""

    years = sorted(
        d for d in os.listdir(BASE_FOLDER)
        if os.path.isdir(os.path.join(BASE_FOLDER, d))
    )[:sample_years]

    files_checked = 0
    for year in years:
        year_folder = os.path.join(BASE_FOLDER, year)
        csv_files = [f for f in os.listdir(year_folder) if f.endswith(".csv")][:2]

        for csv_file in csv_files:
            file_path = os.path.join(year_folder, csv_file)
            try:
                cols = pd.read_csv(file_path, nrows=0).columns.tolist()
                has_title     = "title"     in cols
                has_title_nlp = "title_nlp" in cols
                status = "OK" if (not has_title and has_title_nlp) else "ISSUE"
                log.info("  [%s] %s/%s  columns: %s", status, year, csv_file, cols)
                files_checked += 1
                if files_checked >= 6:
                    return
            except Exception as exc:
                log.warning("  Could not read %s: %s", csv_file, exc)


def main():
    log.info("=== Remove raw 'title' column from organised CSV files ===")

    results = remove_title_columns()

    log.info("=== Complete ===")
    log.info("Files processed: %d  Records: %d",
             results["total_files"], results["total_records"])

    verify()


if __name__ == "__main__":
    main()
