"""
nlp_title_basic.py

Apply basic NLP preprocessing to the 'title' column of
ss_cleaned_all_source_correct.csv and produce ss_cleaned_all_source_nlp.csv
with an added 'title_nlp' column.

Processing steps per title:
  1. Lowercase
  2. Strip punctuation
  3. Remove stopwords (built-in list, no external library required)
  4. Simple suffix-based stemming for common English inflections
"""

import logging
import string

import numpy as np
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Config ─────────────────────────────────────────────────────────────────────
# Input: flat CSV produced by 02_data_extraction
INPUT_FILE  = r"D:\CapstoneData\SciSciNet\ss_cleaned\ss_cleaned_all_source_correct.csv"
# Output: same schema as input plus 'title_nlp' column
OUTPUT_FILE = r"D:\CapstoneData\SciSciNet\ss_cleaned\ss_cleaned_all_source_nlp.csv"

CHUNK_SIZE = 10_000
# ───────────────────────────────────────────────────────────────────────────────

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "up", "about", "into", "through", "during",
    "before", "after", "above", "below", "between", "among", "is", "are",
    "was", "were", "be", "been", "being", "have", "has", "had", "do", "does",
    "did", "will", "would", "could", "should", "may", "might", "must",
    "this", "that", "these", "those", "i", "you", "he", "she", "it", "we", "they",
    "me", "him", "her", "us", "them", "my", "your", "his", "its", "our", "their",
    "mine", "yours", "hers", "ours", "theirs", "what", "which", "who", "whom",
    "whose", "where", "when", "why", "how", "all", "any", "both", "each", "few",
    "more", "most", "other", "some", "such", "no", "nor", "not", "only", "own",
    "same", "so", "than", "too", "very", "can", "just", "now",
}

# Simple suffix-normalisation map (inflected -> base form)
STEM_MAP = {
    "studies": "study", "studied": "study", "studying": "study",
    "papers": "paper",
    "results": "result",
    "methods": "method",
    "systems": "system",
    "models": "model",
    "analyses": "analysis", "analyzed": "analyze", "analyzing": "analyze",
    "findings": "finding",
    "developments": "development",
    "applications": "application",
    "techniques": "technique",
    "approaches": "approach",
    "strategies": "strategy",
    "solutions": "solution",
    "challenges": "challenge",
    "opportunities": "opportunity",
    "implications": "implication",
    "limitations": "limitation",
}

_PUNCT_TABLE = str.maketrans("", "", string.punctuation)


def preprocess_title(text) -> str:
    """Return preprocessed title string, or '' for missing/empty input."""
    if pd.isna(text) or text == "":
        return ""
    try:
        text = str(text).lower()
        text = text.translate(_PUNCT_TABLE)
        tokens = [STEM_MAP.get(t, t) for t in text.split() if t not in STOPWORDS]
        return " ".join(tokens)
    except Exception:
        return ""


def process() -> int:
    """Stream INPUT_FILE, apply NLP to titles, write OUTPUT_FILE."""

    header_written = False
    total = 0
    chunk_count = 0

    for chunk in pd.read_csv(INPUT_FILE, chunksize=CHUNK_SIZE):
        chunk_count += 1
        chunk["title_nlp"] = chunk["title"].apply(preprocess_title)

        if chunk_count == 1:
            log.info("Sample NLP output (first 3 rows):")
            for _, row in chunk.head(3).iterrows():
                log.info("  orig: %s", str(row["title"])[:80])
                log.info("  nlp:  %s", str(row["title_nlp"])[:80])

        mode = "w" if not header_written else "a"
        chunk.to_csv(OUTPUT_FILE, mode=mode, header=not header_written,
                     index=False, encoding="utf-8")
        header_written = True

        total += len(chunk)
        if chunk_count % 50 == 0:
            log.info("  Processed %d records ...", total)

    return total


def analyze_output() -> None:
    """Log basic statistics about the NLP-processed titles."""

    import os
    size_mb = os.path.getsize(OUTPUT_FILE) / (1024 * 1024)
    df_sample = pd.read_csv(OUTPUT_FILE, nrows=10)
    log.info("Output: %s (%.2f MB)", OUTPUT_FILE, size_mb)
    log.info("Columns: %s", list(df_sample.columns))

    lengths = []
    for chunk in pd.read_csv(OUTPUT_FILE, chunksize=CHUNK_SIZE, usecols=["title_nlp"]):
        lengths.extend(
            chunk["title_nlp"].fillna("").apply(
                lambda x: len(x.split()) if isinstance(x, str) and x else 0
            ).tolist()
        )
        if len(lengths) >= 10_000:
            break

    if lengths:
        log.info("title_nlp word-count stats (sample %d): mean=%.1f  max=%d  min=%d",
                 len(lengths), np.mean(lengths), np.max(lengths), np.min(lengths))
    else:
        log.info("title_nlp word-count stats: no non-empty titles in sample.")


def main():
    log.info("=== NLP title preprocessing ===")
    log.info("Input:  %s", INPUT_FILE)
    log.info("Output: %s", OUTPUT_FILE)

    total = process()

    if total > 0:
        log.info("Done. Records processed: %d", total)
        analyze_output()
    else:
        log.error("No records processed -- check input file.")


if __name__ == "__main__":
    main()
