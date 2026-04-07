"""
check_all_files_abstract_nlp.py

QA script: verify that every CSV under organized_by_year_l0/ has an
'abstract_nlp' column. Also samples a few files to check non-empty rates.

Run this after 07_nlp_processing/nlp_abstract_simple.py to confirm that
all files were processed correctly.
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


def check_all_files() -> list:
    """
    Check every CSV for the presence of 'abstract_nlp'.
    Returns a list of dicts describing files that are missing the column.
    """

    years = sorted(
        d for d in os.listdir(BASE_FOLDER)
        if os.path.isdir(os.path.join(BASE_FOLDER, d))
    )
    log.info("Found %d year folders.", len(years))

    total_files = 0
    files_ok    = 0
    missing: list = []

    for year in years:
        year_folder = os.path.join(BASE_FOLDER, year)
        csv_files = [f for f in os.listdir(year_folder) if f.endswith(".csv")]

        year_ok = 0
        year_missing = []

        for csv_file in csv_files:
            file_path = os.path.join(year_folder, csv_file)

            try:
                cols = pd.read_csv(file_path, nrows=0).columns.tolist()
                if "abstract_nlp" in cols:
                    year_ok += 1
                else:
                    year_missing.append(csv_file)
                    missing.append({
                        "year":     year,
                        "filename": csv_file,
                        "filepath": file_path,
                    })
            except Exception as exc:
                log.warning("  Could not read %s/%s: %s", year, csv_file, exc)

        total_files += len(csv_files)
        files_ok    += year_ok

        if year_missing:
            log.warning("Year %s: %d / %d OK  -- missing: %s",
                        year, year_ok, len(csv_files), year_missing)
        else:
            log.info("Year %s: %d / %d OK", year, year_ok, len(csv_files))

    # Summary
    log.info("=== Summary ===")
    log.info("Total files:      %d", total_files)
    if total_files > 0:
        log.info("With abstract_nlp: %d (%.1f%%)", files_ok, files_ok / total_files * 100)
        log.info("Missing:           %d (%.1f%%)", len(missing), len(missing) / total_files * 100)
    else:
        log.info("No files found -- check BASE_FOLDER path.")

    if missing:
        log.warning("=== Files missing 'abstract_nlp' ===")
        for item in missing:
            file_path = item["filepath"]
            try:
                size_mb = os.path.getsize(file_path) / (1024 * 1024)
                cols    = pd.read_csv(file_path, nrows=1).columns.tolist()
                has_raw = "abstract" in cols
                log.warning("  %s/%s  (%.1f MB)  columns: %s  has_abstract: %s",
                            item["year"], item["filename"], size_mb, cols, has_raw)
            except Exception as exc:
                log.warning("  %s/%s  (unreadable: %s)", item["year"], item["filename"], exc)

    return missing


def check_sample_records(sample_years: list | None = None) -> None:
    """
    For a handful of files, report the fraction of rows with non-empty
    'abstract_nlp' values.
    """

    if sample_years is None:
        sample_years = ["2000", "2005", "2010", "2015", "2020"]

    log.info("=== Record-level sample check ===")

    for year in sample_years:
        year_folder = os.path.join(BASE_FOLDER, year)

        if not os.path.exists(year_folder):
            continue

        csv_files = [f for f in os.listdir(year_folder) if f.endswith(".csv")]
        if not csv_files:
            continue

        file_path = os.path.join(year_folder, csv_files[0])
        try:
            df = pd.read_csv(file_path, nrows=10)
            if "abstract_nlp" not in df.columns:
                log.warning("  %s/%s: 'abstract_nlp' not found", year, csv_files[0])
                continue

            non_empty = (df["abstract_nlp"].fillna("") != "").sum()
            log.info("  %s/%s: %d / %d rows non-empty (sample 10)",
                     year, csv_files[0], non_empty, len(df))
        except Exception as exc:
            log.warning("  Could not read sample from %s/%s: %s", year, csv_files[0], exc)


def main():
    unprocessed = check_all_files()
    check_sample_records()

    if unprocessed:
        log.warning("%d file(s) still need 'abstract_nlp' -- re-run 07_nlp_processing.",
                    len(unprocessed))
    else:
        log.info("All files have 'abstract_nlp' -- OK")


if __name__ == "__main__":
    main()
