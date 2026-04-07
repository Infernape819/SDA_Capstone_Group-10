"""
03_compare_tau.py
─────────────────
Load results from Script 01 (standard) and Script 02 (AI-filtered) and
print a side-by-side comparison table plus a simple text bar chart of
the τ and τ' values by field.

Run after both 01 and 02 have completed.
"""

from pathlib import Path
import pandas as pd
import numpy as np

OUT_DIR  = Path(r"D:/CapstoneData/robustness_check")
INTER    = OUT_DIR / "intermediate"

STANDARD_CSV   = OUT_DIR / "tau_by_field_standard.csv"
AI_FILT_CSV    = OUT_DIR / "tau_by_field_ai_filtered.csv"


def load_lags(prefix: str) -> dict[str, np.ndarray]:
    lags = {}
    for f in INTER.glob(f"lags_{prefix}_*.npy"):
        field = f.stem.replace(f"lags_{prefix}_", "").replace("_", " ")
        lags[field] = np.load(f, allow_pickle=False)
    return lags


def print_comparison(std: pd.DataFrame, ai: pd.DataFrame) -> None:
    merged = std.merge(ai, on="field", suffixes=("_std", "_ai"))
    cols = ["field",
            "tau_prime_p05_std", "tau_prime_p05_ai",
            "tau_p90_std",       "tau_p90_ai",
            "n_citations_std",   "n_citations_ai"]
    merged = merged[cols].sort_values("field")

    print("\n" + "=" * 85)
    print(f"{'Field':<22} {'τ\' (5th pct)':<24} {'τ (90th pct)':<24} {'N citations'}")
    print(f"{'':22} {'Std':>10} {'AI-filt':>12} {'Std':>10} {'AI-filt':>12} {'Std':>12} {'AI-filt':>12}")
    print("-" * 85)
    for _, row in merged.iterrows():
        print(f"{row['field']:<22} "
              f"{row['tau_prime_p05_std']:>10.1f} {row['tau_prime_p05_ai']:>12.1f} "
              f"{row['tau_p90_std']:>10.1f} {row['tau_p90_ai']:>12.1f} "
              f"{int(row['n_citations_std']):>12,} {int(row['n_citations_ai']):>12,}")
    print("=" * 85)


def plot_lag_histogram_text(lags_std: dict, lags_ai: dict, field: str,
                             bins: int = 20, width: int = 50) -> None:
    """ASCII histogram comparing standard vs AI-filtered lag distributions."""
    if field not in lags_std or field not in lags_ai:
        return
    a = lags_std[field]
    b = lags_ai[field]
    all_lags = np.concatenate([a, b])
    lo, hi = int(all_lags.min()), int(all_lags.max())
    edges = np.linspace(lo, hi, bins + 1)

    counts_a, _ = np.histogram(a, bins=edges)
    counts_b, _ = np.histogram(b, bins=edges)
    max_c = max(counts_a.max(), counts_b.max(), 1)

    print(f"\n  [{field}]  Std N={len(a):,}  AI-filtered N={len(b):,}")
    print(f"  {'Lag range':<14} {'Standard (▓)':^{width}}  {'AI-filtered (░)':^{width}}")
    for i in range(bins):
        bar_a = "▓" * int(counts_a[i] / max_c * width)
        bar_b = "░" * int(counts_b[i] / max_c * width)
        print(f"  {edges[i]:5.0f}–{edges[i+1]:5.0f}   {bar_a:<{width}}  {bar_b:<{width}}")


def main() -> None:
    if not STANDARD_CSV.exists():
        print(f"[ERROR] {STANDARD_CSV} not found. Run 01_compute_tau_by_field.py first.")
        return
    if not AI_FILT_CSV.exists():
        print(f"[ERROR] {AI_FILT_CSV} not found. Run 02_compute_tau_ai_filtered.py first.")
        return

    std = pd.read_csv(STANDARD_CSV)
    ai  = pd.read_csv(AI_FILT_CSV)

    print_comparison(std, ai)

    # Per-field full stats
    print("\n── Standard (all citations) ─────────────────────────────────")
    print(std.to_string(index=False))
    print("\n── AI-Filtered (AI-keyword cited papers only) ───────────────")
    print(ai.to_string(index=False))

    # ASCII histograms for each field
    lags_std = load_lags("standard")
    lags_ai  = load_lags("ai")
    if lags_std and lags_ai:
        print("\n── Lag distributions (ASCII histograms) ─────────────────────")
        all_fields = sorted(set(lags_std) | set(lags_ai))
        for field in all_fields:
            plot_lag_histogram_text(lags_std, lags_ai, field)
    else:
        print("\n(Raw lag .npy files not found; skipping histograms.)")


if __name__ == "__main__":
    main()
