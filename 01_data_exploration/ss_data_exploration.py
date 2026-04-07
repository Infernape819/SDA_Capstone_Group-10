"""
ss_data_exploration.py

Explore SciSciNet CSV files: check file sizes, raw line formats, pandas headers,
dtype/null summaries, and the L0/L1 field structure.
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


def check_csv_format(file_path, sample_size=20):
    """Check CSV file format: size, raw line structure, dtypes, null counts."""

    log.info("=" * 60)
    log.info("Checking file: %s", os.path.basename(file_path))
    log.info("=" * 60)

    try:
        file_size = os.path.getsize(file_path) / (1024 * 1024)
        log.info("File size: %.2f MB", file_size)

        log.info("--- Raw text (first 5 lines) ---")
        with open(file_path, "r", encoding="utf-8") as f:
            first_lines = [next(f) for _ in range(5)]

        for i, line in enumerate(first_lines, 1):
            log.info("  Line %d: %s ...", i, repr(line[:100]))
            log.info("    Comma count: %d", line.count(","))

        log.info("--- Pandas read ---")
        try:
            header_df = pd.read_csv(file_path, nrows=0)
            log.info("  Columns (%d): %s", len(header_df.columns), list(header_df.columns))
        except Exception as exc:
            log.warning("  Failed to read header: %s", exc)

        try:
            df_sample = pd.read_csv(file_path, nrows=sample_size)
            log.info("  Sample shape: %s", df_sample.shape)

            log.info("--- First 3 rows ---")
            for i in range(min(3, len(df_sample))):
                log.info("  Row %d: %s", i + 1, dict(df_sample.iloc[i]))

            log.info("--- Dtypes and null counts ---")
            for col in df_sample.columns:
                null_count = df_sample[col].isnull().sum()
                log.info(
                    "  %-30s  dtype=%-10s  nulls=%d/%d (%.1f%%)",
                    col, df_sample[col].dtype, null_count,
                    len(df_sample), null_count / len(df_sample) * 100,
                )
            return True, df_sample

        except Exception as exc:
            log.warning("  Failed to read data: %s", exc)

            log.info("  Trying alternate separators ...")
            for sep in [",", ";", "\t", "|"]:
                try:
                    df_test = pd.read_csv(file_path, nrows=5, sep=sep)
                    log.info("  Separator '%s': %d columns", sep, len(df_test.columns))
                except Exception as sep_exc:
                    log.info("  Separator '%s': failed (%s)", sep, sep_exc)

            return False, None

    except Exception as exc:
        log.error("Error checking file: %s", exc)
        return False, None


def analyze_l0_l1_structure(file_path):
    """Analyse paperid <-> level <-> display_name relationships in the L0/L1 file."""

    log.info("=" * 60)
    log.info("Analysing L0/L1 structure: %s", os.path.basename(file_path))
    log.info("=" * 60)

    try:
        df_sample = pd.read_csv(file_path, nrows=1000)

        paperid_counts = df_sample["paperid"].value_counts()
        log.info("Papers in sample: %d", len(paperid_counts))
        log.info("Avg L0/L1 records per paper: %.2f", len(df_sample) / len(paperid_counts))

        log.info("--- Level distribution ---")
        for level, count in df_sample["level"].value_counts().sort_index().items():
            log.info("  Level %s: %d records", level, count)

        log.info("--- First 5 records ---")
        for i in range(min(5, len(df_sample))):
            row = df_sample.iloc[i]
            log.info(
                "  PaperID: %s  Level: %s  Field: %s",
                row["paperid"], row["level"], row["display_name"],
            )
        return True

    except Exception as exc:
        log.error("Failed to analyse L0/L1 structure: %s", exc)
        return False


def main():
    # Key files to inspect, in typical pipeline order
    key_files = [
        # Paper-field mapping (L0 and L1 classifications)
        "sciscinet_paperfields_L0L1.csv",
        # Paper metadata: year, doi, doctype
        "sciscinet_papers.csv",
        # Paper titles (tab-separated)
        "sciscinet_papertitle.csv",
        # Paper abstracts (tab-separated, largest file)
        "sciscinet_paperabstract_ss.csv",
    ]

    log.info("=== SciSciNet data exploration ===")

    for file_name in key_files:
        file_path = os.path.join(BASE_DIR, file_name)

        if os.path.exists(file_path):
            success, _ = check_csv_format(file_path)

            if file_name == "sciscinet_paperfields_L0L1.csv" and success:
                analyze_l0_l1_structure(file_path)
        else:
            log.warning("File not found: %s", file_name)

    log.info("Exploration complete.")


if __name__ == "__main__":
    main()
