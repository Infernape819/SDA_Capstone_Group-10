"""
lowercase_display_names.py

Convert all 'display_name' values in ai_concepts_panel.csv to lowercase,
then write:
  - ai_concepts_display_names_lowercase.txt  (one keyword per line)
  - ai_concepts_panel_lowercase.csv          (original CSV + lowercase column)

Also runs a consistency check comparing the new lowercase list against the
original ai_concepts_display_names.txt (if it exists).
"""

import logging
from collections import Counter

import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Config ─────────────────────────────────────────────────────────────────────
# Input: AI concept panel CSV with a 'display_name' column
INPUT_CSV         = r"C:\Users\Lenovo\Desktop\Capstone\ai_concepts_panel.csv"
# Output: plain-text keyword list (one per line, all lowercase)
OUTPUT_TXT        = r"C:\Users\Lenovo\Desktop\Capstone\ai_concepts_display_names_lowercase.txt"
# Output: original CSV with an extra 'display_name_lower' column
OUTPUT_CSV        = r"C:\Users\Lenovo\Desktop\Capstone\ai_concepts_panel_lowercase.csv"
# Optional reference file for comparison (original mixed-case display names)
ORIGINAL_NAMES_TXT = r"C:\Users\Lenovo\Desktop\Capstone\ai_concepts_display_names.txt"
# ───────────────────────────────────────────────────────────────────────────────


def lowercase_display_names() -> pd.DataFrame | None:
    """Read INPUT_CSV, add lowercase column, save TXT and CSV outputs."""

    log.info("=== Lowercasing AI concept display names ===")

    try:
        df = pd.read_csv(INPUT_CSV)
        log.info("Loaded %d rows from %s", len(df), INPUT_CSV)

        df["display_name_lower"] = df["display_name"].str.lower()

        changed   = (df["display_name"] != df["display_name_lower"]).sum()
        unchanged = len(df) - changed
        log.info("Total concepts: %d  Changed: %d (%.1f%%)  Unchanged: %d",
                 len(df), changed, changed / len(df) * 100, unchanged)

        log.info("Sample conversions (first 5):")
        for _, row in df.head(5).iterrows():
            log.info("  '%s'  ->  '%s'", row["display_name"], row["display_name_lower"])

        # Write plain-text keyword list
        with open(OUTPUT_TXT, "w", encoding="utf-8") as f:
            for name in df["display_name_lower"]:
                f.write(name + "\n")
        log.info("Saved keyword list -> %s", OUTPUT_TXT)

        # Write enriched CSV
        df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8")
        log.info("Saved enriched CSV -> %s", OUTPUT_CSV)

        # Per-level examples
        if "level" in df.columns:
            for level in sorted(df["level"].unique()):
                examples = df[df["level"] == level]["display_name_lower"].head(3).tolist()
                log.info("Level %s examples: %s", level, examples)

        return df

    except Exception as exc:
        log.error("Failed: %s", exc)
        return None


def compare_with_original() -> None:
    """Compare lowercase list with the original mixed-case reference file."""

    import os
    if not os.path.exists(ORIGINAL_NAMES_TXT):
        log.info("Original names file not found (%s) -- skipping comparison.",
                 ORIGINAL_NAMES_TXT)
        return

    log.info("=== Comparing with original names file ===")

    try:
        with open(ORIGINAL_NAMES_TXT, "r", encoding="utf-8") as f:
            original = [line.strip() for line in f if line.strip()]

        with open(OUTPUT_TXT, "r", encoding="utf-8") as f:
            lowercase = [line.strip() for line in f if line.strip()]

        log.info("Original count:  %d", len(original))
        log.info("Lowercase count: %d", len(lowercase))

        # Check for duplicates introduced by lowercasing
        counter = Counter(lowercase)
        duplicates = {k: v for k, v in counter.items() if v > 1}

        if duplicates:
            log.warning("%d duplicate entries after lowercasing:", len(duplicates))
            for concept, count in list(duplicates.items())[:5]:
                log.warning("  '%s' appears %d times", concept, count)
        else:
            log.info("No duplicates introduced by lowercasing -- OK")

    except Exception as exc:
        log.error("Comparison failed: %s", exc)


def main():
    result_df = lowercase_display_names()

    if result_df is not None:
        compare_with_original()
        log.info("=== Complete ===")
        log.info("Keyword list: %s", OUTPUT_TXT)
        log.info("Enriched CSV: %s", OUTPUT_CSV)
    else:
        log.error("Lowercasing failed.")


if __name__ == "__main__":
    main()
