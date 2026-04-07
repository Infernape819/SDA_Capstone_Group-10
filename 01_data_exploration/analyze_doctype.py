"""
analyze_doctype.py

Load the 'doctype' column from sciscinet_papers.csv and print value-count
distribution and missing-value statistics.
This is an exploratory utility -- not part of the production pipeline.
"""

import logging

import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Config ─────────────────────────────────────────────────────────────────────
# Full path to the SciSciNet papers metadata file
PAPERS_FILE = r"D:\CapstoneData\SciSciNet\ss\ss\sciscinet_papers.csv"
# Number of rows to sample (full file is large; 10k is representative)
SAMPLE_ROWS = 10000
# ───────────────────────────────────────────────────────────────────────────────


def analyze_doctype():
    """Print doctype value distribution from a sample of sciscinet_papers.csv."""

    log.info("=== Analysing doctype field ===")

    try:
        df_sample = pd.read_csv(PAPERS_FILE, usecols=["doctype"], nrows=SAMPLE_ROWS)

        log.info("Sample size: %d rows", len(df_sample))

        doctype_counts = df_sample["doctype"].value_counts()
        total = len(df_sample)

        log.info("Unique doctype values: %d", len(doctype_counts))
        log.info("--- Value distribution ---")
        for doctype, count in doctype_counts.items():
            log.info("  %-30s : %d (%.1f%%)", repr(doctype), count, count / total * 100)

        missing = df_sample["doctype"].isnull().sum()
        log.info("Missing values: %d (%.1f%%)", missing, missing / total * 100)

        log.info("--- Top 10 example values ---")
        for i, doctype in enumerate(doctype_counts.head(10).index, 1):
            log.info("  %2d. %s", i, doctype)

        return True

    except Exception as exc:
        log.error("Analysis failed: %s", exc)
        return False


def main():
    success = analyze_doctype()
    if success:
        log.info("=== Analysis complete ===")
    else:
        log.error("=== Analysis failed ===")


if __name__ == "__main__":
    main()
