"""
convert_json_to_parquet.py
───────────────────────────
One-time preprocessing step: convert the OSP syllabus full-text JSON
(NDJSON, ~5 GB) into a compact Parquet file indexed by SID.

Why this exists
───────────────
12_gap_pipeline/01_build_syllabus_corpus.py needs the syllabus raw text
for every target syllabus. Without this script, it streams the entire
5 GB JSON on every run. Running this script once produces a ~400 MB
Parquet file that can be read in seconds.

Input
─────
  D:/CapstoneData/OSP/original/syllabus_doc_10pct.json
  Format: newline-delimited JSON (NDJSON), one record per line.
  Schema: {"SID": <int>, "text": "<str>"}

Output
──────
  D:/CapstoneData/OSP/processed/syllabus_doc_text.parquet
  Columns:
    SID   : str   – syllabus unique ID (kept as string for consistent joins)
    text  : str   – raw full text of the syllabus (empty string if missing)

Usage
─────
  python convert_json_to_parquet.py

  Run once before 12_gap_pipeline/01_build_syllabus_corpus.py.
  Safe to re-run; skips if output already exists (use --force to overwrite).
"""

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import pandas as pd

# ── paths ──────────────────────────────────────────────────────────────────────
INPUT_JSON  = Path(r"D:/CapstoneData/OSP/original/syllabus_doc_10pct.json")
OUTPUT_DIR  = Path(r"D:/CapstoneData/OSP/processed")
OUTPUT_FILE = OUTPUT_DIR / "syllabus_doc_text.parquet"

# How many records to accumulate before flushing to disk as a parquet chunk.
# Larger = fewer writes, more RAM. 500k records ≈ 1-2 GB RAM at peak.
FLUSH_EVERY = 200_000

# ── logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger(__name__)


def convert(force: bool = False) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if OUTPUT_FILE.exists() and not force:
        size_mb = OUTPUT_FILE.stat().st_size / 1_048_576
        log.info("Output already exists (%.1f MB): %s", size_mb, OUTPUT_FILE)
        log.info("Use --force to overwrite.")
        return

    if not INPUT_JSON.exists():
        log.error("Input file not found: %s", INPUT_JSON)
        sys.exit(1)

    input_size_gb = INPUT_JSON.stat().st_size / 1_073_741_824
    log.info("Input : %s  (%.2f GB)", INPUT_JSON.name, input_size_gb)
    log.info("Output: %s", OUTPUT_FILE)
    log.info("Converting NDJSON → Parquet …")

    t0 = time.time()
    records: list[dict] = []
    chunks: list[pd.DataFrame] = []
    total = 0
    errors = 0

    with open(INPUT_JSON, encoding="utf-8", errors="replace") as f:
        for lineno, raw in enumerate(f, 1):
            raw = raw.strip()
            if not raw:
                continue
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                errors += 1
                if errors <= 5:
                    log.warning("  JSON parse error on line %d (skipped)", lineno)
                continue

            records.append({
                "SID":  str(obj.get("SID", "")),
                "text": obj.get("text", "") or "",
            })
            total += 1

            if len(records) >= FLUSH_EVERY:
                chunk_df = pd.DataFrame(records)
                chunks.append(chunk_df)
                records = []
                elapsed = time.time() - t0
                log.info("  %d records read  (%.0f s elapsed)", total, elapsed)

    # flush remainder
    if records:
        chunks.append(pd.DataFrame(records))

    log.info("Concatenating %d chunks …", len(chunks))
    df = pd.concat(chunks, ignore_index=True)

    # deduplicate: keep last occurrence (latest text wins)
    before_dedup = len(df)
    df = df.drop_duplicates(subset="SID", keep="last")
    log.info("Rows before dedup: %d  after: %d", before_dedup, len(df))

    # text stats
    empty = (df["text"] == "").sum()
    log.info("Empty text: %d / %d  (%.1f%%)", empty, len(df),
             100 * empty / max(len(df), 1))

    log.info("Writing Parquet …")
    df.to_parquet(OUTPUT_FILE, index=False, compression="snappy")

    size_mb = OUTPUT_FILE.stat().st_size / 1_048_576
    elapsed = time.time() - t0
    log.info("Done. %d records  →  %.1f MB  in %.0f s", len(df), size_mb, elapsed)
    if errors:
        log.warning("%d lines skipped due to JSON parse errors.", errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Convert OSP syllabus JSON to Parquet.")
    parser.add_argument("--force", action="store_true",
                        help="Overwrite output if it already exists.")
    args = parser.parse_args()
    convert(force=args.force)
