"""
ss_data_extract_correct.py

Extract and merge SciSciNet paper records into a single clean CSV.

Pipeline:
  1. Build in-memory lookup dicts from:
       - sciscinet_paperfields_L0L1.csv  (L0 / L1 field per paper)
       - sciscinet_papers.csv            (year, doi, doctype per paper)
       - sciscinet_papertitle.csv        (title per paper, tab-separated)
  2. Stream paper_id_ss.csv in chunks, enrich each row with the above lookups,
     and append to the output CSV.
  3. Verify that output row count matches input row count.

Output columns: paper_id, L0_field, L1_field, year, doi, doctype, title
Output file:    ss_cleaned_all_source_correct.csv
"""

import gc
import logging

import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Config ─────────────────────────────────────────────────────────────────────
# CSV mapping each paper to its L0 and L1 field labels
FIELDS_FILE  = r"D:\CapstoneData\SciSciNet\ss\ss\sciscinet_paperfields_L0L1.csv"
# CSV with paper metadata: year, doi, doctype
PAPERS_FILE  = r"D:\CapstoneData\SciSciNet\ss\ss\sciscinet_papers.csv"
# Tab-separated CSV with paper titles
TITLES_FILE  = r"D:\CapstoneData\SciSciNet\ss\ss\sciscinet_papertitle.csv"
# Base list of social-science paper IDs to extract
BASE_FILE    = r"D:\CapstoneData\SciSciNet\ss\ss\paper_id_ss.csv"
# Output file: one row per paper with all fields merged
OUTPUT_FILE  = r"D:\CapstoneData\SciSciNet\ss_cleaned\ss_cleaned_all_source_correct.csv"

CHUNK_SIZE_LOOKUP = 100_000   # rows per chunk when building lookup dicts
CHUNK_SIZE_BASE   = 50_000    # rows per chunk when streaming the base file
# ───────────────────────────────────────────────────────────────────────────────


def create_lookup_mappings() -> dict:
    """Build paperid → (L0, L1, year, doi, doctype, title) lookup dicts."""

    log.info("=== Step 1: Building lookup dicts ===")
    mappings: dict = {}

    # L0 / L1 field mappings
    log.info("Building L0/L1 mappings from %s ...", FIELDS_FILE)
    l0_mapping: dict = {}
    l1_mapping: dict = {}
    total = 0
    for chunk in pd.read_csv(FIELDS_FILE, chunksize=CHUNK_SIZE_LOOKUP):
        for row in chunk.itertuples(index=False):
            if row.level == 0:
                l0_mapping[row.paperid] = row.display_name
            elif row.level == 1:
                l1_mapping[row.paperid] = row.display_name
        total += len(chunk)
        if total % 500_000 == 0:
            log.info("  Processed L0/L1 records: %d", total)

    mappings["l0"] = l0_mapping
    mappings["l1"] = l1_mapping
    log.info("  L0 entries: %d  L1 entries: %d", len(l0_mapping), len(l1_mapping))

    # Paper metadata (year, doi, doctype)
    log.info("Building paper metadata mappings from %s ...", PAPERS_FILE)
    year_mapping: dict = {}
    doi_mapping: dict = {}
    doctype_mapping: dict = {}
    total = 0
    for chunk in pd.read_csv(
        PAPERS_FILE, chunksize=CHUNK_SIZE_LOOKUP,
        usecols=["paperid", "year", "doi", "doctype"],
    ):
        for row in chunk.itertuples(index=False):
            year_mapping[row.paperid]    = row.year
            doi_mapping[row.paperid]     = row.doi
            doctype_mapping[row.paperid] = row.doctype
        total += len(chunk)
        if total % 500_000 == 0:
            log.info("  Processed paper records: %d", total)

    mappings["year"]    = year_mapping
    mappings["doi"]     = doi_mapping
    mappings["doctype"] = doctype_mapping
    log.info("  Paper metadata entries: %d", len(year_mapping))

    # Paper titles (tab-separated file)
    log.info("Building title mapping from %s ...", TITLES_FILE)
    title_mapping: dict = {}
    total = 0
    for chunk in pd.read_csv(TITLES_FILE, sep="\t", chunksize=CHUNK_SIZE_LOOKUP):
        for row in chunk.itertuples(index=False):
            title_mapping[row.paperid] = row.title
        total += len(chunk)
        if total % 500_000 == 0:
            log.info("  Processed title records: %d", total)

    mappings["title"] = title_mapping
    log.info("  Title entries: %d", len(title_mapping))

    return mappings


def process_base_paper_ids(mappings: dict) -> int:
    """Stream BASE_FILE, look up all fields, and write to OUTPUT_FILE."""

    log.info("=== Step 2: Processing base paper IDs from %s ===", BASE_FILE)

    header = ["paper_id", "L0_field", "L1_field", "year", "doi", "doctype", "title"]
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(",".join(header) + "\n")

    total_processed = 0
    chunk_count = 0

    for base_chunk in pd.read_csv(BASE_FILE, chunksize=CHUNK_SIZE_BASE):
        chunk_count += 1

        results = [
            {
                "paper_id": row.paperid,
                "L0_field": mappings["l0"].get(row.paperid, ""),
                "L1_field": mappings["l1"].get(row.paperid, ""),
                "year":     mappings["year"].get(row.paperid, ""),
                "doi":      mappings["doi"].get(row.paperid, ""),
                "doctype":  mappings["doctype"].get(row.paperid, ""),
                "title":    mappings["title"].get(row.paperid, ""),
            }
            for row in base_chunk.itertuples(index=False)
        ]

        df_chunk = pd.DataFrame(results)
        df_chunk.to_csv(OUTPUT_FILE, mode="a", header=False, index=False,
                        encoding="utf-8", na_rep="")

        total_processed += len(df_chunk)
        if chunk_count % 10 == 0:
            log.info("  Processed %d records (chunk %d) ...", total_processed, chunk_count)

        del base_chunk, results
        gc.collect()

    log.info("  Total records written: %d", total_processed)
    return total_processed


def verify_output() -> bool:
    """Verify that output row count matches base file row count."""

    log.info("=== Step 3: Verifying output ===")

    import os

    try:
        file_size = os.path.getsize(OUTPUT_FILE) / (1024 * 1024)
        df_sample = pd.read_csv(OUTPUT_FILE, nrows=5)
        log.info("Output file: %s (%.2f MB)", OUTPUT_FILE, file_size)
        log.info("Columns: %s", list(df_sample.columns))
        log.info("First 5 rows:\n%s", df_sample.to_string(index=False))

        output_rows = sum(len(c) for c in pd.read_csv(OUTPUT_FILE, chunksize=100_000))
        base_rows   = sum(len(c) for c in pd.read_csv(BASE_FILE,   chunksize=100_000))

        log.info("Base file rows:   %d", base_rows)
        log.info("Output file rows: %d", output_rows)
        log.info("Difference:       %d", base_rows - output_rows)

        if base_rows == output_rows:
            log.info("Row counts match -- OK")
        else:
            log.warning("Row count mismatch!")

        return True

    except Exception as exc:
        log.error("Verification failed: %s", exc)
        return False


def main():
    log.info("=== SciSciNet data extraction ===")
    log.info("Base: %s", BASE_FILE)
    log.info("Output: %s", OUTPUT_FILE)

    mappings = create_lookup_mappings()
    total = process_base_paper_ids(mappings)

    if total > 0:
        log.info("Data extraction complete. Records written: %d", total)
        verify_output()
    else:
        log.error("Data extraction failed -- no records written.")


if __name__ == "__main__":
    main()
