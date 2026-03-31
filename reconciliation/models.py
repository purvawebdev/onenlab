"""
Domain models used across the reconciliation pipeline.

Design decisions
----------------
* We use ``Decimal`` for all monetary values to avoid IEEE-754 floating-point
  surprises — the very kind of rounding error this system is designed to catch.
* Dataclasses give us free ``__eq__``, ``__repr__``, and immutability (frozen).
* Enums make mismatch categories machine-readable for downstream consumers.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Optional


# ── Enums ────────────────────────────────────────────────────────────────────

class TransactionType(enum.Enum):
    PAYMENT = "payment"
    REFUND = "refund"


class MismatchCategory(enum.Enum):
    """Every discrepancy the engine can identify."""
    MATCHED = "matched"                          # clean 1-to-1 match
    TIMING_MISMATCH = "timing_mismatch"          # settled in a different month
    ROUNDING_ERROR = "rounding_error"            # amounts differ within tolerance
    DUPLICATE_SETTLEMENT = "duplicate_settlement" # >1 settlement for same txn
    ORPHAN_REFUND = "orphan_refund"              # refund with no original txn
    MISSING_SETTLEMENT = "missing_settlement"    # txn exists, no settlement
    MISSING_TRANSACTION = "missing_transaction"  # settlement exists, no txn
    AMOUNT_MISMATCH = "amount_mismatch"          # amounts differ beyond tolerance


# ── Core data models ─────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Transaction:
    """A payment or refund recorded instantly by the payments platform."""
    txn_id: str
    merchant_id: str
    amount: Decimal           # positive for payments, negative for refunds
    currency: str
    txn_type: TransactionType
    timestamp: datetime
    customer_ref: str
    original_txn_id: Optional[str] = None  # set only for refunds


@dataclass(frozen=True)
class Settlement:
    """A bank settlement record that arrives in batches 1–2 days later."""
    settlement_id: str
    txn_id: str               # references Transaction.txn_id
    amount: Decimal
    currency: str
    settled_date: date
    bank_ref: str


# ── Reconciliation results ──────────────────────────────────────────────────

@dataclass
class MatchResult:
    """One row in the reconciliation output."""
    txn_id: str
    category: MismatchCategory
    transaction: Optional[Transaction] = None
    settlement: Optional[Settlement] = None
    # for duplicates, we may have multiple settlements
    extra_settlements: list[Settlement] = field(default_factory=list)
    amount_difference: Decimal = Decimal("0")
    notes: str = ""

    def to_dict(self) -> dict:
        """Serialize to a JSON-safe dictionary."""
        return {
            "txn_id": self.txn_id,
            "category": self.category.value,
            "txn_amount": str(self.transaction.amount) if self.transaction else None,
            "settlement_amount": str(self.settlement.amount) if self.settlement else None,
            "amount_difference": str(self.amount_difference),
            "notes": self.notes,
            "txn_timestamp": (
                self.transaction.timestamp.isoformat() if self.transaction else None
            ),
            "settlement_date": (
                self.settlement.settled_date.isoformat() if self.settlement else None
            ),
        }


@dataclass
class ReconciliationSummary:
    """Aggregate metrics for a reconciliation run."""
    total_transactions: int = 0
    total_settlements: int = 0
    total_matched: int = 0
    total_mismatched: int = 0
    by_category: dict[str, int] = field(default_factory=dict)
    total_txn_amount: Decimal = Decimal("0")
    total_settlement_amount: Decimal = Decimal("0")
    net_discrepancy: Decimal = Decimal("0")
    matched_amount: Decimal = Decimal("0")  # Amount of matched transactions
    unmatched_amount: Decimal = Decimal("0")  # Amount of unmatched transactions

    @property
    def total_amount(self) -> Decimal:
        """Total amount across all transactions."""
        return self.total_txn_amount

    @property
    def total_unmatched(self) -> int:
        """Alias for total_mismatched for compatibility."""
        return self.total_mismatched

    def to_dict(self) -> dict:
        return {
            "total_transactions": self.total_transactions,
            "total_settlements": self.total_settlements,
            "total_matched": self.total_matched,
            "total_mismatched": self.total_mismatched,
            "total_unmatched": self.total_unmatched,
            "by_category": self.by_category,
            "total_txn_amount": str(self.total_txn_amount),
            "total_settlement_amount": str(self.total_settlement_amount),
            "net_discrepancy": str(self.net_discrepancy),
            "matched_amount": str(self.matched_amount),
            "unmatched_amount": str(self.unmatched_amount),
            "total_amount": str(self.total_amount),
        }
