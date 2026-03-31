"""
Visualization — bar chart of mismatch categories and pie chart of match ratio.
"""

from __future__ import annotations

from typing import List

import matplotlib
matplotlib.use("Agg")  # non-interactive backend for headless environments
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

from reconciliation.models import MatchResult, ReconciliationSummary, MismatchCategory


# ── Color palette ────────────────────────────────────────────────────────────
_COLORS = {
    MismatchCategory.MATCHED.value: "#2ecc71",
    MismatchCategory.TIMING_MISMATCH.value: "#f39c12",
    MismatchCategory.ROUNDING_ERROR.value: "#e67e22",
    MismatchCategory.DUPLICATE_SETTLEMENT.value: "#e74c3c",
    MismatchCategory.ORPHAN_REFUND.value: "#9b59b6",
    MismatchCategory.MISSING_SETTLEMENT.value: "#3498db",
    MismatchCategory.MISSING_TRANSACTION.value: "#1abc9c",
    MismatchCategory.AMOUNT_MISMATCH.value: "#c0392b",
}


def generate_chart(
    summary: ReconciliationSummary,
    results: List[MatchResult],
    path: str,
) -> None:
    """Create a two-panel reconciliation dashboard and save to *path*."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    fig.suptitle("Financial Reconciliation Dashboard", fontsize=16, fontweight="bold", y=1.02)

    # ── Left panel: bar chart of categories ──────────────────────────────
    categories = sorted(summary.by_category.items(), key=lambda x: -x[1])
    labels = [c for c, _ in categories]
    counts = [n for _, n in categories]
    colors = [_COLORS.get(l, "#95a5a6") for l in labels]

    bars = ax1.barh(labels, counts, color=colors, edgecolor="white", linewidth=0.5)
    ax1.set_xlabel("Count", fontsize=11)
    ax1.set_title("Discrepancies by Category", fontsize=13, pad=12)
    ax1.invert_yaxis()
    ax1.xaxis.set_major_locator(mticker.MaxNLocator(integer=True))

    # Value labels on bars
    for bar, count in zip(bars, counts):
        ax1.text(
            bar.get_width() + 0.5, bar.get_y() + bar.get_height() / 2,
            str(count), va="center", fontsize=10, fontweight="bold",
        )

    # ── Right panel: pie chart — matched vs. mismatched ──────────────────
    matched = summary.total_matched
    mismatched = summary.total_mismatched
    ax2.pie(
        [matched, mismatched],
        labels=["Matched", "Mismatched"],
        colors=["#2ecc71", "#e74c3c"],
        autopct="%1.1f%%",
        startangle=140,
        textprops={"fontsize": 12},
        wedgeprops={"edgecolor": "white", "linewidth": 2},
    )
    ax2.set_title("Overall Match Ratio", fontsize=13, pad=12)

    plt.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"📊  Chart saved to {path}")
