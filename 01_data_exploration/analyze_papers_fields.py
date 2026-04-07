"""
analyze_papers_fields.py

Read sciscinet_papers.csv and print per-column statistics:
dtype, unique counts, missing values, value distributions or min/max.
Also reports DOI format patterns if the column is present.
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
# Number of rows to sample for analysis (full-file stats would be too slow)
SAMPLE_ROWS = 1000
# ───────────────────────────────────────────────────────────────────────────────


def analyze_papers_fields():
    """Print field-level statistics for sciscinet_papers.csv."""

    log.info("=== Analysing sciscinet_papers.csv fields ===")

    try:
        df_header = pd.read_csv(PAPERS_FILE, nrows=0)
        log.info("Total columns: %d", len(df_header.columns))
        log.info("All fields: %s", list(df_header.columns))

        df_sample = pd.read_csv(PAPERS_FILE, nrows=SAMPLE_ROWS)
        log.info("Sample size: %d rows", len(df_sample))

        log.info("=== Per-field analysis ===")

        for col in df_sample.columns:
            unique_count = df_sample[col].nunique()
            missing_count = df_sample[col].isnull().sum()
            missing_pct = missing_count / len(df_sample) * 100

            log.info("--- Field: %s ---", col)
            log.info("  dtype:   %s", df_sample[col].dtype)
            log.info("  unique:  %d", unique_count)
            log.info("  missing: %d / %d (%.1f%%)", missing_count, len(df_sample), missing_pct)

            if unique_count <= 20:
                # Categorical field: show top-5 value distribution
                value_counts = df_sample[col].value_counts().head(5)
                log.info("  Top-5 values:")
                for value, count in value_counts.items():
                    log.info("    %-30s : %d (%.1f%%)", value, count, count / len(df_sample) * 100)
            else:
                if pd.api.types.is_numeric_dtype(df_sample[col]):
                    log.info("  range: %s -- %s", df_sample[col].min(), df_sample[col].max())
                else:
                    samples = df_sample[col].dropna().head(3).tolist()
                    log.info("  sample values: %s", samples)

        # Extra DOI format check
        if "doi" in df_sample.columns:
            log.info("=== DOI field extra analysis ===")
            doi_samples = df_sample["doi"].dropna().head(5).tolist()
            log.info("DOI examples: %s", doi_samples)
            doi_with_url = df_sample["doi"].str.contains("doi.org", na=False).sum()
            log.info("DOIs containing 'doi.org': %d", doi_with_url)

        return True

    except Exception as exc:
        log.error("Analysis failed: %s", exc)
        return False


def main():
    success = analyze_papers_fields()
    if success:
        log.info("=== Analysis complete ===")
    else:
        log.error("=== Analysis failed ===")


if __name__ == "__main__":
    main()
