"""
04_compute_gap.py

Stage 4: Compute the Education-Innovation Gap for each target syllabus.

For each syllabus year t in {2015, 2016, 2017, 2018}:
  - Old knowledge window : papers from years [t-15, t-14, t-13]  (τ=14, ±1 year)
  - New knowledge window : papers from years [t-2,  t-1,  t  ]   (τ'=1, ±1 year)

  For each document d, TFBIDF is computed as:
      V_d = normalize( TF_dw * BIDF_{t(d), w} )

  Cosine similarity is computed via batch matrix multiplication.
  Gap_d = 100 * mean_sim(d, old_papers) / mean_sim(d, new_papers)

Output: D:/CapstoneData/OSP/processed/gap_results.csv
Columns: SID, institution_id, S_Year, FName_L0, S_old, S_new, Gap
"""

import json
import logging
import os
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

N_WORKERS = max(1, os.cpu_count() - 1)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)
warnings.filterwarnings("ignore", category=RuntimeWarning)

# ── Paths ──────────────────────────────────────────────────────────────────────
OSP_PROCESSED = Path("D:/CapstoneData/OSP/processed")
SS_PROCESSED  = Path("D:/CapstoneData/SciSciNet/processed")
KEYWORD_FILE  = Path("C:/Users/Lenovo/Desktop/Capstone/ai_concepts_display_names_lowercase.txt")
OUTPUT_FILE   = OSP_PROCESSED / "gap_results.csv"

SYLLABUS_PARQUET = OSP_PROCESSED / "syllabus_combined_text.parquet"
KEYWORDS_INDEX   = SS_PROCESSED  / "keywords_index.json"

SYLLABUS_YEARS = [2015, 2016, 2017, 2018]
TAU_OLD = 14    # old knowledge centred at t-14  → window [t-15, t-13]
TAU_NEW = 1     # new knowledge centred at t-1   → window [t-2,  t  ]

# Maximum rows processed at once when building similarity matrices.
# Lower this if you hit memory errors.
CHUNK_ROWS = 500


# ── Helpers ────────────────────────────────────────────────────────────────────

def load_kw_index() -> dict:
    with open(KEYWORDS_INDEX, encoding="utf-8") as f:
        return json.load(f)


def load_bidf(year: int) -> np.ndarray:
    path = SS_PROCESSED / f"bidf_{year}.npy"
    if not path.exists():
        raise FileNotFoundError(f"BIDF file missing: {path}. Run Stage 3 first.")
    return np.load(path).astype(np.float32)


def _load_one_year_matrix(yr: int, kw_index: dict) -> tuple[int, np.ndarray]:
    """Load and build TFBIDF matrix for a single year (used by thread workers)."""
    W = len(kw_index)
    tf_path = SS_PROCESSED / f"papers_tf_{yr}.parquet"
    if not tf_path.exists():
        return yr, np.zeros((0, W), dtype=np.float32)
    df = pd.read_parquet(tf_path, columns=["tf"])
    if len(df) == 0:
        return yr, np.zeros((0, W), dtype=np.float32)

    bidf = load_bidf(yr)
    mat = np.zeros((len(df), W), dtype=np.float32)
    for row_i, tf_json in enumerate(df["tf"]):
        tf_dict = json.loads(tf_json)
        for kw, tf_val in tf_dict.items():
            idx = kw_index.get(kw)
            if idx is not None:
                mat[row_i, idx] = tf_val * bidf[idx]
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    mat /= norms
    return yr, mat


def load_paper_tf_matrix(years: list[int], kw_index: dict) -> np.ndarray:
    """
    Load TF data for the given list of years in parallel (thread pool, I/O-bound)
    and return a dense TFBIDF matrix (n_papers × W), L2-normalised.
    """
    W = len(kw_index)
    # Use threads: loading parquet + building dense matrix is mostly I/O + numpy (releases GIL)
    with ThreadPoolExecutor(max_workers=min(N_WORKERS, len(years))) as ex:
        results = list(ex.map(lambda yr: _load_one_year_matrix(yr, kw_index), years))

    blocks = []
    for yr, mat in results:
        if mat.shape[0] > 0:
            blocks.append(mat)
            log.info("    loaded %d papers from year %d", mat.shape[0], yr)
    if not blocks:
        return np.zeros((0, W), dtype=np.float32)
    return np.vstack(blocks)


def build_syllabus_matrix(syl_texts: list[str], bidf: np.ndarray,
                          kw_index: dict, by_len: dict, max_n: int) -> np.ndarray:
    """
    Build L2-normalised TFBIDF matrix for a list of syllabus texts.
    Returns array of shape (n_syllabi × W).
    """
    from collections import defaultdict

    W = len(kw_index)
    mat = np.zeros((len(syl_texts), W), dtype=np.float32)

    for i, text in enumerate(syl_texts):
        if not text:
            continue
        tokens = text.lower().split()
        counts: dict[str, int] = defaultdict(int)
        for n in range(1, min(max_n, len(tokens)) + 1):
            kw_set = by_len.get(n)
            if not kw_set:
                continue
            for j in range(len(tokens) - n + 1):
                ng = " ".join(tokens[j : j + n])
                if ng in kw_set:
                    counts[ng] += 1
        total = sum(counts.values())
        if total == 0:
            continue
        for kw, cnt in counts.items():
            idx = kw_index.get(kw)
            if idx is not None:
                mat[i, idx] = (cnt / total) * bidf[idx]

    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    mat /= norms
    return mat


def mean_sim_chunked(M_syl: np.ndarray, M_papers: np.ndarray,
                     chunk_size: int = CHUNK_ROWS) -> np.ndarray:
    """
    Compute row-wise mean cosine similarity between M_syl (N×W) and M_papers (K×W)
    without forming the full N×K matrix at once.
    Returns array of shape (N,).
    """
    N = M_syl.shape[0]
    K = M_papers.shape[0]
    if K == 0:
        log.warning("  Empty paper matrix — similarity set to 0.")
        return np.zeros(N, dtype=np.float32)

    sums = np.zeros(N, dtype=np.float64)
    for start in range(0, N, chunk_size):
        end = min(start + chunk_size, N)
        sim_block = M_syl[start:end] @ M_papers.T   # (chunk × K)
        sums[start:end] = sim_block.sum(axis=1)

    return (sums / K).astype(np.float32)


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    if OUTPUT_FILE.exists():
        log.info("Output already exists at %s — skipping.", OUTPUT_FILE)
        return

    # ── Load keyword index ─────────────────────────────────────────────────────
    log.info("Loading keyword index …")
    kw_index = load_kw_index()
    W = len(kw_index)
    log.info("  %d keywords.", W)

    # Build by_len + max_n for n-gram matching
    from collections import defaultdict
    by_len: dict[int, set] = defaultdict(set)
    for kw in kw_index:
        by_len[len(kw.split())].add(kw)
    max_n = max(by_len.keys())

    # ── Load syllabi ───────────────────────────────────────────────────────────
    log.info("Loading syllabus corpus …")
    syl_df = pd.read_parquet(SYLLABUS_PARQUET)
    log.info("  %d syllabi total.", len(syl_df))

    all_results = []

    for t in SYLLABUS_YEARS:
        log.info("─── Syllabus year t=%d ───", t)

        syl_t = syl_df[syl_df["S_Year"] == t].reset_index(drop=True)
        if len(syl_t) == 0:
            log.warning("  No syllabi for year %d.", t)
            continue
        log.info("  %d syllabi for year %d.", len(syl_t), t)

        # ── Load BIDF for year t (used to weight syllabus vectors) ─────────────
        bidf_t = load_bidf(t)

        # ── Build syllabus TFBIDF matrix ───────────────────────────────────────
        log.info("  Building syllabus TFBIDF matrix …")
        M_syl = build_syllabus_matrix(
            syl_t["combined_text"].tolist(), bidf_t, kw_index, by_len, max_n
        )
        log.info("  M_syl shape: %s", M_syl.shape)

        # ── Load old & new paper matrices in parallel ──────────────────────────
        old_years = [t - TAU_OLD - 1, t - TAU_OLD, t - TAU_OLD + 1]
        new_years = [t - TAU_NEW - 1, t - TAU_NEW, t - TAU_NEW + 1]
        log.info("  Loading OLD papers %s and NEW papers %s in parallel …",
                 old_years, new_years)

        with ThreadPoolExecutor(max_workers=2) as ex:
            fut_old = ex.submit(load_paper_tf_matrix, old_years, kw_index)
            fut_new = ex.submit(load_paper_tf_matrix, new_years, kw_index)
            M_old = fut_old.result()
            M_new = fut_new.result()

        log.info("  M_old shape: %s", M_old.shape)
        log.info("  M_new shape: %s", M_new.shape)

        # ── Compute mean similarities ──────────────────────────────────────────
        log.info("  Computing S_old …")
        S_old = mean_sim_chunked(M_syl, M_old)
        log.info("  Computing S_new …")
        S_new = mean_sim_chunked(M_syl, M_new)

        # ── Compute Gap ────────────────────────────────────────────────────────
        with np.errstate(divide="ignore", invalid="ignore"):
            gap = np.where(S_new > 0, 100.0 * S_old / S_new, np.nan)

        result_t = syl_t[["SID", "institution_id", "S_Year", "FName_L0"]].copy()
        result_t["S_old"] = S_old
        result_t["S_new"] = S_new
        result_t["Gap"]   = gap
        all_results.append(result_t)

        log.info("  Gap stats (year %d): mean=%.2f  std=%.2f  NaN=%d",
                 t,
                 np.nanmean(gap),
                 np.nanstd(gap),
                 np.sum(np.isnan(gap)))

    # ── Combine and save ───────────────────────────────────────────────────────
    if not all_results:
        log.error("No results produced. Check that previous stages ran successfully.")
        return

    output_df = pd.concat(all_results, ignore_index=True)
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    output_df.to_csv(OUTPUT_FILE, index=False)
    log.info("Saved → %s  (%d rows)", OUTPUT_FILE, len(output_df))

    log.info("Overall Gap summary:\n%s",
             output_df["Gap"].describe().to_string())
    log.info("NaN Gap count: %d", output_df["Gap"].isna().sum())


if __name__ == "__main__":
    main()
