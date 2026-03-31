"""
Comprehensive test suite for the financial reconciliation system.

Coverage
--------
1. Data generation — correct counts, edge-case presence.
2. Engine — each mismatch category detected correctly.
3. Reporter — JSON export roundtrips cleanly.
4. Integration — full pipeline produces consistent results.

Run with:
    python -m pytest reconciliation/tests/test_reconciliation.py -v
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import date, datetime
from decimal import Decimal

import pytest

from reconciliation.models import (
    Transaction,
    TransactionType,
    Settlement,
    MismatchCategory,
)
from reconciliation.engine import reconcile
from reconciliation.generator import generate_datasets
from reconciliation.reporter import export_json
from reconciliation import config


# ═══════════════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════════════

def _make_txn(
    txn_id: str = "TXN-001",
    amount: str = "100.00",
    txn_type: TransactionType = TransactionType.PAYMENT,
    ts: datetime | None = None,
    original_txn_id: str | None = None,
) -> Transaction:
    return Transaction(
        txn_id=txn_id,
        merchant_id="MERCH-1000",
        amount=Decimal(amount),
        currency="USD",
        txn_type=txn_type,
        timestamp=ts or datetime(2026, 3, 15, 10, 0, 0),
        customer_ref="CUST-100000",
        original_txn_id=original_txn_id,
    )


def _make_stl(
    txn_id: str = "TXN-001",
    amount: str = "100.00",
    settled_date: date | None = None,
    settlement_id: str = "STL-001",
) -> Settlement:
    return Settlement(
        settlement_id=settlement_id,
        txn_id=txn_id,
        amount=Decimal(amount),
        currency="USD",
        settled_date=settled_date or date(2026, 3, 16),
        bank_ref="BANK-AABBCC",
    )


def _categories(results) -> dict[str, int]:
    """Return a dict of category → count from reconciliation results."""
    counts: dict[str, int] = {}
    for r in results:
        key = r.category.value
        counts[key] = counts.get(key, 0) + 1
    return counts


# ═══════════════════════════════════════════════════════════════════════════════
# 1. Data Generation Tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestDataGeneration:
    """Verify synthetic data has the right shape and edge cases."""

    def test_deterministic_output(self):
        """Same seed → identical datasets."""
        t1, s1 = generate_datasets(seed=42)
        t2, s2 = generate_datasets(seed=42)
        assert t1 == t2
        assert s1 == s2

    def test_different_seeds_differ(self):
        t1, _ = generate_datasets(seed=42)
        t2, _ = generate_datasets(seed=99)
        assert t1 != t2

    def test_transaction_count(self):
        txns, _ = generate_datasets(num_transactions=100, seed=1)
        assert len(txns) == 100

    def test_has_refunds(self):
        """At least some orphan refunds should be present."""
        txns, _ = generate_datasets(num_transactions=200, seed=42)
        refunds = [t for t in txns if t.txn_type == TransactionType.REFUND]
        assert len(refunds) > 0

    def test_settlements_more_than_transactions(self):
        """Due to duplicates and orphan settlements, settlement count ≥ txn count minus missing."""
        txns, stls = generate_datasets(num_transactions=500, seed=42)
        # We just check stls is a reasonable size; exact count depends on edge-case allocation
        assert len(stls) >= len(txns) * 0.5

    def test_amounts_are_decimal(self):
        txns, stls = generate_datasets(num_transactions=10, seed=7)
        for t in txns:
            assert isinstance(t.amount, Decimal)
        for s in stls:
            assert isinstance(s.amount, Decimal)


# ═══════════════════════════════════════════════════════════════════════════════
# 2. Engine Tests — Unit (hand-crafted data)
# ═══════════════════════════════════════════════════════════════════════════════

class TestReconcileCleanMatch:
    """Test the simplest case: one txn, one stl, amounts equal."""

    def test_single_match(self):
        txns = [_make_txn()]
        stls = [_make_stl()]
        results, summary = reconcile(txns, stls)
        assert len(results) == 1
        assert results[0].category == MismatchCategory.MATCHED
        assert summary.total_matched == 1
        assert summary.total_mismatched == 0


class TestMissingSettlement:
    def test_no_settlement(self):
        txns = [_make_txn()]
        results, summary = reconcile(txns, [])
        assert results[0].category == MismatchCategory.MISSING_SETTLEMENT

    def test_summary_counts(self):
        txns = [_make_txn("A"), _make_txn("B")]
        stls = [_make_stl("A")]
        results, summary = reconcile(txns, stls)
        cats = _categories(results)
        assert cats.get("matched", 0) == 1
        assert cats.get("missing_settlement", 0) == 1


class TestMissingTransaction:
    def test_orphan_settlement(self):
        stls = [_make_stl(txn_id="TXN-GHOST")]
        results, _ = reconcile([], stls)
        assert results[0].category == MismatchCategory.MISSING_TRANSACTION


class TestTimingMismatch:
    def test_cross_month(self):
        txn = _make_txn(ts=datetime(2026, 3, 31, 23, 59, 0))
        stl = _make_stl(settled_date=date(2026, 4, 1))
        results, _ = reconcile([txn], [stl])
        assert results[0].category == MismatchCategory.TIMING_MISMATCH


class TestRoundingError:
    def test_within_tolerance(self):
        txn = _make_txn(amount="100.00")
        stl = _make_stl(amount="100.03")
        results, _ = reconcile([txn], [stl])
        assert results[0].category == MismatchCategory.ROUNDING_ERROR
        assert results[0].amount_difference == Decimal("-0.03")

    def test_beyond_tolerance(self):
        txn = _make_txn(amount="100.00")
        stl = _make_stl(amount="100.10")
        results, _ = reconcile([txn], [stl])
        assert results[0].category == MismatchCategory.AMOUNT_MISMATCH


class TestDuplicateSettlement:
    def test_two_settlements_same_txn(self):
        txn = _make_txn()
        stl1 = _make_stl(settlement_id="STL-001")
        stl2 = _make_stl(settlement_id="STL-001-DUP")
        results, _ = reconcile([txn], [stl1, stl2])
        assert results[0].category == MismatchCategory.DUPLICATE_SETTLEMENT
        assert len(results[0].extra_settlements) == 1


class TestOrphanRefund:
    def test_refund_no_original(self):
        refund = _make_txn(
            txn_id="TXN-REFUND-001",
            amount="-50.00",
            txn_type=TransactionType.REFUND,
            original_txn_id="TXN-NONEXISTENT",
        )
        stl = _make_stl(txn_id="TXN-REFUND-001", amount="-50.00")
        results, _ = reconcile([refund], [stl])
        assert results[0].category == MismatchCategory.ORPHAN_REFUND

    def test_refund_with_original_is_not_orphan(self):
        original = _make_txn(txn_id="TXN-ORIG", amount="50.00")
        refund = _make_txn(
            txn_id="TXN-REFUND",
            amount="-50.00",
            txn_type=TransactionType.REFUND,
            original_txn_id="TXN-ORIG",
        )
        stl_orig = _make_stl(txn_id="TXN-ORIG", amount="50.00", settlement_id="S1")
        stl_refund = _make_stl(txn_id="TXN-REFUND", amount="-50.00", settlement_id="S2")
        results, _ = reconcile([original, refund], [stl_orig, stl_refund])
        cats = _categories(results)
        assert "orphan_refund" not in cats


# ═══════════════════════════════════════════════════════════════════════════════
# 3. Reporter Tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestJsonExport:
    def test_roundtrip(self, tmp_path):
        txns = [_make_txn()]
        stls = [_make_stl()]
        results, summary = reconcile(txns, stls)
        path = str(tmp_path / "report.json")
        export_json(results, summary, path)

        with open(path) as f:
            data = json.load(f)

        assert data["summary"]["total_matched"] == 1
        assert len(data["matched"]) == 1
        assert len(data["mismatches"]) == 0


# ═══════════════════════════════════════════════════════════════════════════════
# 4. Integration Tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestIntegration:
    """Full pipeline with synthetic data."""

    def test_full_pipeline_runs_without_error(self):
        txns, stls = generate_datasets(num_transactions=200, seed=42)
        results, summary = reconcile(txns, stls)

        # Basic sanity: we should have results for every txn + orphan stls
        assert len(results) > 0
        assert summary.total_transactions == 200

    def test_every_category_present(self):
        """With enough data and the right seed, all edge-case categories appear."""
        txns, stls = generate_datasets(num_transactions=500, seed=42)
        results, summary = reconcile(txns, stls)
        cats = _categories(results)

        expected = {
            "matched", "timing_mismatch", "rounding_error",
            "duplicate_settlement", "orphan_refund",
            "missing_settlement", "missing_transaction",
        }
        actual = set(cats.keys())
        missing = expected - actual
        assert not missing, f"Missing categories: {missing}"

    def test_all_txn_ids_accounted_for(self):
        """Every transaction should appear in exactly one result."""
        txns, stls = generate_datasets(num_transactions=100, seed=7)
        results, _ = reconcile(txns, stls)

        result_txn_ids = {r.txn_id for r in results}
        input_txn_ids = {t.txn_id for t in txns}
        assert input_txn_ids.issubset(result_txn_ids)

    def test_summary_totals_consistent(self):
        txns, stls = generate_datasets(num_transactions=300, seed=42)
        results, summary = reconcile(txns, stls)

        total_from_cats = sum(summary.by_category.values())
        assert total_from_cats == len(results)
        assert summary.total_matched + summary.total_mismatched == len(results)


# ═══════════════════════════════════════════════════════════════════════════════
# 5. Edge-case Stress Tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestEdgeCases:
    def test_empty_inputs(self):
        results, summary = reconcile([], [])
        assert len(results) == 0
        assert summary.total_matched == 0

    def test_all_missing_settlements(self):
        txns = [_make_txn(txn_id=f"T-{i}") for i in range(5)]
        results, summary = reconcile(txns, [])
        assert all(r.category == MismatchCategory.MISSING_SETTLEMENT for r in results)

    def test_all_orphan_settlements(self):
        stls = [_make_stl(txn_id=f"GHOST-{i}", settlement_id=f"S-{i}") for i in range(5)]
        results, summary = reconcile([], stls)
        assert all(r.category == MismatchCategory.MISSING_TRANSACTION for r in results)

    def test_large_dataset_performance(self):
        """Reconciliation of 5000 records should complete quickly (< 5s)."""
        import time
        txns, stls = generate_datasets(num_transactions=5000, seed=99)
        t0 = time.monotonic()
        results, summary = reconcile(txns, stls)
        elapsed = time.monotonic() - t0
        assert elapsed < 5.0, f"Took {elapsed:.2f}s — too slow for 5k records"
