"""
nlp_abstract_simple.py

Apply basic NLP preprocessing to the 'abstract' column of every CSV file
under organized_by_year_l0/ and add an 'abstract_nlp' column.

Processing steps per abstract:
  1. Lowercase
  2. Strip punctuation
  3. Remove non-ASCII / non-Latin characters (keep letters, digits, spaces)
  4. Remove stopwords (built-in list)
  5. Collapse extra whitespace

This script processes ALL year folders and ALL CSV files within each folder.
Files that already have an 'abstract_nlp' column are skipped automatically.
"""

import logging
import os
import re
import string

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

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "up", "about", "into", "through", "during",
    "before", "after", "above", "below", "between", "among", "is", "are",
    "was", "were", "be", "been", "being", "have", "has", "had", "do", "does",
    "did", "will", "would", "could", "should", "may", "might", "must",
}

_PUNCT_TABLE = str.maketrans("", "", string.punctuation)
_NON_LATIN   = re.compile(r"[^a-zA-Z0-9\s]")
_MULTI_SPACE = re.compile(r"\s+")


def preprocess_abstract(text) -> str:
    """Return preprocessed abstract string, or '' for missing/empty input."""
    if pd.isna(text) or text == "":
        return ""
    try:
        text = str(text).lower()
        text = text.translate(_PUNCT_TABLE)
        text = _NON_LATIN.sub(" ", text)
        tokens = [t for t in text.split() if t not in STOPWORDS]
        return _MULTI_SPACE.sub(" ", " ".join(tokens)).strip()
    except Exception:
        return ""


def process_files() -> tuple[int, int]:
    """Walk all year/field CSV files and add 'abstract_nlp' where missing."""

    years = sorted(
        d for d in os.listdir(BASE_FOLDER)
        if os.path.isdir(os.path.join(BASE_FOLDER, d))
    )
    log.info("Found %d year folders.", len(years))

    total_files = 0
    total_records = 0

    for year in years:
        year_folder = os.path.join(BASE_FOLDER, year)
        csv_files = [f for f in os.listdir(year_folder) if f.endswith(".csv")]

        year_files = year_records = 0

        for csv_file in csv_files:
            file_path = os.path.join(year_folder, csv_file)

            try:
                df = pd.read_csv(file_path)

                if "abstract_nlp" in df.columns:
                    continue   # already processed

                if "abstract" not in df.columns:
                    log.warning("  %s/%s: missing 'abstract' column -- skipping", year, csv_file)
                    continue

                df["abstract_nlp"] = df["abstract"].apply(preprocess_abstract)
                df.to_csv(file_path, index=False, encoding="utf-8")

                year_files   += 1
                year_records += len(df)

            except Exception as exc:
                log.warning("  Failed to process %s/%s: %s", year, csv_file, exc)
                continue

        total_files   += year_files
        total_records += year_records

        if year_files > 0:
            log.info("  Year %s: %d files  %d records", year, year_files, year_records)

    return total_files, total_records


def verify() -> bool:
    """Check that 'abstract_nlp' is present in the first available file."""

    for year in sorted(os.listdir(BASE_FOLDER)):
        year_folder = os.path.join(BASE_FOLDER, year)
        if not os.path.isdir(year_folder):
            continue

        csv_files = [f for f in os.listdir(year_folder) if f.endswith(".csv")]
        if not csv_files:
            continue

        file_path = os.path.join(year_folder, csv_files[0])
        try:
            df = pd.read_csv(file_path, nrows=3)
            if "abstract_nlp" in df.columns:
                log.info("Verification OK: %s/%s has 'abstract_nlp'", year, csv_files[0])
                log.info("  Columns: %s", list(df.columns))
                return True
            else:
                log.warning("Verification FAILED: 'abstract_nlp' missing in %s/%s",
                            year, csv_files[0])
                return False
        except Exception as exc:
            log.warning("Verification read error: %s", exc)
            return False

    return False


def main():
    log.info("=== Abstract NLP preprocessing ===")
    log.info("Base folder: %s", BASE_FOLDER)

    files_done, records_done = process_files()

    if files_done > 0:
        log.info("Done. Files processed: %d  Records updated: %d", files_done, records_done)
        verify()
    else:
        log.info("No files needed processing (all already have 'abstract_nlp').")


if __name__ == "__main__":
    main()
