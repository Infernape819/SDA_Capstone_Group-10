"""
02_compute_tau_ai_filtered.py
──────────────────────────────
AI-vocabulary-filtered τ method:

Same as Script 01, but only counts a citation toward the lag distribution
if the CITED paper's title (and optionally abstract) contains at least one
term from the AI keyword vocabulary.

Rationale: We are studying the gap between education and frontier AI
knowledge.  The citation-lag distribution that determines τ should reflect
how social-science researchers actually reference AI-related work — not
all publications indiscriminately.

Data sources (same as Script 01, plus):
  sciscinet_papertitle.csv           paperid TAB title    (tab-separated)
  sciscinet_paperabstract_ss.csv     paperid TAB abstract (tab-separated, 12 GB)

  The abstract file only covers SS papers.  For cited papers not in the SS
  set we fall back to title-only matching (controlled by USE_ABSTRACTS flag).

AI keyword list:
  C:/Users/Lenovo/Desktop/Capstone/ai_concepts_display_names_lowercase.txt

Output saved to D:/CapstoneData/robustness_check/tau_by_field_ai_filtered.csv
"""

import logging
import re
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
TITLE_CSV       = SS_DIR / "sciscinet_papertitle.csv"
ABSTRACT_CSV    = SS_DIR / "sciscinet_paperabstract_ss.csv"

KEYWORD_FILE = Path(r"C:/Users/Lenovo/Desktop/Capstone/ai_concepts_display_names_lowercase.txt")

# ── configuration ──────────────────────────────────────────────────────────────
# Set True to also scan the 12 GB abstract file.
# Title-only is much faster; set False for a quick first pass.
USE_ABSTRACTS: bool = True

SS_FIELDS = {
    "economics", "political science", "psychology",
    "sociology", "geography", "history", "philosophy",
}

MIN_LAG = 1
MAX_LAG = 80

REFS_CHUNKSIZE   = 500_000
PAPERS_CHUNKSIZE = 200_000
TEXT_CHUNKSIZE   = 200_000

# ── logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.FileHandler(OUT_DIR / "02_tau_ai_filtered.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)


# ── keyword matching ───────────────────────────────────────────────────────────

def load_keywords(path: Path) -> tuple[set[str], dict[int, set[str]]]:
    """
    Return (all_keywords_set, keywords_by_ngram_length).
    Single-word keywords go to length 1, "natural language processing" → length 3, etc.
    """
    with open(path, encoding="utf-8") as f:
        keywords = [line.strip().lower() for line in f if line.strip()]
    by_len: dict[int, set[str]] = defaultdict(set)
    for kw in keywords:
        by_len[len(kw.split())].add(kw)
    log.info("Loaded %d AI keywords (max n-gram length: %d).",
             len(keywords), max(by_len))
    return set(keywords), dict(by_len)


_TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def has_ai_keyword(text: str, kw_by_len: dict[int, set[str]]) -> bool:
    """Return True if `text` contains at least one AI keyword (n-gram matching)."""
    if not text or not isinstance(text, str):
        return False
    tokens = _tokenize(text)
    if not tokens:
        return False
    max_n = max(kw_by_len)
    for n, kw_set in kw_by_len.items():
        if n == 1:
            if kw_set.intersection(tokens):
                return True
        else:
            for i in range(len(tokens) - n + 1):
                if " ".join(tokens[i : i + n]) in kw_set:
                    return True
    return False


def build_ai_match_set_from_file(csv_path: Path,
                                  text_col: str,
                                  kw_by_len: dict[int, set[str]],
                                  id_filter: set[str] | None = None,
                                  label: str = "") -> set[str]:
    """
    Stream a tab-separated file with (paperid, <text_col>) and return
    the set of paper IDs whose text contains at least one AI keyword.
    If id_filter is given, only process those IDs.
    """
    log.info("Scanning %s for AI keywords …", label or csv_path.name)
    ai_ids: set[str] = set()
    total = 0
    for i, chunk in enumerate(
        pd.read_csv(csv_path, sep="\t", usecols=["paperid", text_col],
                    dtype=str, chunksize=TEXT_CHUNKSIZE,
                    on_bad_lines="skip", encoding="utf-8", encoding_errors="replace",
                    engine="python")
    ):
        total += len(chunk)
        if id_filter is not None:
            chunk = chunk[chunk["paperid"].isin(id_filter)].copy()
        else:
            chunk = chunk.copy()
        if chunk.empty:
            continue
        chunk[text_col] = chunk[text_col].fillna("")
        matches = chunk[chunk[text_col].apply(
            lambda t: has_ai_keyword(t, kw_by_len)
        )]
        ai_ids.update(matches["paperid"].tolist())
        if (i + 1) % 20 == 0:
            log.info("  … %s chunk %d | total scanned %d | AI matches so far %d",
                     label, i + 1, total, len(ai_ids))
    log.info("  Done. Scanned %d rows, AI-matching IDs: %d", total, len(ai_ids))
    return ai_ids


# ── reuse helpers from Script 01 (copied to keep scripts self-contained) ───────

def load_ss_paper_ids() -> set[str]:
    log.info("Loading SS paper IDs …")
    df = pd.read_csv(PAPER_ID_SS, dtype=str)
    ids = set(df.iloc[:, 0].dropna())
    log.info("  %d SS paper IDs.", len(ids))
    return ids


def build_year_map(csv_path: Path,
                   id_filter: set[str] | None = None,
                   chunksize: int = PAPERS_CHUNKSIZE,
                   label: str = "") -> dict[str, int]:
    """
    Build {paperid: year} from a papers CSV.
    Caches to parquet in INTER_DIR; second run loads in seconds.
    """
    tag = label or csv_path.stem
    cache_path = INTER_DIR / f"yearmap_{tag.replace(' ', '_')}.parquet"

    if cache_path.exists():
        log.info("Loading year map from cache: %s", cache_path.name)
        df = pd.read_parquet(cache_path)
        return dict(zip(df["paperid"], df["year"]))

    log.info("Building year map: %s …", tag)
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
    log.info("  %d year entries and cached → %s", len(result_df), cache_path.name)
    return dict(zip(result_df["paperid"], result_df["year"]))


def build_field_map(ss_ids: set[str]) -> dict[str, str]:
    log.info("Building field map …")
    field_map: dict[str, str] = {}
    for chunk in pd.read_csv(FIELDS_CSV, dtype=str, chunksize=PAPERS_CHUNKSIZE):
        chunk = chunk.dropna(subset=["paperid", "display_name", "level"])
        chunk = chunk[
            (chunk["level"] == "0") &
            (chunk["display_name"].str.lower().isin(SS_FIELDS)) &
            (chunk["paperid"].isin(ss_ids))
        ]
        for pid, fname in zip(chunk["paperid"], chunk["display_name"].str.lower()):
            if pid not in field_map:
                field_map[pid] = fname
    log.info("  %d SS papers with a valid social-science field.", len(field_map))
    return field_map


def stream_lags_filtered(citing_year: dict[str, int],
                          citing_field: dict[str, str],
                          cited_year: dict[str, int],
                          ai_cited_ids: set[str]) -> dict[str, list[int]]:
    """Same as Script 01 stream_lags(), but requires cited_paperid ∈ ai_cited_ids."""
    log.info("Streaming citation pairs (AI-filtered) …")
    lags_by_field: dict[str, list[int]] = defaultdict(list)
    total_rows = kept_rows = 0

    for i, chunk in enumerate(pd.read_csv(PAPERREFS_CSV, dtype=str,
                                           chunksize=REFS_CHUNKSIZE)):
        total_rows += len(chunk)
        # filter 1: citing paper must be a SS social-science paper
        chunk = chunk[chunk["citing_paperid"].isin(citing_field)]
        if chunk.empty:
            if (i + 1) % 10 == 0:
                log.info("  … chunk %d | %d total rows", i + 1, total_rows)
            continue
        # filter 2: cited paper must be AI-related
        chunk = chunk[chunk["cited_paperid"].isin(ai_cited_ids)]
        if chunk.empty:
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
            log.info("  … chunk %d | %d total rows | %d AI-filtered lags kept",
                     i + 1, total_rows, kept_rows)

    log.info("Done. Total rows: %d, AI-filtered lags kept: %d.", total_rows, kept_rows)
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
    log.info("Script 02 — AI-Filtered τ by Field  (USE_ABSTRACTS=%s)", USE_ABSTRACTS)
    log.info("=" * 60)

    # ── Step 1: Load AI keywords ───────────────────────────────────────────────
    _, kw_by_len = load_keywords(KEYWORD_FILE)

    # ── Step 2: SS paper IDs, years, fields ───────────────────────────────────
    ss_ids        = load_ss_paper_ids()
    citing_year   = build_year_map(PAPERS_CSV, id_filter=ss_ids, label="SS papers")
    citing_field  = build_field_map(ss_ids)
    citing_valid  = {pid for pid in citing_field if pid in citing_year}
    log.info("Citing papers with both year and field: %d", len(citing_valid))

    # ── Step 3: Cited paper year lookup ───────────────────────────────────────
    cited_year = build_year_map(CITED_PAPERS, label="cited papers")
    cited_year.update(citing_year)
    log.info("Cited-paper year lookup: %d entries.", len(cited_year))

    # ── Step 4: Identify all cited paper IDs ──────────────────────────────────
    # (needed to restrict the expensive text scans)
    log.info("Collecting all cited paper IDs from refs file …")
    cited_ids_cache = INTER_DIR / "all_cited_ids.npy"
    if cited_ids_cache.exists():
        log.info("  Loading cached cited IDs from %s", cited_ids_cache)
        all_cited_ids: set[str] = set(np.load(cited_ids_cache, allow_pickle=True).tolist())
    else:
        all_cited_ids = set()
        for chunk in pd.read_csv(PAPERREFS_CSV, dtype=str,
                                  chunksize=REFS_CHUNKSIZE,
                                  usecols=["citing_paperid", "cited_paperid"]):
            # only care about citations from SS social-science papers
            chunk = chunk[chunk["citing_paperid"].isin(citing_field)]
            all_cited_ids.update(chunk["cited_paperid"].dropna().tolist())
        np.save(cited_ids_cache, np.array(list(all_cited_ids), dtype=object))
    log.info("  Distinct cited paper IDs (from SS papers): %d", len(all_cited_ids))

    # ── Step 5: Scan titles for AI keywords ───────────────────────────────────
    title_match_cache = INTER_DIR / "ai_title_ids.npy"
    if title_match_cache.exists():
        log.info("Loading cached AI-title IDs …")
        ai_ids: set[str] = set(np.load(title_match_cache, allow_pickle=True).tolist())
    else:
        ai_ids = build_ai_match_set_from_file(
            TITLE_CSV, "title", kw_by_len,
            id_filter=all_cited_ids, label="titles"
        )
        np.save(title_match_cache, np.array(list(ai_ids), dtype=object))
    log.info("Cited papers with AI title: %d", len(ai_ids))

    # ── Step 6 (optional): Scan abstracts for AI keywords ─────────────────────
    if USE_ABSTRACTS:
        abstract_match_cache = INTER_DIR / "ai_abstract_ids.npy"
        if abstract_match_cache.exists():
            log.info("Loading cached AI-abstract IDs …")
            ai_abs: set[str] = set(
                np.load(abstract_match_cache, allow_pickle=True).tolist()
            )
        else:
            # The abstract file covers SS papers; many cited papers will not be
            # in it, but those that are get a second chance to match.
            remaining = all_cited_ids - ai_ids   # only scan not-yet-matched
            ai_abs = build_ai_match_set_from_file(
                ABSTRACT_CSV, "abstract", kw_by_len,
                id_filter=remaining if len(remaining) < len(all_cited_ids) * 0.9
                          else None,   # if nearly all remain, don't filter (faster)
                label="abstracts"
            )
            np.save(abstract_match_cache, np.array(list(ai_abs), dtype=object))
        log.info("Additional papers matched via abstract: %d", len(ai_abs - ai_ids))
        ai_ids = ai_ids | ai_abs

    log.info("Total AI-matching cited papers (title+abstract): %d", len(ai_ids))

    # ── Step 7: Stream refs, filter to AI cited papers, accumulate lags ───────
    lags_by_field = stream_lags_filtered(
        citing_year, citing_field, cited_year, ai_ids
    )

    field_counts = {f: len(v) for f, v in lags_by_field.items()}
    log.info("AI-filtered lag counts per field: %s", field_counts)

    # ── Step 8: Compute and save percentiles ──────────────────────────────────
    result = compute_percentiles(lags_by_field)
    log.info("\n%s", result.to_string(index=False))

    out_path = OUT_DIR / "tau_by_field_ai_filtered.csv"
    result.to_csv(out_path, index=False)
    log.info("Saved → %s", out_path)

    # Save raw lags
    for field, lags in lags_by_field.items():
        np.save(INTER_DIR / f"lags_ai_{field.replace(' ', '_')}.npy",
                np.array(lags, dtype=np.int16))
    log.info("Raw lag arrays saved to %s", INTER_DIR)

    log.info("Script 02 complete.")


if __name__ == "__main__":
    main()
