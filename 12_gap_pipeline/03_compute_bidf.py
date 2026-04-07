"""
03_compute_bidf.py

Stage 3: Incrementally compute Backward-IDF (BIDF) vectors.

BIDF_t is computed from ALL social-science papers published strictly before year t.
This uses the paper TF files from Stage 2 (papers_tf_{year}.parquet).

For each year t in 2000-2019:
  BIDF_tw = ln( |D_t| / (1 + df_t[w]) )
  where |D_t| = total papers before t,  df_t[w] = papers before t containing keyword w

Saves D:/CapstoneData/SciSciNet/processed/bidf_{year}.npy  — numpy array of shape (|W|,)
Keyword index order matches keywords_index.json saved alongside.
"""

import json
import logging
import math
from pathlib import Path

import numpy as np
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Paths ──────────────────────────────────────────────────────────────────────
KEYWORD_FILE  = Path("C:/Users/Lenovo/Desktop/Capstone/ai_concepts_display_names_lowercase.txt")
PROCESSED_DIR = Path("D:/CapstoneData/SciSciNet/processed")

# We compute BIDF for years 2000-2019.
# For gap calculation we need:
#   syllabus years 2015-2018 → BIDF_{t}
#   paper years  2000-2018  → BIDF_{paper_year}  (papers use their own year's BIDF)
BIDF_YEARS = range(2000, 2020)   # 2000 … 2019


def load_keywords(path: Path):
    with open(path, encoding="utf-8") as f:
        keywords = [line.strip().lower() for line in f if line.strip()]
    return keywords


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    # ── Build keyword index (stable ordering) ──────────────────────────────────
    index_file = PROCESSED_DIR / "keywords_index.json"
    if index_file.exists():
        with open(index_file, encoding="utf-8") as f:
            kw_index: dict[str, int] = json.load(f)
        keywords = list(kw_index.keys())
    else:
        keywords = load_keywords(KEYWORD_FILE)
        kw_index = {kw: i for i, kw in enumerate(keywords)}
        with open(index_file, "w", encoding="utf-8") as f:
            json.dump(kw_index, f, ensure_ascii=False)
        log.info("Saved keyword index → %s (%d terms)", index_file, len(keywords))

    W = len(keywords)
    log.info("Keyword vocabulary size: %d", W)

    # Accumulators (counts strictly before year t)
    doc_count = 0                    # total papers seen so far
    df_counts = np.zeros(W, dtype=np.int64)   # document-frequency per keyword

    for year in BIDF_YEARS:
        bidf_path = PROCESSED_DIR / f"bidf_{year}.npy"

        if bidf_path.exists():
            log.info("[%d] BIDF already exists — loading accumulators from paper TF to keep state …", year)
        else:
            # ── Compute and save BIDF for this year ───────────────────────────
            if doc_count == 0:
                log.info("[%d] No papers before this year yet — BIDF undefined; saving zeros.", year)
                bidf = np.zeros(W, dtype=np.float32)
            else:
                log.info("[%d] Computing BIDF (doc_count=%d) …", year, doc_count)
                # BIDF_w = ln(|D| / (1 + df_w))
                bidf = np.log(doc_count / (1.0 + df_counts)).astype(np.float32)
                # Clip negatives to 0 (shouldn't happen normally, but guard)
                bidf = np.clip(bidf, 0.0, None)

            np.save(bidf_path, bidf)
            log.info("  Saved → %s", bidf_path.name)

        # ── Update accumulators with papers FROM this year ────────────────────
        tf_path = PROCESSED_DIR / f"papers_tf_{year}.parquet"
        if not tf_path.exists():
            log.warning("  papers_tf_%d.parquet not found — run Stage 2 first.", year)
            continue

        df_papers = pd.read_parquet(tf_path, columns=["tf"])
        n_papers = len(df_papers)
        if n_papers == 0:
            log.info("  [%d] 0 papers — accumulators unchanged.", year)
            continue

        # Each 'tf' cell is a JSON string: {keyword: tf_value, ...}
        for tf_json in df_papers["tf"]:
            tf_dict = json.loads(tf_json)
            for kw in tf_dict:
                idx = kw_index.get(kw)
                if idx is not None:
                    df_counts[idx] += 1
        doc_count += n_papers
        log.info("  [%d] updated accumulators: +%d papers (total=%d)", year, n_papers, doc_count)

    log.info("Stage 3 complete — BIDF saved for years %d-%d.", min(BIDF_YEARS), max(BIDF_YEARS))


if __name__ == "__main__":
    main()
