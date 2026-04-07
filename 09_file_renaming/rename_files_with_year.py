"""
rename_files_with_year.py

Rename CSV files inside each year sub-folder of organized_by_year_l0/ from
    <Subject>.csv
to
    <year>_<Subject>.csv

Idempotency:
    Files whose name already starts with '<year>_' are skipped silently.
    The script is safe to re-run at any time.
"""

import logging
import os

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


def rename_files() -> int:
    """Rename files to <year>_<Subject>.csv; skip if already prefixed."""

    years = sorted(
        d for d in os.listdir(BASE_FOLDER)
        if os.path.isdir(os.path.join(BASE_FOLDER, d))
    )
    log.info("Found %d year folders.", len(years))

    total_renamed = 0
    total_skipped = 0

    for year in years:
        year_folder = os.path.join(BASE_FOLDER, year)
        csv_files = [f for f in os.listdir(year_folder) if f.endswith(".csv")]

        renamed = skipped = 0

        for csv_file in csv_files:
            # Idempotency check: skip files already prefixed with '<year>_'
            if csv_file.startswith(f"{year}_"):
                skipped += 1
                continue

            old_path = os.path.join(year_folder, csv_file)
            stem     = csv_file[:-4]   # strip '.csv'
            new_name = f"{year}_{stem}.csv"
            new_path = os.path.join(year_folder, new_name)

            try:
                os.rename(old_path, new_path)
                renamed += 1
                if renamed <= 3:
                    log.info("  %s  ->  %s", csv_file, new_name)
            except Exception as exc:
                log.warning("  Failed to rename %s: %s", csv_file, exc)

        total_renamed += renamed
        total_skipped += skipped
        log.info("  Year %s: %d renamed  %d already prefixed", year, renamed, skipped)

    log.info("Total renamed: %d  Total skipped (already done): %d",
             total_renamed, total_skipped)
    return total_renamed


def verify(sample_years: int = 3) -> None:
    """Check that files in the first few years all match '<year>_*.csv'."""

    years = sorted(
        d for d in os.listdir(BASE_FOLDER)
        if os.path.isdir(os.path.join(BASE_FOLDER, d))
    )[:sample_years]

    files_checked = 0
    for year in years:
        year_folder = os.path.join(BASE_FOLDER, year)
        csv_files = [f for f in os.listdir(year_folder) if f.endswith(".csv")][:3]

        for csv_file in csv_files:
            status = "OK" if csv_file.startswith(f"{year}_") else "ISSUE"
            log.info("  [%s] %s/%s", status, year, csv_file)
            files_checked += 1

    log.info("Verification done (%d files checked).", files_checked)


def show_structure(sample_years: int = 3) -> None:
    """Print directory tree for the first few years."""

    years = sorted(
        d for d in os.listdir(BASE_FOLDER)
        if os.path.isdir(os.path.join(BASE_FOLDER, d))
    )[:sample_years]

    log.info("Directory structure sample:")
    for year in years:
        year_folder = os.path.join(BASE_FOLDER, year)
        files = [f for f in os.listdir(year_folder) if f.endswith(".csv")]
        log.info("  %s/  (%d files)", year, len(files))
        for f in files[:3]:
            log.info("    %s", f)
        if len(files) > 3:
            log.info("    ... and %d more", len(files) - 3)


def main():
    log.info("=== Rename CSV files with year prefix ===")
    log.info("Base folder: %s", BASE_FOLDER)

    total = rename_files()

    log.info("=== Renaming complete ===")
    verify()
    show_structure()


if __name__ == "__main__":
    main()
