"""
add_abstract_final.py

Add an 'abstract' column to every CSV under organized_by_year_l0/.

Steps:
  1. Load the entire sciscinet_paperabstract_ss.csv into a paperid -> abstract dict.
  2. Walk all year / field CSV files under BASE_FOLDER.
  3. For each file that does NOT already have an 'abstract' column, look up
     each paper_id in the dict and write the result back (overwriting the file).
  4. Report match rates per year.

Note: the abstract dict can be large (~millions of entries). If RAM is tight,
consider switching to a SQLite or on-disk lookup.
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
# Tab-separated file: paperid <TAB> abstract
ABSTRACT_FILE = r"D:\CapstoneData\SciSciNet\ss\ss\sciscinet_paperabstract_ss.csv"
# Root of the year × field directory tree (output of 05_file_organization)
BASE_FOLDER   = r"D:\CapstoneData\SciSciNet\ss_cleaned\organized_by_year_l0"

ABSTRACT_CHUNK = 50_000
# ───────────────────────────────────────────────────────────────────────────────


def build_abstract_mapping() -> dict:
    """Return a {str(paperid): abstract_text} dict from the abstract file."""

    log.info("=== Step 1: Building abstract lookup dict ===")
    log.info("Source: %s", ABSTRACT_FILE)

    abstract_mapping: dict = {}
    total = 0

    for chunk in pd.read_csv(ABSTRACT_FILE, sep="\t", chunksize=ABSTRACT_CHUNK):
        for row in chunk.itertuples(index=False):
            pid = str(row.paperid)
            ab  = str(row.abstract) if pd.notna(row.abstract) else ""
            abstract_mapping[pid] = ab
        total += len(chunk)
        if total % 500_000 == 0:
            log.info("  Loaded %d abstract records ...", total)

    non_empty = sum(1 for v in abstract_mapping.values() if v)
    log.info("Abstract dict built: %d entries (%d non-empty, %d empty)",
             len(abstract_mapping), non_empty, len(abstract_mapping) - non_empty)
    return abstract_mapping


def process_files(abstract_mapping: dict) -> dict:
    """Walk all CSV files and add the 'abstract' column where missing."""

    log.info("=== Step 2: Adding abstract column to CSV files ===")

    years = sorted(
        d for d in os.listdir(BASE_FOLDER)
        if os.path.isdir(os.path.join(BASE_FOLDER, d))
    )
    log.info("Found %d year folders.", len(years))

    total_files = 0
    total_records = 0
    total_matched = 0

    for year in years:
        year_folder = os.path.join(BASE_FOLDER, year)
        csv_files = [f for f in os.listdir(year_folder) if f.endswith(".csv")]

        year_files = year_records = year_matched = 0

        for csv_file in csv_files:
            file_path = os.path.join(year_folder, csv_file)

            try:
                df = pd.read_csv(file_path)

                if "abstract" in df.columns:
                    continue   # already processed

                # Vectorised lookup -- much faster than iterrows
                df["abstract"] = (
                    df["paper_id"].astype(str)
                    .map(abstract_mapping)
                    .fillna("")
                )

                matched = (df["abstract"] != "").sum()
                df.to_csv(file_path, index=False, encoding="utf-8")

                year_files   += 1
                year_records += len(df)
                year_matched += matched

            except Exception as exc:
                log.warning("  Failed to process %s: %s", csv_file, exc)
                continue

        total_files   += year_files
        total_records += year_records
        total_matched += year_matched

        if year_files > 0:
            match_rate = year_matched / year_records * 100 if year_records else 0
            log.info("  Year %s: %d files  %d records  match rate %.1f%%",
                     year, year_files, year_records, match_rate)

    return {
        "total_files":   total_files,
        "total_records": total_records,
        "total_matched": total_matched,
    }


def verify(sample_years: int = 3) -> None:
    """Check that 'abstract' column is present in the first few years."""

    log.info("=== Step 3: Verification ===")
    years = sorted(
        d for d in os.listdir(BASE_FOLDER)
        if os.path.isdir(os.path.join(BASE_FOLDER, d))
    )[:sample_years]

    for year in years:
        year_folder = os.path.join(BASE_FOLDER, year)
        csv_files = [f for f in os.listdir(year_folder) if f.endswith(".csv")][:2]

        for csv_file in csv_files:
            file_path = os.path.join(year_folder, csv_file)
            try:
                cols = pd.read_csv(file_path, nrows=0).columns.tolist()
                status = "OK" if "abstract" in cols else "MISSING"
                log.info("  %s/%s: abstract column %s  (columns: %s)", year, csv_file, status, cols)
            except Exception as exc:
                log.warning("  Could not read %s: %s", csv_file, exc)


def main():
    log.info("=== Add abstract column to organised CSV files ===")

    abstract_mapping = build_abstract_mapping()
    if not abstract_mapping:
        log.error("Abstract mapping empty -- aborting.")
        return

    results = process_files(abstract_mapping)

    match_rate = (
        results["total_matched"] / results["total_records"] * 100
        if results["total_records"] else 0
    )
    log.info("=== Complete ===")
    log.info("Files processed: %d", results["total_files"])
    log.info("Records updated: %d", results["total_records"])
    log.info("Abstracts matched: %d (%.1f%%)", results["total_matched"], match_rate)

    verify()


if __name__ == "__main__":
    main()
