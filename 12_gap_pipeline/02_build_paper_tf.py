"""
02_build_paper_tf.py

Stage 2: Build per-year TF vectors for SciSciNet social-science papers.

For each year 2000-2018:
  - Load all social-science field CSVs from SciSciNet
  - Compute TF vectors over the AI keyword dictionary (n-gram sliding window)
  - Drop papers with zero AI keyword hits
  - Save to D:/CapstoneData/SciSciNet/processed/papers_tf_{year}.parquet

Output columns per file:
  paper_id, year, L0_field, tf  (tf is a dict: keyword → TF value)
"""

import json
import logging
import os
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

N_WORKERS = max(1, os.cpu_count() - 1)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Paths ──────────────────────────────────────────────────────────────────────
SS_DIR       = Path("D:/CapstoneData/SciSciNet/ss_cleaned/organized_by_year_l0")
KEYWORD_FILE = Path("C:/Users/Lenovo/Desktop/Capstone/ai_concepts_display_names_lowercase.txt")
OUTPUT_DIR   = Path("D:/CapstoneData/SciSciNet/processed")

SS_SOCIAL_FIELDS = [
    "Economics", "Political_science", "Psychology",
    "Sociology", "Geography", "History", "Philosophy",
]

YEARS = range(2000, 2020)   # 2000 … 2019 (inclusive; 2019 needed for gap windows)


# ── Keyword helpers ────────────────────────────────────────────────────────────

def load_keywords(path: Path):
    with open(path, encoding="utf-8") as f:
        keywords = [line.strip().lower() for line in f if line.strip()]
    by_len = defaultdict(set)
    for kw in keywords:
        by_len[len(kw.split())].add(kw)
    max_n = max(by_len.keys())
    return keywords, by_len, max_n


def count_keywords(text: str, by_len: dict, max_n: int) -> dict:
    """Return {keyword: count} for all AI keywords found in text (n-gram match)."""
    if not text:
        return {}
    tokens = text.lower().split()
    counts: dict[str, int] = defaultdict(int)
    for n in range(1, min(max_n, len(tokens)) + 1):
        kw_set = by_len.get(n)
        if not kw_set:
            continue
        for i in range(len(tokens) - n + 1):
            ng = " ".join(tokens[i : i + n])
            if ng in kw_set:
                counts[ng] += 1
    return dict(counts)


def counts_to_tf(counts: dict) -> dict:
    """Normalise raw keyword counts to term-frequency values."""
    total = sum(counts.values())
    if total == 0:
        return {}
    return {kw: cnt / total for kw, cnt in counts.items()}


# ── Per-year processing ────────────────────────────────────────────────────────

def process_year_worker(year: int) -> str:
    """
    Top-level wrapper called by ProcessPoolExecutor workers.
    Each worker re-loads keywords from disk (avoids serialising the large dict).
    Returns a status string for logging.
    """
    import logging as _logging
    _log = _logging.getLogger(f"worker.{year}")
    if not _log.handlers:
        _log.addHandler(_logging.StreamHandler())
        _log.setLevel(_logging.INFO)

    _, by_len, max_n = load_keywords(KEYWORD_FILE)
    process_year(year, by_len, max_n, OUTPUT_DIR)
    return f"year {year} done"


def process_year(year: int, by_len: dict, max_n: int, output_dir: Path) -> None:
    out_path = output_dir / f"papers_tf_{year}.parquet"
    if out_path.exists():
        log.info("  [%d] already exists — skipping.", year)
        return

    records = []
    total_loaded = 0

    for field_name in SS_SOCIAL_FIELDS:
        csv_path = SS_DIR / str(year) / f"{year}_{field_name}.csv"
        if not csv_path.exists():
            continue

        chunk_iter = pd.read_csv(
            csv_path,
            usecols=["paper_id", "year", "L0_field", "title_nlp", "abstract_nlp"],
            dtype={"paper_id": str, "year": str, "L0_field": str},
            chunksize=20_000,
        )
        for chunk in chunk_iter:
            total_loaded += len(chunk)
            chunk["text"] = (
                chunk["title_nlp"].fillna("") + " " + chunk["abstract_nlp"].fillna("")
            ).str.strip()

            for row in chunk.itertuples(index=False):
                kw_counts = count_keywords(row.text, by_len, max_n)
                if not kw_counts:
                    continue   # drop papers with no AI keyword hits
                tf = counts_to_tf(kw_counts)
                records.append({
                    "paper_id": row.paper_id,
                    "year":     year,
                    "L0_field": row.L0_field,
                    "tf":       json.dumps(tf),   # store as JSON string for parquet compat
                })

    if not records:
        log.warning("  [%d] no AI-relevant papers found.", year)
        # Write empty file so we don't retry
        pd.DataFrame(columns=["paper_id", "year", "L0_field", "tf"]).to_parquet(out_path, index=False)
        return

    df = pd.DataFrame(records)
    df.to_parquet(out_path, index=False)
    log.info("  [%d] loaded %d papers → %d AI-relevant saved to %s",
             year, total_loaded, len(df), out_path.name)


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Determine which years still need processing
    pending = [yr for yr in YEARS
               if not (OUTPUT_DIR / f"papers_tf_{yr}.parquet").exists()]
    already_done = len(list(YEARS)) - len(pending)
    log.info("%d years already processed, %d pending → running with %d workers.",
             already_done, len(pending), min(N_WORKERS, len(pending)) if pending else 0)

    if not pending:
        log.info("All years already processed — Stage 2 complete.")
        return

    # Each year is fully independent → distribute across processes.
    with ProcessPoolExecutor(max_workers=min(N_WORKERS, len(pending))) as executor:
        future_to_year = {executor.submit(process_year_worker, yr): yr for yr in pending}
        for fut in as_completed(future_to_year):
            yr = future_to_year[fut]
            try:
                msg = fut.result()
                log.info("  ✓ %s", msg)
            except Exception as exc:
                log.error("  ✗ year %d failed: %s", yr, exc)

    log.info("Stage 2 complete.")


if __name__ == "__main__":
    main()
