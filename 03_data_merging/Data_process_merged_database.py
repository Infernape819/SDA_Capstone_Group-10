"""
Data_process_merged_database.py

Process the merged OSP + SciSciNet CSV (~8.8 GB) and produce a
one-row-per-syllabus output.

For each unique SID:
  - Keep S_Year, OSP_Name, Field_L0 from the first row seen
  - Collect unique cited paper titles and concatenate with syllabus text
    into a single 'text_data' field

Input:  OSP_final_cleaned.csv  (8.8 GB, many rows per SID due to title join)
Output: OSP_gap_calculation.csv (one row per SID)
"""

import gc
import logging
from collections import defaultdict

import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Config ─────────────────────────────────────────────────────────────────────
# Input: merged OSP + SciSciNet CSV produced by the earlier join step
INPUT_FILE  = r"D:\CapstoneData\OSP\processed\OSP&ScisciNet_SS_Cleaned\OSP_final_cleaned.csv"
# Output: one row per SID with concatenated text
OUTPUT_FILE = r"D:\CapstoneData\OSP\processed\OSP&ScisciNet_SS_Cleaned\OSP_gap_calculation.csv"

CHUNK_SIZE  = 5_000    # rows per chunk during streaming
BATCH_SIZE  = 10_000   # SIDs per batch when building the final DataFrame
# ───────────────────────────────────────────────────────────────────────────────


class SyllabusDataProcessor:
    """Stream a large OSP CSV and aggregate it to one row per SID."""

    def __init__(self, file_path: str):
        self.file_path = file_path
        self.processed_data: dict = defaultdict(lambda: {
            "S_Year":    None,
            "OSP_Name":  None,
            "Field_L0":  None,
            "text":      None,
            "titles":    set(),
            "row_count": 0,
        })
        self.final_df: pd.DataFrame | None = None

    def process(self, chunksize: int = CHUNK_SIZE) -> pd.DataFrame:
        """Stream the input file chunk by chunk and accumulate per-SID data."""

        log.info("=== Processing %s ===", self.file_path)
        log.info("Chunk size: %d rows", chunksize)

        total_rows = 0
        chunk_count = 0

        try:
            for chunk in pd.read_csv(self.file_path, chunksize=chunksize, low_memory=False):
                chunk_count += 1
                total_rows += len(chunk)

                for sid, group in chunk.groupby("SID"):
                    entry = self.processed_data[sid]

                    # Initialise metadata from the first row seen for this SID
                    if entry["S_Year"] is None:
                        entry["S_Year"]   = group["S_Year"].iloc[0]
                        entry["OSP_Name"] = group["OSP_Name"].iloc[0]
                        entry["Field_L0"] = group["Field_L0"].iloc[0]
                        entry["text"]     = group["text"].iloc[0]

                    entry["row_count"] += len(group)

                    valid_titles = [
                        str(t) for t in group["title"].unique() if pd.notna(t)
                    ]
                    entry["titles"].update(valid_titles)

                if chunk_count % 20 == 0:
                    log.info("  Chunks: %d  Rows: %d  Unique SIDs: %d",
                             chunk_count, total_rows, len(self.processed_data))

                if chunk_count % 100 == 0:
                    gc.collect()

            log.info("Streaming complete. Chunks: %d  Rows: %d  Unique SIDs: %d",
                     chunk_count, total_rows, len(self.processed_data))

            self.final_df = self._build_final_dataframe()
            return self.final_df

        except Exception as exc:
            log.error("Error during processing (chunk %d): %s", chunk_count, exc)
            if chunk_count > 0:
                log.info("Saving partial results ...")
                self.final_df = self._build_final_dataframe()
                return self.final_df
            raise

    def _build_final_dataframe(self) -> pd.DataFrame:
        """Convert the accumulated dict to a DataFrame in batches."""

        log.info("Building final DataFrame (%d unique SIDs) ...", len(self.processed_data))

        all_sids = list(self.processed_data.keys())
        batches = []

        for start in range(0, len(all_sids), BATCH_SIZE):
            batch_sids = all_sids[start : start + BATCH_SIZE]
            batch_rows = []

            for sid in batch_sids:
                data = self.processed_data[sid]
                titles_list = sorted(data["titles"])
                text_val = data["text"]

                if pd.isna(text_val) or text_val == "":
                    text_data = " ".join(titles_list)
                else:
                    text_data = f"{text_val} {' '.join(titles_list)}"

                batch_rows.append({
                    "SID":           sid,
                    "S_Year":        data["S_Year"],
                    "OSP_Name":      data["OSP_Name"],
                    "Field_L0":      data["Field_L0"],
                    "text_data":     text_data,
                    "num_titles":    len(titles_list),
                    "original_rows": data["row_count"],
                })

            batches.append(pd.DataFrame(batch_rows))
            log.info("  Batch %d/%d done (%d rows)",
                     start // BATCH_SIZE + 1,
                     (len(all_sids) + BATCH_SIZE - 1) // BATCH_SIZE,
                     len(batch_rows))
            gc.collect()

        final_df = pd.concat(batches, ignore_index=True)
        log.info("Final DataFrame: %d rows", len(final_df))
        return final_df

    def print_summary(self) -> None:
        """Log summary statistics for the processed DataFrame."""

        if self.final_df is None:
            log.warning("Call process() first.")
            return

        total_original = self.final_df["original_rows"].sum()
        log.info("Original rows: %d  ->  Unique SIDs: %d  (%.1fx compression)",
                 total_original, len(self.final_df),
                 total_original / max(len(self.final_df), 1))

        text_lengths = self.final_df["text_data"].str.len()
        log.info("text_data length -- mean: %.0f  max: %d  min: %d",
                 text_lengths.mean(), text_lengths.max(), text_lengths.min())

        log.info("num_titles stats:\n%s", self.final_df["num_titles"].describe().to_string())

    def save(self, output_path: str = OUTPUT_FILE) -> None:
        """Save the processed DataFrame to CSV (required columns only)."""

        if self.final_df is None:
            log.warning("Call process() first.")
            return

        cols = ["SID", "S_Year", "OSP_Name", "Field_L0", "text_data", "num_titles"]
        self.final_df[cols].to_csv(output_path, index=False, encoding="utf-8")

        import os
        size_mb = os.path.getsize(output_path) / (1024 * 1024)
        log.info("Saved -> %s  (%.2f MB)", output_path, size_mb)


def main():
    processor = SyllabusDataProcessor(INPUT_FILE)

    try:
        processor.process(chunksize=CHUNK_SIZE)
        processor.print_summary()
        processor.save(OUTPUT_FILE)
        log.info("=== Processing complete ===")

    except Exception as exc:
        log.error("Processing failed: %s", exc)
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
