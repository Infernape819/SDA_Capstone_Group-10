"""
01_compute_tau_by_field.py
──────────────────────────
Standard method from Biasi & Ma (2022):

For each of the 7 social-science fields, compute the distribution of
citation lags (citing_year − cited_year) across all citations made by
papers in that field. Then report:
  • τ'  = 5th  percentile  → "new knowledge" window parameter
  • τ   = 90th percentile  → "old knowledge" window parameter

Data sources (all under D:/CapstoneData/SciSciNet/ss/ss/):
  sciscinet_papers.csv            paperid, year (for SS papers)
  sciscinet_paperfields_L0L1.csv  paperid, display_name, level
  sciscinet_paperrefs.csv         citing_paperid, cited_paperid
  cited_papers/papers.csv         paperid, year (for cited papers)
  paper_id_ss.csv                 list of SS paper IDs

Output saved to D:/CapstoneData/robustness_check/tau_by_field_standard.csv
"""

import logging
import os
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

# ── paths ──────────────────────────────────────────────────────────────────────
SS_DIR      = Path(r"D:/CapstoneData/SciSciNet/ss/ss")
OUT_DIR     = Path(r"D:/CapstoneData/robustness_check")
INTER_DIR   = OUT_DIR / "intermediate"
OUT_DIR.mkdir(parents=True, exist_ok=True)
INTER_DIR.mkdir(parents=True, exist_ok=True)

PAPER_ID_SS     = SS_DIR / "paper_id_ss.csv"
PAPERS_CSV      = SS_DIR / "sciscinet_papers.csv"
FIELDS_CSV      = SS_DIR / "sciscinet_paperfields_L0L1.csv"
PAPERREFS_CSV   = SS_DIR / "sciscinet_paperrefs.csv"
CITED_PAPERS    = SS_DIR / "cited_papers" / "papers.csv"

# The 7 social-science fields (display_name at level 0, lowercase for matching)
SS_FIELDS = {
    "economics", "political science", "psychology",
    "sociology", "geography", "history", "philosophy",
}

# Citation-lag bounds: only keep lags in (0, MAX_LAG]
# Negative / zero lags are data errors; very large lags are likely errors too.
MIN_LAG = 1
MAX_LAG = 80

REFS_CHUNKSIZE   = 500_000
PAPERS_CHUNKSIZE = 200_000

# ── logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.FileHandler(OUT_DIR / "01_tau_standard.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)


# ── helpers ────────────────────────────────────────────────────────────────────

def load_ss_paper_ids() -> set[str]:
    log.info("Loading SS paper IDs …")
    df = pd.read_csv(PAPER_ID_SS, dtype=str)
    ids = set(df.iloc[:, 0].dropna())
    log.info("  %d SS paper IDs loaded.", len(ids))
    return ids


def build_year_map(csv_path: Path, id_filter: set[str] | None = None,
                   chunksize: int = PAPERS_CHUNKSIZE,
                   label: str = "") -> dict[str, int]:
    """
    Stream a papers CSV and return {paperid: year}.
    Result is cached as parquet in INTER_DIR so reruns skip the CSV scan.
    """
    tag = label or csv_path.stem
    cache_path = INTER_DIR / f"yearmap_{tag.replace(' ', '_')}.parquet"

    if cache_path.exists():
        log.info("Loading year map from cache: %s", cache_path.name)
        df = pd.read_parquet(cache_path)
        return dict(zip(df["paperid"], df["year"]))

    log.info("Building year map from %s …", tag)
    frames = []
    for chunk in pd.read_csv(csv_path, usecols=["paperid", "year"],
                             dtype=str, chunksize=chunksize):
        chunk = chunk.dropna(subset=["paperid", "year"])
        if id_filter is not None:
            chunk = chunk[chunk["paperid"].isin(id_filter)]
        chunk = chunk[pd.to_numeric(chunk["year"], errors="coerce").notna()].copy()
        chunk["year"] = chunk["year"].astype(int)
        frames.append(chunk)
    if not frames:
        log.warning("  No valid rows found in %s", tag)
        return {}
    result_df = pd.concat(frames, ignore_index=True).drop_duplicates("paperid")
    result_df.to_parquet(cache_path, index=False)
    log.info("  %d year entries loaded and cached → %s", len(result_df), cache_path.name)
    return dict(zip(result_df["paperid"], result_df["year"]))


def build_field_map(ss_ids: set[str]) -> dict[str, str]:
    """Return {paperid: field_display_name} for SS papers in the 7 SS fields."""
    log.info("Building field map from %s …", FIELDS_CSV.name)
    field_map: dict[str, str] = {}
    for chunk in pd.read_csv(FIELDS_CSV, dtype=str, chunksize=PAPERS_CHUNKSIZE):
        chunk = chunk.dropna(subset=["paperid", "display_name", "level"])
        chunk = chunk[
            (chunk["level"] == "0") &
            (chunk["display_name"].str.lower().isin(SS_FIELDS)) &
            (chunk["paperid"].isin(ss_ids))
        ]
        # A paper might have multiple L0 fields; keep the first encountered
        for pid, fname in zip(chunk["paperid"], chunk["display_name"].str.lower()):
            if pid not in field_map:
                field_map[pid] = fname
    log.info("  %d SS papers with a valid social-science field.", len(field_map))
    return field_map


def stream_lags(citing_year: dict[str, int],
                citing_field: dict[str, str],
                cited_year: dict[str, int]) -> dict[str, list[int]]:
    """Stream paperrefs and accumulate citation lags per field."""
    log.info("Streaming citation pairs from %s …", PAPERREFS_CSV.name)
    lags_by_field: dict[str, list[int]] = defaultdict(list)
    total_rows = 0
    kept_rows  = 0

    for i, chunk in enumerate(pd.read_csv(PAPERREFS_CSV, dtype=str,
                                           chunksize=REFS_CHUNKSIZE)):
        total_rows += len(chunk)
        # keep only rows where citing paper is a SS social-science paper
        chunk = chunk[chunk["citing_paperid"].isin(citing_field)]
        if chunk.empty:
            if (i + 1) % 10 == 0:
                log.info("  … chunk %d processed (%d total rows)", i + 1, total_rows)
            continue

        chunk = chunk.dropna(subset=["citing_paperid", "cited_paperid"])
        chunk["citing_year"] = chunk["citing_paperid"].map(citing_year)
        chunk["cited_year"]  = chunk["cited_paperid"].map(cited_year)
        chunk["field"]       = chunk["citing_paperid"].map(citing_field)

        chunk = chunk.dropna(subset=["citing_year", "cited_year"])
        chunk["lag"] = chunk["citing_year"].astype(int) - chunk["cited_year"].astype(int)
        chunk = chunk[(chunk["lag"] >= MIN_LAG) & (chunk["lag"] <= MAX_LAG)]

        kept_rows += len(chunk)
        for field, grp in chunk.groupby("field"):
            lags_by_field[field].extend(grp["lag"].tolist())

        if (i + 1) % 10 == 0:
            log.info("  … chunk %d | %d total rows | %d kept so far",
                     i + 1, total_rows, kept_rows)

    log.info("Done streaming. Total rows: %d, kept: %d.", total_rows, kept_rows)
    return dict(lags_by_field)


def compute_percentiles(lags_by_field: dict[str, list[int]]) -> pd.DataFrame:
    records = []
    for field in sorted(lags_by_field):
        lags = np.array(lags_by_field[field])
        records.append({
            "field":         field,
            "n_citations":   len(lags),
            "tau_prime_p05": round(float(np.percentile(lags, 5)),  2),
            "tau_p50":       round(float(np.percentile(lags, 50)), 2),
            "tau_p90":       round(float(np.percentile(lags, 90)), 2),
            "tau_p95":       round(float(np.percentile(lags, 95)), 2),
            "lag_mean":      round(float(np.mean(lags)),           2),
            "lag_median":    round(float(np.median(lags)),         2),
        })
    return pd.DataFrame(records)


# ── main ───────────────────────────────────────────────────────────────────────

def main() -> None:
    log.info("=" * 60)
    log.info("Script 01 — Standard τ by Field")
    log.info("=" * 60)

    # ── Step 1: SS paper IDs ──────────────────────────────────────────────────
    ss_ids = load_ss_paper_ids()

    # ── Step 2: Year map for SS papers (citing papers) ────────────────────────
    citing_year = build_year_map(PAPERS_CSV, id_filter=ss_ids, label="SS papers")

    # ── Step 3: Field map (only SS papers in the 7 social-science fields) ─────
    citing_field = build_field_map(ss_ids)

    # Intersect: we need both year and field for a citing paper
    citing_valid = {pid for pid in citing_field if pid in citing_year}
    log.info("Citing papers with both year and field: %d", len(citing_valid))

    # ── Step 4: Year map for cited papers ─────────────────────────────────────
    # cited_papers/papers.csv contains the papers referenced by SS papers.
    # Also fold in SS papers themselves (SS papers can cite each other).
    cited_year = build_year_map(CITED_PAPERS, label="cited papers")
    # merge SS paper years (citing papers that are also cited by others)
    cited_year.update(citing_year)
    log.info("Cited-paper year lookup total entries: %d", len(cited_year))

    # ── Step 5: Stream citation pairs and accumulate lags ─────────────────────
    lags_by_field = stream_lags(citing_year, citing_field, cited_year)

    field_counts = {f: len(v) for f, v in lags_by_field.items()}
    log.info("Citation lag counts per field: %s", field_counts)

    # ── Step 6: Compute and save percentiles ──────────────────────────────────
    result = compute_percentiles(lags_by_field)
    log.info("\n%s", result.to_string(index=False))

    out_path = OUT_DIR / "tau_by_field_standard.csv"
    result.to_csv(out_path, index=False)
    log.info("Saved → %s", out_path)

    # Also save raw lags for downstream analysis
    for field, lags in lags_by_field.items():
        np.save(INTER_DIR / f"lags_standard_{field.replace(' ', '_')}.npy",
                np.array(lags, dtype=np.int16))
    log.info("Raw lag arrays saved to %s", INTER_DIR)

    log.info("Script 01 complete.")


if __name__ == "__main__":
    main()
