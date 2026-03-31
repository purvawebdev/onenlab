"""
Synthetic dataset generator with deterministic, seeded edge-case injection.

The generator creates a baseline of *clean* transaction–settlement pairs, then
deliberately injects each edge-case category at the percentages defined in
``config.py``.  Because we use a seeded PRNG, every run produces identical data,
which is crucial for reproducible debugging and regression testing.

Edge cases injected
-------------------
1. **Timing mismatch** — settlement date falls in the following month.
2. **Rounding difference** — settlement amount differs by ±0.01–0.04.
3. **Duplicate settlement** — two settlement rows for the same txn_id.
4. **Orphan refund** — a refund whose ``original_txn_id`` doesn't exist.
5. **Missing settlement** — transaction with no settlement at all.
6. **Missing transaction** — settlement with no transaction.
"""

from __future__ import annotations

import random
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Tuple, List

from reconciliation.models import Transaction, TransactionType, Settlement
from reconciliation import config


def _random_amount(rng: random.Random) -> Decimal:
    """Return a realistic payment amount between 5.00 and 5000.00."""
    raw = rng.uniform(5.0, 5000.0)
    return Decimal(str(raw)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _random_datetime(rng: random.Random, start: date, end: date) -> datetime:
    """Return a random datetime between *start* and *end* (inclusive)."""
    delta = (end - start).days
    random_day = start + timedelta(days=rng.randint(0, delta))
    hour, minute, second = rng.randint(0, 23), rng.randint(0, 59), rng.randint(0, 59)
    return datetime(random_day.year, random_day.month, random_day.day,
                    hour, minute, second)


def _settle_date(txn_dt: datetime, rng: random.Random, force_next_month: bool = False) -> date:
    """Settlement date: normally T+1 or T+2; optionally forced into next month."""
    lag = rng.choice([1, 2])
    base = txn_dt.date() + timedelta(days=lag)
    if force_next_month:
        # Push into the 1st–3rd of the following month
        if base.month == 12:
            return date(base.year + 1, 1, rng.randint(1, 3))
        return date(base.year, base.month + 1, rng.randint(1, 3))
    return base


def _merchant_id(rng: random.Random) -> str:
    return f"MERCH-{rng.randint(1000, 9999)}"


def _customer_ref(rng: random.Random) -> str:
    return f"CUST-{rng.randint(100000, 999999)}"


def _bank_ref(rng: random.Random) -> str:
    return f"BANK-{uuid.UUID(int=rng.getrandbits(128)).hex[:12].upper()}"


# ── Public API ───────────────────────────────────────────────────────────────

def generate_datasets(
    num_transactions: int = config.NUM_TRANSACTIONS,
    seed: int = config.RANDOM_SEED,
) -> Tuple[List[Transaction], List[Settlement]]:
    """
    Generate synthetic transactions and settlements with seeded edge cases.

    Returns
    -------
    transactions : list[Transaction]
    settlements  : list[Settlement]
    """
    rng = random.Random(seed)

    transactions: List[Transaction] = []
    settlements: List[Settlement] = []

    # ── Allocate edge-case slots ─────────────────────────────────────────
    indices = list(range(num_transactions))
    rng.shuffle(indices)

    def _take(pct: int) -> set[int]:
        count = max(1, int(num_transactions * pct / 100))
        taken = set(indices[:count])
        del indices[:count]
        return taken

    timing_idx = _take(config.PCT_TIMING_MISMATCH)
    rounding_idx = _take(config.PCT_ROUNDING_DIFF)
    duplicate_idx = _take(config.PCT_DUPLICATE_SETTLEMENT)
    orphan_refund_idx = _take(config.PCT_ORPHAN_REFUND)
    missing_settlement_idx = _take(config.PCT_MISSING_SETTLEMENT)
    missing_transaction_idx = _take(config.PCT_MISSING_TRANSACTION)
    # Remaining indices → clean matches

    for i in range(num_transactions):
        txn_id = f"TXN-{i + 1:06d}"
        merchant = _merchant_id(rng)
        amount = _random_amount(rng)
        currency = "USD"
        ts = _random_datetime(rng, config.RECON_START, config.RECON_END)
        cust = _customer_ref(rng)

        # ── Orphan refund ────────────────────────────────────────────────
        if i in orphan_refund_idx:
            txn = Transaction(
                txn_id=txn_id,
                merchant_id=merchant,
                amount=-amount,
                currency=currency,
                txn_type=TransactionType.REFUND,
                timestamp=ts,
                customer_ref=cust,
                original_txn_id=f"TXN-GHOST-{rng.randint(90000, 99999)}",
            )
            transactions.append(txn)
            # Orphan refunds *do* get a settlement (the bank processed the refund)
            stl_date = _settle_date(ts, rng)
            settlements.append(Settlement(
                settlement_id=f"STL-{i + 1:06d}",
                txn_id=txn_id,
                amount=-amount,
                currency=currency,
                settled_date=stl_date,
                bank_ref=_bank_ref(rng),
            ))
            continue

        # ── Regular payment ──────────────────────────────────────────────
        txn = Transaction(
            txn_id=txn_id,
            merchant_id=merchant,
            amount=amount,
            currency=currency,
            txn_type=TransactionType.PAYMENT,
            timestamp=ts,
            customer_ref=cust,
        )
        transactions.append(txn)

        # Missing settlement — no settlement row at all
        if i in missing_settlement_idx:
            continue

        # Missing transaction — we will add a settlement with no transaction
        if i in missing_transaction_idx:
            ghost_txn_id = f"TXN-ORPHAN-{rng.randint(80000, 89999)}"
            stl_date = _settle_date(ts, rng)
            settlements.append(Settlement(
                settlement_id=f"STL-{i + 1:06d}",
                txn_id=ghost_txn_id,
                amount=amount,
                currency=currency,
                settled_date=stl_date,
                bank_ref=_bank_ref(rng),
            ))
            # Also give the real txn a settlement so it doesn't double-count
            settlements.append(Settlement(
                settlement_id=f"STL-{i + 1:06d}-A",
                txn_id=txn_id,
                amount=amount,
                currency=currency,
                settled_date=stl_date,
                bank_ref=_bank_ref(rng),
            ))
            continue

        # ── Timing mismatch ──────────────────────────────────────────────
        force_next = i in timing_idx

        # ── Rounding difference ──────────────────────────────────────────
        stl_amount = amount
        if i in rounding_idx:
            delta = Decimal(str(rng.choice([0.01, -0.01, 0.02, -0.02, 0.03, -0.03, 0.04, -0.04])))
            stl_amount = amount + delta

        stl_date = _settle_date(ts, rng, force_next_month=force_next)

        settlement = Settlement(
            settlement_id=f"STL-{i + 1:06d}",
            txn_id=txn_id,
            amount=stl_amount,
            currency=currency,
            settled_date=stl_date,
            bank_ref=_bank_ref(rng),
        )
        settlements.append(settlement)

        # ── Duplicate settlement ─────────────────────────────────────────
        if i in duplicate_idx:
            dup = Settlement(
                settlement_id=f"STL-{i + 1:06d}-DUP",
                txn_id=txn_id,
                amount=stl_amount,
                currency=currency,
                settled_date=stl_date,
                bank_ref=_bank_ref(rng),
            )
            settlements.append(dup)

    return transactions, settlements
