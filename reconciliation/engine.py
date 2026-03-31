"""
Core reconciliation engine.

Algorithm overview
------------------
1. Index settlements by ``txn_id`` for O(1) lookup.
2. Walk every transaction and attempt to find its settlement(s).
3. Classify each pair into a ``MismatchCategory``.
4. After processing all transactions, sweep remaining un-matched settlements
   and classify them as ``MISSING_TRANSACTION``.
5. Compile a ``ReconciliationSummary`` with aggregate metrics.

The engine is stateless — call ``reconcile()`` with any pair of lists and get
back a deterministic result.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import List

from reconciliation.models import (
    Transaction,
    Settlement,
    MatchResult,
    MismatchCategory,
    ReconciliationSummary,
    TransactionType,
)
from reconciliation import config


def _is_timing_mismatch(txn: Transaction, stl: Settlement) -> bool:
    """True when the settlement falls in a different calendar month."""
    return (txn.timestamp.year, txn.timestamp.month) != (
        stl.settled_date.year,
        stl.settled_date.month,
    )


def _is_rounding_error(txn_amount: Decimal, stl_amount: Decimal) -> bool:
    """True when amounts differ but within the configured tolerance."""
    diff = abs(txn_amount - stl_amount)
    return Decimal("0") < diff <= config.ROUNDING_TOLERANCE


def reconcile(
    transactions: List[Transaction],
    settlements: List[Settlement],
) -> tuple[list[MatchResult], ReconciliationSummary]:
    """
    Match *transactions* against *settlements* and classify every discrepancy.

    Returns
    -------
    results : list[MatchResult]
        One entry per unique txn_id (plus one per orphan settlement).
    summary : ReconciliationSummary
        Aggregate counts and totals.
    """
    # ── Step 1: Index settlements by txn_id ──────────────────────────────
    stl_by_txn: dict[str, list[Settlement]] = defaultdict(list)
    for stl in settlements:
        stl_by_txn[stl.txn_id].append(stl)

    results: list[MatchResult] = []
    matched_txn_ids: set[str] = set()

    # ── Step 2: Walk transactions ────────────────────────────────────────
    # Deduplicate transactions by txn_id (first occurrence wins)
    seen_txn_ids: dict[str, Transaction] = {}
    for txn in transactions:
        if txn.txn_id not in seen_txn_ids:
            seen_txn_ids[txn.txn_id] = txn

    for txn_id, txn in seen_txn_ids.items():
        stl_list = stl_by_txn.pop(txn_id, [])

        # ── Orphan refund check ──────────────────────────────────────────
        if txn.txn_type == TransactionType.REFUND and txn.original_txn_id:
            # Check if the original transaction exists
            if txn.original_txn_id not in seen_txn_ids:
                results.append(MatchResult(
                    txn_id=txn_id,
                    category=MismatchCategory.ORPHAN_REFUND,
                    transaction=txn,
                    settlement=stl_list[0] if stl_list else None,
                    notes=(
                        f"Refund references non-existent original "
                        f"transaction {txn.original_txn_id}"
                    ),
                ))
                matched_txn_ids.add(txn_id)
                continue

        # ── No settlement found ──────────────────────────────────────────
        if not stl_list:
            results.append(MatchResult(
                txn_id=txn_id,
                category=MismatchCategory.MISSING_SETTLEMENT,
                transaction=txn,
                notes="No settlement record found for this transaction",
            ))
            matched_txn_ids.add(txn_id)
            continue

        primary = stl_list[0]
        extras = stl_list[1:]

        # ── Duplicate settlements ────────────────────────────────────────
        if extras:
            results.append(MatchResult(
                txn_id=txn_id,
                category=MismatchCategory.DUPLICATE_SETTLEMENT,
                transaction=txn,
                settlement=primary,
                extra_settlements=extras,
                amount_difference=txn.amount - primary.amount,
                notes=f"{len(extras)} duplicate settlement(s) detected",
            ))
            matched_txn_ids.add(txn_id)
            continue

        # ── Amount comparison ────────────────────────────────────────────
        diff = txn.amount - primary.amount

        # Timing mismatch takes priority if amounts match
        if _is_timing_mismatch(txn, primary):
            cat = MismatchCategory.TIMING_MISMATCH
            note = (
                f"Transaction month {txn.timestamp.strftime('%Y-%m')} ≠ "
                f"settlement month {primary.settled_date.strftime('%Y-%m')}"
            )
            if _is_rounding_error(txn.amount, primary.amount):
                note += f"; also has rounding diff of {diff}"
        elif _is_rounding_error(txn.amount, primary.amount):
            cat = MismatchCategory.ROUNDING_ERROR
            note = f"Amount difference {diff} within tolerance {config.ROUNDING_TOLERANCE}"
        elif diff != Decimal("0"):
            cat = MismatchCategory.AMOUNT_MISMATCH
            note = f"Amount difference {diff} exceeds tolerance"
        else:
            cat = MismatchCategory.MATCHED
            note = "Clean match"

        results.append(MatchResult(
            txn_id=txn_id,
            category=cat,
            transaction=txn,
            settlement=primary,
            amount_difference=diff,
            notes=note,
        ))
        matched_txn_ids.add(txn_id)

    # ── Step 3: Orphan settlements (no matching transaction) ─────────────
    for orphan_txn_id, stl_list in stl_by_txn.items():
        for stl in stl_list:
            results.append(MatchResult(
                txn_id=orphan_txn_id,
                category=MismatchCategory.MISSING_TRANSACTION,
                settlement=stl,
                notes="Settlement exists but no matching transaction found",
            ))

    # ── Step 4: Build summary ────────────────────────────────────────────
    summary = _build_summary(transactions, settlements, results)
    return results, summary


def _build_summary(
    transactions: list[Transaction],
    settlements: list[Settlement],
    results: list[MatchResult],
) -> ReconciliationSummary:
    """Compute aggregate metrics from reconciliation results."""
    summary = ReconciliationSummary(
        total_transactions=len(transactions),
        total_settlements=len(settlements),
    )

    for txn in transactions:
        summary.total_txn_amount += txn.amount
    for stl in settlements:
        summary.total_settlement_amount += stl.amount

    summary.net_discrepancy = summary.total_txn_amount - summary.total_settlement_amount

    cat_counts: dict[str, int] = defaultdict(int)
    for r in results:
        cat_counts[r.category.value] += 1
        # Calculate matched and unmatched amounts
        if r.category == MismatchCategory.MATCHED and r.transaction:
            summary.matched_amount += r.transaction.amount
        elif r.transaction:
            summary.unmatched_amount += r.transaction.amount

    summary.by_category = dict(cat_counts)
    summary.total_matched = cat_counts.get(MismatchCategory.MATCHED.value, 0)
    summary.total_mismatched = len(results) - summary.total_matched

    return summary
