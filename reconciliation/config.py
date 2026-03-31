"""
Tunable constants for the reconciliation engine.

All monetary thresholds are in the same currency unit as the transaction amounts.
"""

from decimal import Decimal
from datetime import date

# ── Reconciliation period ────────────────────────────────────────────────────
RECON_MONTH = 3          # March
RECON_YEAR = 2026
RECON_START = date(RECON_YEAR, RECON_MONTH, 1)
RECON_END = date(RECON_YEAR, RECON_MONTH, 31)

# ── Matching thresholds ──────────────────────────────────────────────────────
# Maximum absolute difference (in currency units) to classify as a rounding error
# rather than a genuine amount mismatch.
ROUNDING_TOLERANCE = Decimal("0.05")

# Maximum number of days a settlement can lag behind its transaction
# and still be considered a normal timing match.
MAX_SETTLEMENT_LAG_DAYS = 3

# ── Dataset generation ───────────────────────────────────────────────────────
NUM_TRANSACTIONS = 500
RANDOM_SEED = 42

# Percentages controlling edge-case injection (sum < 100; remainder = clean matches)
PCT_TIMING_MISMATCH = 5       # settle in the following month
PCT_ROUNDING_DIFF = 4         # ±0.01–0.04 rounding delta
PCT_DUPLICATE_SETTLEMENT = 3  # duplicate rows in settlements
PCT_ORPHAN_REFUND = 2         # refund with no matching original
PCT_MISSING_SETTLEMENT = 4    # transaction with no settlement at all
PCT_MISSING_TRANSACTION = 2   # settlement with no transaction

# ── Report output ────────────────────────────────────────────────────────────
REPORT_JSON_PATH = "reconciliation_report.json"
REPORT_CHART_PATH = "reconciliation_chart.png"
