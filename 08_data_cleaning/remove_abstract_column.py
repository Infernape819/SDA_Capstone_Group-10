"""
remove_abstract_column.py

Remove the raw 'abstract' column from every CSV under organized_by_year_l0/,
keeping only the NLP-processed 'abstract_nlp'.

Skips files that:
  - Already lack an 'abstract' column (already cleaned)
  - Lack an 'abstract_nlp' column (NLP not yet applied -- run 07 first)

Final column set (only columns that are actually present are kept):
  paper_id, L0_field, L1_field, year, doi, doctype, title_nlp, abstract_nlp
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

# Desired final column order; only columns that exist in the file are retained
COLUMNS_TO_KEEP = ["paper_id", "L0_field", "L1_field", "year", "doi", "doctype",
                   "title_nlp", "abstract_nlp"]


def remove_abstract_columns() -> dict:
    """Walk all CSV files and remove the raw 'abstract' column where present."""

    years = sorted(
        d for d in os.listdir(BASE_FOLDER)
        if os.path.isdir(os.path.join(BASE_FOLDER, d))
    )
    log.info("Found %d year folders.", len(years))

    total_files = total_with_abstract = total_without_abstract = 0

    for year in years:
        year_folder = os.path.join(BASE_FOLDER, year)
        csv_files = [f for f in os.listdir(year_folder) if f.endswith(".csv")]

        year_processed = year_with = year_without = 0

        for csv_file in csv_files:
            file_path = os.path.join(year_folder, csv_file)

            try:
                df = pd.read_csv(file_path)

                if "abstract" not in df.columns:
                    year_without += 1
                    continue   # already cleaned

                if "abstract_nlp" not in df.columns:
                    log.warning("  %s/%s: 'abstract_nlp' missing -- run 07 first, skipping",
                                year, csv_file)
                    year_without += 1
                    continue

                keep = [c for c in COLUMNS_TO_KEEP if c in df.columns]
                df[keep].to_csv(file_path, index=False, encoding="utf-8")

                year_processed += 1
                year_with      += 1

            except Exception as exc:
                log.warning("  Failed to process %s/%s: %s", year, csv_file, exc)
                continue

        total_files           += year_processed
        total_with_abstract   += year_with
        total_without_abstract += year_without

        log.info("  Year %s: %d processed  %d already clean", year, year_processed, year_without)

    return {
        "total_files":           total_files,
        "with_abstract":         total_with_abstract,
        "without_abstract":      total_without_abstract,
    }


def verify(sample_years: int = 3) -> None:
    """Confirm 'abstract' is gone and 'abstract_nlp' is present."""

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
                has_raw = "abstract"     in cols
                has_nlp = "abstract_nlp" in cols
                status  = "OK" if (not has_raw and has_nlp) else "ISSUE"
                log.info("  [%s] %s/%s  columns: %s", status, year, csv_file, cols)
                files_checked += 1
                if files_checked >= 6:
                    return
            except Exception as exc:
                log.warning("  Could not read %s: %s", csv_file, exc)


def main():
    log.info("=== Remove raw 'abstract' column from organised CSV files ===")

    results = remove_abstract_columns()

    log.info("=== Complete ===")
    log.info("Files processed (had 'abstract'): %d", results["with_abstract"])
    log.info("Files already clean:               %d", results["without_abstract"])

    verify()

    log.info("Final columns in each file:")
    for col in COLUMNS_TO_KEEP:
        log.info("  - %s", col)


if __name__ == "__main__":
    main()
