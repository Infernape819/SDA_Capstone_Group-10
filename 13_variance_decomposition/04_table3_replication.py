"""
04_table3_replication.py
─────────────────────────
Replicates Table 3 of Biasi & Ma (2022) as closely as possible given
available data (no instructor information).

Original Table 3 attributes: Year, Field, School, Course, Instructor,
  Course level, Field-by-year.

Our adaptation:
  • Year         → S_Year  (4 values: 2015-2018)
  • Field         → FName_L0 (7 social-science fields)
  • School        → institution_id  (1,444 unique schools)
  • Course        → OSP_Name + "_" + institution_id  (7,390 unique combos)
                    (OSP_Name is finer than 2-digit CIP and closer to the
                     original paper's course concept)
  • CourseType    → OSP_Name alone  (subject-type FE; no instructor available,
                     this is the closest proxy for "course content type")
  • Field-by-Year → FName_L0 × S_Year interaction  (28 cells)
  • Instructor    → NOT AVAILABLE

Six specifications (mirroring original Table 3 columns):

  Spec 1: Year + Field
  Spec 2: Year + Field + School
  Spec 3: Year + Field + Course          (Course subsumes School)
  Spec 4: Year + Field + School + CourseType
  Spec 5: FieldYear + School + Course    (Field-by-year replaces Year+Field)
  Spec 6: FieldYear + School + CourseType

For each spec, Shapley-Owen partial R² is computed.
Outputs a summary table parallel to Table 3.

Inputs
------
  D:/CapstoneData/OSP/processed/gap_results.csv
  D:/CapstoneData/OSP/original/syllabus .csv

Output
------
  D:/CapstoneData/variance_decomposition/table3_replication.csv
  D:/CapstoneData/variance_decomposition/table3_report.txt
"""

import itertools
import logging
import math
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp
from sklearn.preprocessing import OneHotEncoder
from sklearn.linear_model import Ridge          # handles sparse + near-singular FE
from sklearn.metrics import r2_score

# ── paths ──────────────────────────────────────────────────────────────────────
GAP_CSV = Path(r"D:/CapstoneData/OSP/processed/gap_results.csv")
SYL_CSV = Path(r"D:/CapstoneData/OSP/original/syllabus .csv")
OUT_DIR = Path(r"D:/CapstoneData/variance_decomposition")
OUT_DIR.mkdir(parents=True, exist_ok=True)

GAP_MAX = 200

# ── logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.FileHandler(OUT_DIR / "table3.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)


# ── helpers ────────────────────────────────────────────────────────────────────

def adj_r2(r2_val: float, n: int, k: int) -> float:
    if k >= n - 1 or n <= 1:
        return np.nan
    return 1.0 - (1.0 - r2_val) * (n - 1) / (n - k - 1)


def build_sparse_dummies(df: pd.DataFrame, col_names: list[str]) -> tuple:
    """
    Build a sparse one-hot design matrix (with intercept) for the given columns.
    Returns (X_sparse, n_params).
    """
    enc = OneHotEncoder(drop="first", sparse_output=True, dtype=np.float32)
    X = enc.fit_transform(df[col_names].astype(str))
    # add intercept column
    intercept = sp.csr_matrix(np.ones((X.shape[0], 1), dtype=np.float32))
    X_with_intercept = sp.hstack([intercept, X], format="csr")
    return X_with_intercept, X.shape[1]


def compute_adj_r2_sparse(df: pd.DataFrame, y: np.ndarray,
                            col_names: list[str]) -> float:
    """OLS via Ridge(alpha=1e-6) on sparse FE dummies. Returns Adjusted R²."""
    if not col_names:
        return 0.0
    X, k = build_sparse_dummies(df, col_names)
    n = X.shape[0]
    # Ridge with tiny alpha ≈ OLS but numerically stable for large FE
    model = Ridge(alpha=1e-4, fit_intercept=False, solver="lsqr")
    model.fit(X, y)
    raw = r2_score(y, model.predict(X))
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


def run_spec(df: pd.DataFrame, y: np.ndarray,
             attr_col_map: dict[str, str],
             spec_name: str) -> dict[str, float]:
    """
    Run Shapley-Owen for one specification.
    attr_col_map: {display_name: df_column}
    Returns {attr_name: partial_R2, '__full__': full_adj_R2}
    """
    attrs = list(attr_col_map.keys())
    cols  = list(attr_col_map.values())
    K     = len(attrs)

    log.info("Spec %-4s  attrs = %s", spec_name, attrs)

    r2_map: dict[frozenset, float] = {frozenset(): 0.0}

    for size in range(1, K + 1):
        for combo in itertools.combinations(range(K), size):
            attr_sub = [attrs[i] for i in combo]
            col_sub  = [cols[i]  for i in combo]
            key      = frozenset(attr_sub)
            val      = compute_adj_r2_sparse(df, y, col_sub)
            r2_map[key] = val
            log.info("  %-40s  adj_R2=%.4f", str(sorted(attr_sub)), val)

    full_r2 = r2_map[frozenset(attrs)]
    partial = shapley_owen(r2_map, attrs)
    partial["__full__"] = full_r2
    partial["__spec__"] = spec_name
    log.info("  Full adj_R2 = %.4f  | partial = %s",
             full_r2,
             {k: round(v, 4) for k, v in partial.items()
              if not k.startswith("__")})
    return partial


# ── main ───────────────────────────────────────────────────────────────────────

def main() -> None:
    log.info("=" * 65)
    log.info("Table 3 Replication — Shapley-Owen (6 specifications)")
    log.info("=" * 65)

    # ── Load and merge ─────────────────────────────────────────────────────────
    gap = pd.read_csv(GAP_CSV, dtype={"SID": str, "institution_id": str})
    syl = pd.read_csv(SYL_CSV, dtype=str,
                      usecols=["SID", "institution_id", "CIP_Code",
                                "CIP_Name", "OSP_Name"])

    gap["institution_id"] = (gap["institution_id"]
                             .astype(str).str.replace(r"\.0$", "", regex=True)
                             .str.strip())
    syl["institution_id"] = (syl["institution_id"]
                             .str.replace(r"\.0$", "", regex=True).str.strip())

    df = gap.merge(syl, on="SID", how="left",
                   suffixes=("", "_syl"))

    # Use institution_id from gap (already clean); resolve suffix conflict
    if "institution_id_syl" in df.columns:
        df.drop(columns=["institution_id_syl"], inplace=True)

    before = len(df)
    df = df[df["Gap"].notna() &
            (df["Gap"].astype(float) > 0) &
            (df["Gap"].astype(float) <= GAP_MAX)].copy()
    df["Gap"] = df["Gap"].astype(float)
    log.info("Syllabi after filter: %d / %d", len(df), before)

    # ── Build FE columns ───────────────────────────────────────────────────────
    df["Year"]       = df["S_Year"].astype(str).str.replace(r"\.0$", "", regex=True)
    df["Field"]      = df["FName_L0"].fillna("Unknown")
    df["School"]     = df["institution_id"].fillna("Unknown")
    df["OSP"]        = df["OSP_Name"].fillna("Unknown")        # course-type FE
    df["Course"]     = df["OSP"] + "__" + df["School"]         # course-school FE
    df["FieldYear"]  = df["Field"] + "_" + df["Year"]          # field×year interaction

    y = df["Gap"].values

    log.info("Unique counts — Year:%d  Field:%d  School:%d  "
             "OSP:%d  Course:%d  FieldYear:%d",
             df["Year"].nunique(), df["Field"].nunique(),
             df["School"].nunique(), df["OSP"].nunique(),
             df["Course"].nunique(), df["FieldYear"].nunique())

    # ── Six specifications ─────────────────────────────────────────────────────
    # Mirrors original Table 3 columns (adapted — no Instructor available)
    # Col 1 original: Instructor + Field + Year   → we drop Instructor
    # Col 2 original: School + Field + Year
    # Col 3 original: Instructor + Field + Year + School + Course
    # Col 4 original: Instructor + Field + Year + School + CourseLevel
    # Col 5 original: Instructor + Course + School + FieldYear
    # Col 6 original: Instructor + School + CourseLevel + FieldYear

    specs = [
        ("1", {"Year": "Year", "Field": "Field"}),
        ("2", {"Year": "Year", "Field": "Field", "School": "School"}),
        ("3", {"Year": "Year", "Field": "Field", "Course": "Course"}),
        ("4", {"Year": "Year", "Field": "Field",
               "School": "School", "CourseType": "OSP"}),
        ("5", {"FieldYear": "FieldYear", "School": "School",
               "Course": "Course"}),
        ("6", {"FieldYear": "FieldYear", "School": "School",
               "CourseType": "OSP"}),
    ]

    all_attrs = sorted({attr
                        for _, spec_map in specs
                        for attr in spec_map})
    results = []

    for spec_name, attr_col_map in specs:
        res = run_spec(df, y, attr_col_map, spec_name)
        results.append(res)

    # ── Build output table (parallel to Table 3) ───────────────────────────────
    table_rows = []
    for attr in all_attrs + ["(Full model adj R2)"]:
        row = {"Attribute": attr}
        for res in results:
            sname = res["__spec__"]
            if attr == "(Full model adj R2)":
                row[f"Spec{sname}"] = round(res["__full__"], 3)
            else:
                row[f"Spec{sname}"] = round(res.get(attr, np.nan), 4)
        table_rows.append(row)

    table_df = pd.DataFrame(table_rows)
    table_df.to_csv(OUT_DIR / "table3_replication.csv", index=False)
    log.info("Saved table3_replication.csv")

    # ── Human-readable report ──────────────────────────────────────────────────
    col_headers = (
        "Attribute            "
        "  Spec1   Spec2   Spec3   Spec4   Spec5   Spec6"
    )
    lines = [
        "Table 3 Replication — Shapley-Owen Partial R2",
        "=" * 65,
        "Specs:",
        "  Spec1: Year + Field",
        "  Spec2: Year + Field + School",
        "  Spec3: Year + Field + Course  (Course=OSP_Name+School)",
        "  Spec4: Year + Field + School + CourseType  (CourseType=OSP_Name)",
        "  Spec5: FieldYear + School + Course",
        "  Spec6: FieldYear + School + CourseType",
        "",
        "Partial R2 (Shapley-Owen):",
        "-" * 65,
        col_headers,
        "-" * 65,
    ]

    for _, row in table_df.iterrows():
        vals = []
        for s in ["1", "2", "3", "4", "5", "6"]:
            v = row.get(f"Spec{s}", np.nan)
            vals.append(f"{v:7.4f}" if not pd.isna(v) and
                        row["Attribute"] != "(Full model adj R2)"
                        else (f"{v:7.3f}" if not pd.isna(v) else "      -"))
        lines.append(f"  {row['Attribute']:<22} {'  '.join(vals)}")

    lines += [
        "",
        "Notes:",
        "  Partial R2: marginal contribution of each attribute averaged",
        "  over all subset orderings (Shapley-Owen decomposition).",
        "  Course subsumes School in Spec3/5; School partial R2 near 0 there.",
        "  Instructor (25-36% in original) not available in OSP data.",
    ]

    report = "\n".join(lines)
    (OUT_DIR / "table3_report.txt").write_text(report, encoding="utf-8")
    log.info("Report saved.")
    print("\n" + report)


if __name__ == "__main__":
    main()
