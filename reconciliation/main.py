"""
CLI entry point — generates data, runs reconciliation, prints reports, exports.
"""

from __future__ import annotations

import sys

from reconciliation.generator import generate_datasets
from reconciliation.engine import reconcile
from reconciliation.reporter import print_summary, print_mismatches, export_json
from reconciliation.visualizer import generate_chart
from reconciliation import config


def main() -> None:
    print("🔄  Generating synthetic datasets …")
    transactions, settlements = generate_datasets()
    print(f"    → {len(transactions)} transactions, {len(settlements)} settlements\n")

    print("🔍  Running reconciliation engine …")
    results, summary = reconcile(transactions, settlements)

    # ── Console output ───────────────────────────────────────────────────
    print_summary(summary)
    print_mismatches(results)

    # ── JSON export ──────────────────────────────────────────────────────
    export_json(results, summary, config.REPORT_JSON_PATH)

    # ── Visualization ────────────────────────────────────────────────────
    try:
        generate_chart(summary, results, config.REPORT_CHART_PATH)
    except Exception as exc:
        print(f"⚠️  Chart generation failed ({exc}); skipping visualization.", file=sys.stderr)

    print("\n✅  Reconciliation complete.")


if __name__ == "__main__":
    main()
