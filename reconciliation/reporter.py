"""
Report generation — console tables, JSON export, and structured summaries.
"""

from __future__ import annotations

import json
from decimal import Decimal
from typing import List

from tabulate import tabulate

from reconciliation.models import MatchResult, ReconciliationSummary, MismatchCategory


class _DecimalEncoder(json.JSONEncoder):
    """Serialize ``Decimal`` values to strings in JSON output."""

    def default(self, o):
        if isinstance(o, Decimal):
            return str(o)
        return super().default(o)


# ── Console report ───────────────────────────────────────────────────────────

def print_summary(summary: ReconciliationSummary) -> None:
    """Print a high-level summary to stdout."""
    print("\n" + "=" * 72)
    print("  RECONCILIATION SUMMARY")
    print("=" * 72)
    rows = [
        ["Total transactions", summary.total_transactions],
        ["Total settlements", summary.total_settlements],
        ["Total matched (clean)", summary.total_matched],
        ["Total mismatched", summary.total_mismatched],
        ["Total txn amount", f"${summary.total_txn_amount:,.2f}"],
        ["Total settlement amount", f"${summary.total_settlement_amount:,.2f}"],
        ["Net discrepancy", f"${summary.net_discrepancy:,.2f}"],
    ]
    print(tabulate(rows, headers=["Metric", "Value"], tablefmt="fancy_grid"))

    print("\n  Breakdown by category:")
    cat_rows = [[cat, count] for cat, count in sorted(summary.by_category.items())]
    print(tabulate(cat_rows, headers=["Category", "Count"], tablefmt="fancy_grid"))
    print()


def print_mismatches(results: List[MatchResult], limit: int = 50) -> None:
    """Print a table of mismatched entries (excludes clean matches)."""
    mismatches = [r for r in results if r.category != MismatchCategory.MATCHED]
    if not mismatches:
        print("✅  No mismatches found — books balance perfectly!")
        return

    print("\n" + "=" * 72)
    print(f"  MISMATCH DETAILS  ({len(mismatches)} total, showing up to {limit})")
    print("=" * 72)

    rows = []
    for r in mismatches[:limit]:
        rows.append([
            r.txn_id,
            r.category.value,
            str(r.transaction.amount) if r.transaction else "—",
            str(r.settlement.amount) if r.settlement else "—",
            str(r.amount_difference) if r.amount_difference else "—",
            r.notes[:60],
        ])

    headers = ["Txn ID", "Category", "Txn Amt", "Stl Amt", "Diff", "Notes"]
    print(tabulate(rows, headers=headers, tablefmt="fancy_grid"))
    if len(mismatches) > limit:
        print(f"  ... and {len(mismatches) - limit} more (see JSON report for full list)")
    print()


# ── JSON export ──────────────────────────────────────────────────────────────

def export_json(
    results: List[MatchResult],
    summary: ReconciliationSummary,
    path: str,
) -> None:
    """Write the full reconciliation report to a JSON file."""
    payload = {
        "summary": summary.to_dict(),
        "mismatches": [
            r.to_dict() for r in results if r.category != MismatchCategory.MATCHED
        ],
        "matched": [
            r.to_dict() for r in results if r.category == MismatchCategory.MATCHED
        ],
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, cls=_DecimalEncoder)
    print(f"📄  Full report written to {path}")
