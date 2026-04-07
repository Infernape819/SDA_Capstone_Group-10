"""
01_build_syllabus_corpus.py

Stage 1: Build the enriched syllabus text corpus.

For each social-science syllabus taught in 2015-2018:
  1. Attach direct syllabus text from syllabus_doc_10pct.json (if available)
  2. Attach titles of cited papers from mag.csv (via syllabus_mag.csv)
  3. Attach abstracts from SciSciNet papers matched by DOI
  4. Filter to syllabi whose combined text contains at least one AI keyword
  5. Save to D:/CapstoneData/OSP/processed/syllabus_combined_text.parquet

Output columns: SID, institution_id, S_Year, FName_L0, combined_text
"""

import os
import json
import re
import logging
import multiprocessing
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

N_WORKERS = max(1, os.cpu_count() - 1)   # leave 1 core for the OS

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Paths ──────────────────────────────────────────────────────────────────────
OSP_DIR       = Path("D:/CapstoneData/OSP/original")
SS_DIR        = Path("D:/CapstoneData/SciSciNet/ss_cleaned/organized_by_year_l0")
KEYWORD_FILE  = Path("C:/Users/Lenovo/Desktop/Capstone/ai_concepts_display_names_lowercase.txt")
OUTPUT_FILE   = Path("D:/CapstoneData/OSP/processed/syllabus_combined_text.parquet")

CROSSWALK_FILE  = OSP_DIR / "field_crosswalk" / "OSP_CIP_MAG_Field_Index.xlsx"
SYLLABUS_CSV    = OSP_DIR / "syllabus .csv"
DOC_JSON        = OSP_DIR / "syllabus_doc_10pct.json"
DOC_PARQUET     = Path("D:/CapstoneData/OSP/processed/syllabus_doc_text.parquet")
SYL_MAG_CSV     = OSP_DIR / "syllabus_mag .csv"
MAG_CSV         = OSP_DIR / "mag.csv"

SS_SOCIAL_FIELDS = [
    "Economics", "Political_science", "Psychology",
    "Sociology", "Geography", "History", "Philosophy",
]
# Mapping from crosswalk FName_L0 (lowercase with spaces) → SciSciNet file prefix (title-case with underscores)
SS_FIELD_MAP = {
    "economics":         "Economics",
    "political science": "Political_science",
    "psychology":        "Psychology",
    "sociology":         "Sociology",
    "geography":         "Geography",
    "history":           "History",
    "philosophy":        "Philosophy",
}

SYLLABUS_YEARS = range(2015, 2019)   # 2015, 2016, 2017, 2018


# ── n-gram keyword helpers ─────────────────────────────────────────────────────

def load_keywords(path: Path):
    """Return list of AI keywords and a dict grouped by word count."""
    with open(path, encoding="utf-8") as f:
        keywords = [line.strip().lower() for line in f if line.strip()]
    by_len = defaultdict(set)
    for kw in keywords:
        by_len[len(kw.split())].add(kw)
    max_n = max(by_len.keys())
    return keywords, by_len, max_n


def has_ai_keyword(text: str, by_len: dict, max_n: int) -> bool:
    """Return True if text contains at least one AI keyword (n-gram match)."""
    if not text:
        return False
    tokens = text.lower().split()
    for n in range(1, min(max_n, len(tokens)) + 1):
        kw_set = by_len.get(n)
        if not kw_set:
            continue
        for i in range(len(tokens) - n + 1):
            if " ".join(tokens[i : i + n]) in kw_set:
                return True
    return False


# ── Multiprocessing helpers for n-gram filter ─────────────────────────────────

# Module-level globals set by the pool initializer in each worker process.
_FILTER_BY_LEN: dict = {}
_FILTER_MAX_N: int = 1


def _filter_worker_init(by_len: dict, max_n: int) -> None:
    global _FILTER_BY_LEN, _FILTER_MAX_N
    _FILTER_BY_LEN = by_len
    _FILTER_MAX_N  = max_n


def _filter_one_text(text: str) -> bool:
    return has_ai_keyword(text, _FILTER_BY_LEN, _FILTER_MAX_N)


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    if OUTPUT_FILE.exists():
        log.info("Output already exists at %s — skipping.", OUTPUT_FILE)
        return

    # ── 1. Load crosswalk ──────────────────────────────────────────────────────
    log.info("Loading field crosswalk …")
    cw = pd.read_excel(CROSSWALK_FILE, usecols=["OSP_Name", "FName_L0"])
    cw["FName_L0_lower"] = cw["FName_L0"].str.lower().str.strip()
    # Keep only social-science mappings
    ss_lower = set(SS_FIELD_MAP.keys())
    cw_ss = cw[cw["FName_L0_lower"].isin(ss_lower)].copy()
    osp_to_l0 = dict(zip(cw_ss["OSP_Name"].str.strip(), cw_ss["FName_L0_lower"]))
    log.info("  %d OSP_Name entries map to social-science fields.", len(osp_to_l0))

    # ── 2. Filter syllabus metadata ────────────────────────────────────────────
    log.info("Loading syllabus metadata …")
    syl = pd.read_csv(SYLLABUS_CSV, usecols=["SID", "institution_id", "S_Year", "OSP_Name"],
                      dtype={"SID": str, "institution_id": str})
    syl["S_Year"] = pd.to_numeric(syl["S_Year"], errors="coerce")
    syl = syl[syl["S_Year"].isin(SYLLABUS_YEARS)].copy()
    syl["OSP_Name"] = syl["OSP_Name"].str.strip()
    syl["FName_L0"] = syl["OSP_Name"].map(osp_to_l0)
    syl = syl[syl["FName_L0"].notna()].copy()
    syl["S_Year"] = syl["S_Year"].astype(int)
    log.info("  %d syllabi in scope (social science, 2015-2018).", len(syl))
    target_sids = set(syl["SID"].astype(str))

    # ── 3. Load direct text from Parquet cache (fallback: scan raw JSON) ──────
    direct_text: dict[str, str] = {}
    if DOC_PARQUET.exists():
        log.info("Loading direct syllabus text from Parquet cache: %s …", DOC_PARQUET.name)
        doc_df = pd.read_parquet(DOC_PARQUET, columns=["SID", "text"])
        doc_df = doc_df[doc_df["SID"].isin(target_sids)]
        direct_text = dict(zip(doc_df["SID"], doc_df["text"].fillna("")))
        log.info("  Direct text available for %d / %d syllabi.", len(direct_text), len(target_sids))
    else:
        log.warning(
            "Parquet cache not found (%s). Falling back to slow JSON scan of %s. "
            "Run 00_osp_preprocessing/convert_json_to_parquet.py once to speed this up.",
            DOC_PARQUET, DOC_JSON.name,
        )
        with open(DOC_JSON, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                sid = str(obj.get("SID", ""))
                if sid in target_sids:
                    direct_text[sid] = obj.get("text", "") or ""
        log.info("  Direct text available for %d / %d syllabi.", len(direct_text), len(target_sids))

    # ── 4. Load syllabus → cited-paper links ───────────────────────────────────
    log.info("Loading syllabus-MAG citation links …")
    syl_mag = pd.read_csv(SYL_MAG_CSV, dtype={"SID": str, "PID": str})
    syl_mag = syl_mag[syl_mag["SID"].isin(target_sids)]
    log.info("  %d citation links for target syllabi.", len(syl_mag))

    # ── 5. Load MAG paper titles + DOIs ───────────────────────────────────────
    log.info("Loading MAG paper metadata …")
    mag = pd.read_csv(MAG_CSV, usecols=["PID", "title", "doi"], dtype={"PID": str})
    mag["doi_norm"] = mag["doi"].fillna("").str.lower().str.strip()
    pid_to_title = dict(zip(mag["PID"], mag["title"].fillna("")))
    pid_to_doi   = dict(zip(mag["PID"], mag["doi_norm"]))
    log.info("  Loaded %d MAG papers.", len(mag))

    # ── 6. Build SciSciNet DOI → abstract index  (parallel file reads) ────────
    log.info("Building SciSciNet DOI → abstract index (parallel, %d workers) …", N_WORKERS)

    all_csv_files = [
        SS_DIR / str(yr) / f"{yr}_{field}.csv"
        for yr in range(2000, 2020)
        for field in SS_SOCIAL_FIELDS
        if (SS_DIR / str(yr) / f"{yr}_{field}.csv").exists()
    ]
    log.info("  %d SciSciNet CSV files to scan.", len(all_csv_files))

    def _load_doi_abstract(csv_path: Path) -> dict:
        result: dict[str, str] = {}
        try:
            for chunk in pd.read_csv(
                csv_path,
                usecols=["doi", "abstract_nlp"],
                dtype=str,
                chunksize=50_000,
            ):
                chunk["doi_norm"] = (
                    chunk["doi"].fillna("")
                    .str.replace(r"^https?://doi\.org/", "", regex=True)
                    .str.lower()
                    .str.strip()
                )
                for doi_n, ab in zip(chunk["doi_norm"], chunk["abstract_nlp"].fillna("")):
                    if doi_n and doi_n not in result:
                        result[doi_n] = ab
        except Exception as exc:
            pass   # missing/corrupt file — skip silently
        return result

    doi_to_abstract: dict[str, str] = {}
    # ThreadPoolExecutor is ideal here: reading CSV is I/O-bound, not CPU-bound.
    with ThreadPoolExecutor(max_workers=N_WORKERS) as pool:
        futures = {pool.submit(_load_doi_abstract, p): p for p in all_csv_files}
        done = 0
        for fut in as_completed(futures):
            doi_to_abstract.update(fut.result())
            done += 1
            if done % 20 == 0:
                log.info("  … %d / %d files done (%d DOI entries)", done, len(all_csv_files), len(doi_to_abstract))
    log.info("  SciSciNet DOI index built: %d entries.", len(doi_to_abstract))

    # ── 7. Assemble combined text per syllabus ─────────────────────────────────
    log.info("Assembling combined text per syllabus …")
    sid_to_pids: dict[str, list[str]] = defaultdict(list)
    for row in syl_mag.itertuples(index=False):
        sid_to_pids[str(row.SID)].append(str(row.PID))

    records = []
    matched_abstract = 0
    for row in syl.itertuples(index=False):
        sid = str(row.SID)
        parts = []

        # direct text
        dt = direct_text.get(sid, "")
        if dt:
            parts.append(dt)

        # reference titles + abstracts
        for pid in sid_to_pids.get(sid, []):
            title = pid_to_title.get(pid, "")
            if title:
                parts.append(title)
            doi_n = pid_to_doi.get(pid, "")
            if doi_n:
                ab = doi_to_abstract.get(doi_n, "")
                if ab:
                    parts.append(ab)
                    matched_abstract += 1

        combined = " ".join(parts).strip()
        records.append({
            "SID":            sid,
            "institution_id": str(row.institution_id),
            "S_Year":         int(row.S_Year),
            "FName_L0":       row.FName_L0,
            "combined_text":  combined,
        })

    df = pd.DataFrame(records)
    log.info("  %d total syllabi assembled; %d abstract matches from SciSciNet.",
             len(df), matched_abstract)

    # ── 8. Filter: keep only syllabi with at least one AI keyword (parallel) ───
    log.info("Loading AI keyword list …")
    _, by_len, max_n = load_keywords(KEYWORD_FILE)

    log.info("Filtering %d syllabi by AI keyword presence (n-gram up to %d, %d workers) …",
             len(df), max_n, N_WORKERS)

    # Store by_len/max_n as module-level globals so each worker can access them
    # without re-serialising the dict on every call.
    global _FILTER_BY_LEN, _FILTER_MAX_N
    _FILTER_BY_LEN = by_len
    _FILTER_MAX_N  = max_n

    texts = df["combined_text"].tolist()
    chunksize = max(1, len(texts) // (N_WORKERS * 4))
    with multiprocessing.Pool(N_WORKERS, initializer=_filter_worker_init,
                              initargs=(by_len, max_n)) as pool:
        mask = pool.map(_filter_one_text, texts, chunksize=chunksize)

    ai_mask = mask
    df_ai = df[ai_mask].reset_index(drop=True)
    log.info("  %d syllabi retained after AI keyword filter (dropped %d).",
             len(df_ai), len(df) - len(df_ai))

    # ── 9. Save ────────────────────────────────────────────────────────────────
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    df_ai.to_parquet(OUTPUT_FILE, index=False)
    log.info("Saved → %s  (%d rows)", OUTPUT_FILE, len(df_ai))
    log.info("Field distribution:\n%s", df_ai["FName_L0"].value_counts().to_string())
    log.info("Year distribution:\n%s", df_ai["S_Year"].value_counts().sort_index().to_string())


if __name__ == "__main__":
    main()
