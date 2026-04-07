"""
analyze_sciscinet_files.py

List and preview multiple SciSciNet CSV files and the optional cited_papers/
subdirectory: file size, shape, column names, dtypes, and first rows.
This is an exploratory utility -- not part of the production pipeline.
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
# Root directory containing all raw SciSciNet CSV files
BASE_DIR = r"D:\CapstoneData\SciSciNet\ss\ss"
# ───────────────────────────────────────────────────────────────────────────────


def analyze_csv_file(file_path, max_rows=10):
    """Print structure and content preview for a single CSV file."""

    log.info("=== Analysing file: %s ===", os.path.basename(file_path))

    try:
        file_size = os.path.getsize(file_path) / (1024 * 1024)
        log.info("File size: %.2f MB", file_size)

        df_sample = pd.read_csv(file_path, nrows=max_rows)

        log.info("Shape: %s", df_sample.shape)
        log.info("Columns: %s", list(df_sample.columns))

        log.info("Dtypes:")
        for col in df_sample.columns:
            log.info("  - %-30s %s", col, df_sample[col].dtype)

        log.info("First %d rows:\n%s", max_rows, df_sample.to_string(index=False))
        return True

    except Exception as exc:
        log.error("Error reading file: %s", exc)
        return False


def main():
    # Main SciSciNet files to analyse
    files_to_analyze = [
        # Base paper ID list
        "paper_id_ss.csv",
        # Author-paper mapping
        "sciscinet_authors_paperid.csv",
        # Paper abstracts (tab-separated)
        "sciscinet_paperabstract_ss.csv",
        # L0/L1 field classifications
        "sciscinet_paperfields_L0L1.csv",
        # Paper-reference links
        "sciscinet_paperrefs.csv",
        # Paper metadata: year, doi, doctype
        "sciscinet_papers.csv",
        # Paper titles (tab-separated)
        "sciscinet_papertitle.csv",
        # Author affiliation info
        "sciscinet_paper_author_affiliation.csv",
    ]

    log.info("=== Analysing SciSciNet data files ===")

    for file_name in files_to_analyze:
        file_path = os.path.join(BASE_DIR, file_name)

        if os.path.exists(file_path):
            analyze_csv_file(file_path)
        else:
            log.warning("File not found: %s", file_name)

    # Optional: check cited_papers/ subdirectory
    # Directory containing papers cited by the SS papers
    cited_papers_dir = os.path.join(BASE_DIR, "cited_papers")
    if os.path.exists(cited_papers_dir):
        log.info("=== Analysing cited_papers/ directory ===")

        cited_files = [
            "authors_paperid.csv",
            "cited_papers_id.csv",
            "paper_author_affiliation.csv",
            "paperfields_L0L1.csv",
            "papers.csv",
        ]

        for file_name in cited_files:
            file_path = os.path.join(cited_papers_dir, file_name)

            if os.path.exists(file_path):
                analyze_csv_file(file_path)
            else:
                log.warning("File not found: %s", file_name)


if __name__ == "__main__":
    main()
