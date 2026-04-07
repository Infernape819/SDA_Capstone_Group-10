"""
02_decomposition_with_institution.py
──────────────────────────────────────
Extended variance decomposition that adds institution-level characteristics
(from institution.csv) as additional attributes alongside Year, Field, School.

New attributes introduced
  CONTROL   : 1=public, 2=private non-profit, 3=private for-profit
  research  : 1=research university, 0=other

Two decompositions are run:
  A) Original:  Year + Field + School          (same as Script 01, matched subset)
  B) Extended:  Year + Field + CONTROL + research
     (School is replaced by the two institutional dummies so the FE are
      interpretable as school-type effects rather than school-id effects)

Additionally: descriptive stats of Gap by institution type.

Inputs
  D:/CapstoneData/OSP/processed/gap_results.csv
  D:/CapstoneData/OSP/original/institution.csv

Outputs  (D:/CapstoneData/variance_decomposition/)
  institution_gap_descriptive.csv
  shapley_owen_extended.csv
  shapley_owen_original_matched.csv
  institution_report.txt
"""

import itertools
import logging
import math
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score

# ── paths ──────────────────────────────────────────────────────────────────────
GAP_CSV  = Path(r"D:/CapstoneData/OSP/processed/gap_results.csv")
INST_CSV = Path(r"D:/CapstoneData/OSP/original/institution.csv")
OUT_DIR  = Path(r"D:/CapstoneData/variance_decomposition")
OUT_DIR.mkdir(parents=True, exist_ok=True)

GAP_MAX = 200

CONTROL_LABEL = {"1.0": "Public", "2.0": "Private non-profit", "3.0": "Private for-profit"}

# ── logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.FileHandler(OUT_DIR / "decomposition_institution.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)


# ── shared helpers ─────────────────────────────────────────────────────────────

def adj_r2(r2: float, n: int, k: int) -> float:
    if k >= n - 1:
        return np.nan
    return 1 - (1 - r2) * (n - 1) / (n - k - 1)


def compute_r2_for_subset(df: pd.DataFrame, y: np.ndarray,
                           col_names: list[str]) -> float:
    if not col_names:
        return 0.0
    parts = [pd.get_dummies(df[c].astype(str), prefix=c,
                            drop_first=True, dtype=float)
             for c in col_names]
    X = pd.concat(parts, axis=1).values
    n, k = X.shape
    if k == 0:
        return 0.0
    X_int = np.column_stack([np.ones(n), X])
    model = LinearRegression(fit_intercept=False).fit(X_int, y)
    raw = r2_score(y, model.predict(X_int))
    return adj_r2(raw, n, k)


def shapley_owen(r2_map: dict, attributes: list[str]) -> dict[str, float]:
    K = len(attributes)
    partial = {}
    for j in attributes:
        others = [a for a in attributes if a != j]
        ws = 0.0
        for size in range(K):
            for T in itertools.combinations(others, size):
                w = (math.factorial(size) *
                     math.factorial(K - size - 1) /
                     math.factorial(K))
                delta = (r2_map.get(frozenset(T) | {j}, 0.0) -
                         r2_map.get(frozenset(T), 0.0))
                ws += w * delta
        partial[j] = ws
    return partial


def run_decomposition(df: pd.DataFrame, y: np.ndarray,
                       attr_col_map: dict[str, str],
                       label: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    attr_col_map: {attr_name: df_column_name}
    Returns (subset_df, partial_df)
    """
    attrs = list(attr_col_map.keys())
    cols  = list(attr_col_map.values())
    K     = len(attrs)
    log.info("--- Decomposition: %s  (attrs=%s) ---", label, attrs)

    r2_map: dict[frozenset, float] = {frozenset(): 0.0}
    subset_rows = []

    for size in range(1, K + 1):
        for combo in itertools.combinations(range(K), size):
            attr_sub = [attrs[i] for i in combo]
            col_sub  = [cols[i]  for i in combo]
            key      = frozenset(attr_sub)
            val      = compute_r2_for_subset(df, y, col_sub)
            r2_map[key] = val
            log.info("  subset %-35s  adj_R2=%.4f", str(attr_sub), val)
            subset_rows.append({
                "decomposition": label,
                "subset":        " + ".join(sorted(attr_sub)),
                "n_attrs":       size,
                "adj_r2":        round(val, 6),
            })

    full_r2 = r2_map[frozenset(attrs)]
    log.info("Full model adj_R2 = %.4f", full_r2)

    partial = shapley_owen(r2_map, attrs)
    partial_rows = [
        {
            "decomposition": label,
            "attribute":     a,
            "partial_r2":    round(partial[a], 6),
            "pct_of_total":  round(partial[a] / full_r2 * 100, 2) if full_r2 > 0 else np.nan,
        }
        for a in attrs
    ]
    partial_df = pd.DataFrame(partial_rows).sort_values("partial_r2", ascending=False)
    subset_df  = pd.DataFrame(subset_rows)
    log.info("Shapley-Owen results:\n%s", partial_df.to_string(index=False))
    return subset_df, partial_df


# ── main ───────────────────────────────────────────────────────────────────────

def main() -> None:
    log.info("=" * 65)
    log.info("Extended Variance Decomposition with Institution Characteristics")
    log.info("=" * 65)

    # ── Load and merge ─────────────────────────────────────────────────────────
    gap  = pd.read_csv(GAP_CSV, dtype={"SID": str, "institution_id": str})
    inst = pd.read_csv(INST_CSV, dtype=str)

    for df in [gap, inst]:
        df["institution_id"] = (df["institution_id"]
                                .str.replace(r"\.0$", "", regex=True).str.strip())

    inst_cols = ["institution_id", "CONTROL", "research",
                 "BASIC2015", "country_code", "state_code",
                 "institution_name", "four_year", "graduate"]
    merged = gap.merge(inst[inst_cols], on="institution_id", how="inner")

    before = len(merged)
    merged = merged[merged["Gap"].notna() &
                    (merged["Gap"].astype(float) <= GAP_MAX) &
                    (merged["Gap"].astype(float) > 0)].copy()
    log.info("Matched + filtered syllabi: %d / %d (total gap_results: %d)",
             len(merged), before, len(gap))

    merged["Gap"]      = merged["Gap"].astype(float)
    merged["S_Year"]   = merged["S_Year"].astype(str)
    merged["CONTROL"]  = merged["CONTROL"].str.replace(r"\.0$", "", regex=True)
    merged["research"] = merged["research"].str.replace(r"\.0$", "", regex=True)
    y = merged["Gap"].values

    # ── Descriptive stats by institution type ──────────────────────────────────
    log.info("Computing descriptive stats by institution type ...")

    desc_rows = []
    for ctrl_val, ctrl_label in CONTROL_LABEL.items():
        ctrl_val_clean = ctrl_val.replace(".0", "")
        sub = merged[merged["CONTROL"] == ctrl_val_clean]["Gap"]
        if len(sub) == 0:
            continue
        desc_rows.append({
            "group": f"CONTROL={ctrl_label}",
            "n": len(sub),
            "mean": round(sub.mean(), 3),
            "std":  round(sub.std(),  3),
            "p25":  round(sub.quantile(.25), 3),
            "p50":  round(sub.median(), 3),
            "p75":  round(sub.quantile(.75), 3),
        })

    for res_val, res_label in [("1", "Research university"), ("0", "Non-research")]:
        sub = merged[merged["research"] == res_val]["Gap"]
        if len(sub) == 0:
            continue
        desc_rows.append({
            "group": res_label,
            "n": len(sub),
            "mean": round(sub.mean(), 3),
            "std":  round(sub.std(),  3),
            "p25":  round(sub.quantile(.25), 3),
            "p50":  round(sub.median(), 3),
            "p75":  round(sub.quantile(.75), 3),
        })

    # Overall
    desc_rows.insert(0, {
        "group": "All (matched)",
        "n": len(merged),
        "mean": round(merged["Gap"].mean(), 3),
        "std":  round(merged["Gap"].std(),  3),
        "p25":  round(merged["Gap"].quantile(.25), 3),
        "p50":  round(merged["Gap"].median(), 3),
        "p75":  round(merged["Gap"].quantile(.75), 3),
    })

    desc_df = pd.DataFrame(desc_rows)
    desc_df.to_csv(OUT_DIR / "institution_gap_descriptive.csv", index=False)
    log.info("Descriptive stats:\n%s", desc_df.to_string(index=False))

    # ── Decomposition A: original (Year + Field + School) ─────────────────────
    sub_A, part_A = run_decomposition(
        merged, y,
        {"Year": "S_Year", "Field": "FName_L0", "School": "institution_id"},
        label="A_original_matched"
    )

    # ── Decomposition B: Year + Field + CONTROL + research ────────────────────
    sub_B, part_B = run_decomposition(
        merged, y,
        {"Year": "S_Year", "Field": "FName_L0",
         "CONTROL": "CONTROL", "research": "research"},
        label="B_institution_type"
    )

    # ── Save results ───────────────────────────────────────────────────────────
    pd.concat([sub_A, sub_B]).to_csv(
        OUT_DIR / "r2_by_subset_extended.csv", index=False)

    pd.concat([part_A, part_B]).to_csv(
        OUT_DIR / "shapley_owen_extended.csv", index=False)

    # ── Human-readable report ──────────────────────────────────────────────────
    full_A = sub_A[sub_A["n_attrs"] == sub_A["n_attrs"].max()]["adj_r2"].iloc[0]
    full_B = sub_B[sub_B["n_attrs"] == sub_B["n_attrs"].max()]["adj_r2"].iloc[0]

    lines = [
        "Extended Variance Decomposition — Institution Characteristics",
        "=" * 65,
        f"N syllabi (matched to institution.csv) : {len(merged):,}",
        "",
        "Gap by Institution Type:",
        "-" * 50,
    ]
    for _, row in desc_df.iterrows():
        lines.append(f"  {row['group']:<30}  N={row['n']:>6,}  "
                     f"mean={row['mean']:>7.2f}  SD={row['std']:>6.2f}  "
                     f"p50={row['p50']:>7.2f}")

    lines += [
        "",
        "Decomposition A: Year + Field + School (matched subset)",
        f"  Full model adj R2 = {full_A:.4f}",
        "-" * 50,
    ]
    for _, row in part_A.iterrows():
        lines.append(f"  {row['attribute']:<12}  partial R2={row['partial_r2']:.4f}"
                     f"  ({row['pct_of_total']:.1f}%)")

    lines += [
        "",
        "Decomposition B: Year + Field + CONTROL + research",
        f"  Full model adj R2 = {full_B:.4f}",
        "-" * 50,
    ]
    for _, row in part_B.iterrows():
        lines.append(f"  {row['attribute']:<12}  partial R2={row['partial_r2']:.4f}"
                     f"  ({row['pct_of_total']:.1f}%)")

    lines += [
        "",
        "Notes:",
        "  CONTROL: 1=Public  2=Private non-profit  3=Private for-profit",
        "  research: 1=Research university  0=Other",
        "  Decomposition B replaces School FE with institution-type dummies,",
        "  making the school contribution interpretable at the type level.",
    ]

    report = "\n".join(lines)
    (OUT_DIR / "institution_report.txt").write_text(report, encoding="utf-8")
    log.info("\n%s", report)
    log.info("All outputs saved to %s", OUT_DIR)


if __name__ == "__main__":
    main()
