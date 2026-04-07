"""
01_shapley_owen_decomposition.py
────────────────────────────────
Shapley-Owen variance decomposition of the Education-Innovation Gap.

Replicates Section 3.4 of Biasi & Ma (2022) with the attributes available
in this project:
    • Year          (S_Year)
    • Field         (FName_L0)
    • School        (institution_id)

Method
------
For every non-empty subset S ⊆ {Year, Field, School}:
    1. Build a design matrix of fixed-effect dummies for attributes in S.
    2. Run OLS: Gap ~ FE(S)  and record Adjusted R².

Then apply the Shapley-Owen formula to each attribute j:

    R2_j = sum over T subset of V-{j}:  [|T|!(K-|T|-1)! / K!] * [R2(T+{j}) - R2(T)]

where K = |V| = 3 (number of attributes), R²(∅) = 0.

Inputs
------
    D:/CapstoneData/OSP/processed/gap_results.csv
    Columns: SID, institution_id, S_Year, FName_L0, S_old, S_new, Gap

Outputs
-------
    D:/CapstoneData/variance_decomposition/
        shapley_owen_results.csv   – Partial R² per attribute
        r2_by_subset.csv           – Adjusted R² for every subset
        gap_descriptive_stats.csv  – Descriptive stats of Gap
        decomposition_report.txt   – Human-readable summary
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
GAP_CSV = Path(r"D:/CapstoneData/OSP/processed/gap_results.csv")
OUT_DIR = Path(r"D:/CapstoneData/variance_decomposition")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ── Gap outlier filter (consistent with main pipeline) ────────────────────────
GAP_MAX = 200   # remove Gap > 200 as per previous analysis

# ── logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.FileHandler(OUT_DIR / "decomposition.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)

# ── attribute definitions ──────────────────────────────────────────────────────
# Maps human-readable name → column in the dataframe
ATTRIBUTES = {
    "Year":   "S_Year",
    "Field":  "FName_L0",
    "School": "institution_id",
}


# ── helpers ────────────────────────────────────────────────────────────────────

def load_data() -> pd.DataFrame:
    log.info("Loading gap_results.csv …")
    df = pd.read_csv(GAP_CSV, dtype={"SID": str, "institution_id": str})

    # Normalise institution_id (may be stored as float scientific notation)
    df["institution_id"] = (
        df["institution_id"]
        .astype(str)
        .str.replace(r"\.0$", "", regex=True)   # remove trailing ".0"
        .str.strip()
    )

    before = len(df)
    df = df[df["Gap"].notna() & (df["Gap"] <= GAP_MAX) & (df["Gap"] > 0)]
    log.info("  Rows after outlier filter (Gap ∈ (0, %d]): %d / %d",
             GAP_MAX, len(df), before)
    return df


def descriptive_stats(df: pd.DataFrame) -> pd.DataFrame:
    stats = df["Gap"].describe(percentiles=[.1, .25, .5, .75, .9])
    log.info("Gap descriptive stats:\n%s", stats.to_string())
    return stats.to_frame().T


def build_dummies(df: pd.DataFrame, attr_names: list[str]) -> np.ndarray:
    """
    Build a design matrix of fixed-effect dummies for the given attributes.
    Uses pd.get_dummies with drop_first=True to avoid perfect multicollinearity.
    Returns a float64 numpy array.
    """
    parts = []
    for attr in attr_names:
        col = ATTRIBUTES[attr]
        dummies = pd.get_dummies(df[col].astype(str), prefix=col,
                                 drop_first=True, dtype=float)
        parts.append(dummies)
    if not parts:
        return np.zeros((len(df), 0))
    return pd.concat(parts, axis=1).values


def adj_r2(r2: float, n: int, k: int) -> float:
    """Adjusted R²: penalises for number of parameters k."""
    if k >= n - 1:
        return np.nan
    return 1 - (1 - r2) * (n - 1) / (n - k - 1)


def compute_r2_for_subset(df: pd.DataFrame, y: np.ndarray,
                           attr_subset: tuple[str, ...]) -> float:
    """
    Fit OLS of Gap on fixed effects for attr_subset.
    Returns Adjusted R² (0.0 for empty subset).
    """
    if len(attr_subset) == 0:
        return 0.0

    X = build_dummies(df, list(attr_subset))
    n, k = X.shape

    if k == 0:
        return 0.0

    # Add intercept column (constant)
    X_with_intercept = np.column_stack([np.ones(n), X])

    model = LinearRegression(fit_intercept=False)
    model.fit(X_with_intercept, y)
    y_pred = model.predict(X_with_intercept)

    raw_r2 = r2_score(y, y_pred)
    return adj_r2(raw_r2, n, k)


def shapley_owen(r2_map: dict[frozenset, float],
                 attributes: list[str]) -> dict[str, float]:
    """
    Compute Shapley-Owen partial R² for each attribute.

    r2_map: {frozenset of attr names → adjusted R²}
    Returns {attr_name → partial R²}
    """
    K = len(attributes)
    partial = {}

    for j in attributes:
        others = [a for a in attributes if a != j]
        total_weight = 0.0
        weighted_sum = 0.0

        # All subsets T ⊆ V \ {j}
        for size in range(K):           # |T| = 0, 1, ..., K-1
            for T in itertools.combinations(others, size):
                T_set  = frozenset(T)
                Tj_set = frozenset(T) | {j}

                weight = (math.factorial(size) *
                          math.factorial(K - size - 1) /
                          math.factorial(K))

                delta = r2_map.get(Tj_set, 0.0) - r2_map.get(T_set, 0.0)
                weighted_sum += weight * delta
                total_weight  += weight

        partial[j] = weighted_sum

    return partial


# ── main ───────────────────────────────────────────────────────────────────────

def main() -> None:
    log.info("=" * 60)
    log.info("Shapley-Owen Variance Decomposition")
    log.info("=" * 60)

    df    = load_data()
    y     = df["Gap"].values
    n_obs = len(df)
    attrs = list(ATTRIBUTES.keys())   # ["Year", "Field", "School"]

    log.info("N observations: %d", n_obs)
    log.info("Attributes    : %s", attrs)

    # ── Step 1: Descriptive stats ─────────────────────────────────────────────
    stats_df = descriptive_stats(df)
    stats_df.to_csv(OUT_DIR / "gap_descriptive_stats.csv", index=False)

    # ── Step 2: R² for every non-empty subset ─────────────────────────────────
    log.info("Computing Adjusted R² for all 2^%d - 1 = %d subsets …",
             len(attrs), 2 ** len(attrs) - 1)

    r2_map: dict[frozenset, float] = {frozenset(): 0.0}
    subset_records = []

    for size in range(1, len(attrs) + 1):
        for combo in itertools.combinations(attrs, size):
            key = frozenset(combo)
            log.info("  Subset %s …", sorted(combo))
            r2_val = compute_r2_for_subset(df, y, combo)
            r2_map[key] = r2_val
            log.info("    Adjusted R² = %.4f", r2_val)
            subset_records.append({
                "subset":     " + ".join(sorted(combo)),
                "n_attrs":    size,
                "adj_r2":     round(r2_val, 6),
            })

    subset_df = pd.DataFrame(subset_records).sort_values(["n_attrs", "subset"])
    subset_df.to_csv(OUT_DIR / "r2_by_subset.csv", index=False)
    log.info("Saved r2_by_subset.csv")

    # Full model R² (all attributes)
    full_r2 = r2_map[frozenset(attrs)]
    log.info("Full model Adjusted R² (Year + Field + School) = %.4f", full_r2)

    # ── Step 3: Shapley-Owen partial R² ───────────────────────────────────────
    log.info("Computing Shapley-Owen partial R² …")
    partial = shapley_owen(r2_map, attrs)

    partial_df = pd.DataFrame([
        {
            "attribute":    attr,
            "partial_r2":   round(partial[attr], 6),
            "pct_of_total": round(partial[attr] / full_r2 * 100, 2)
                            if full_r2 > 0 else np.nan,
        }
        for attr in attrs
    ]).sort_values("partial_r2", ascending=False)

    partial_df.to_csv(OUT_DIR / "shapley_owen_results.csv", index=False)
    log.info("Shapley-Owen results:\n%s", partial_df.to_string(index=False))

    # ── Step 4: Human-readable report ─────────────────────────────────────────
    report_lines = [
        "Shapley-Owen Variance Decomposition of Education-Innovation Gap",
        "=" * 65,
        f"N syllabi  : {n_obs:,}",
        f"Gap range  : {df['Gap'].min():.1f} – {df['Gap'].max():.1f}",
        f"Gap mean   : {df['Gap'].mean():.2f}  (SD = {df['Gap'].std():.2f})",
        "",
        "Full model Adjusted R² (Year + Field + School): "
        f"{full_r2:.4f}",
        "",
        "Shapley-Owen Partial R² by Attribute:",
        "-" * 45,
    ]
    for _, row in partial_df.iterrows():
        report_lines.append(
            f"  {row['attribute']:<10}  Partial R² = {row['partial_r2']:.4f}"
            f"  ({row['pct_of_total']:.1f}% of full-model R²)"
        )
    report_lines += [
        "",
        "Adjusted R² by Subset:",
        "-" * 45,
    ]
    for _, row in subset_df.iterrows():
        report_lines.append(
            f"  {row['subset']:<30}  Adj R² = {row['adj_r2']:.4f}"
        )
    report_lines += [
        "",
        "Interpretation:",
        "  - Partial R² measures the marginal contribution of each attribute",
        "    to the total variance of Gap, averaged over all subset orderings.",
        "  - Instructor effects (not available in this dataset) would likely",
        "    explain an additional large share (25-36% per Biasi & Ma 2022).",
    ]

    report_text = "\n".join(report_lines)
    report_path = OUT_DIR / "decomposition_report.txt"
    report_path.write_text(report_text, encoding="utf-8")
    log.info("Report saved → %s", report_path)
    print("\n" + report_text.encode("utf-8", errors="replace").decode("utf-8", errors="replace"))

    log.info("Script complete. Outputs in %s", OUT_DIR)


if __name__ == "__main__":
    main()
