# Financial Reconciliation System

A production-quality reconciliation engine that matches payment transactions against
bank settlements and categorizes discrepancies.

## Architecture

```
reconciliation/
├── models.py          # Data models (Transaction, Settlement, MatchResult)
├── generator.py       # Synthetic dataset generation with seeded edge cases
├── engine.py          # Core reconciliation matching engine
├── reporter.py        # Report generation (console tables, JSON, summary metrics)
├── visualizer.py      # matplotlib charts for discrepancy analysis
├── config.py          # Tunable thresholds and constants
├── main.py            # CLI entry point
└── tests/
    └── test_reconciliation.py  # Comprehensive test suite
```

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run the full reconciliation pipeline
python -m reconciliation.main

# Run tests
python -m pytest reconciliation/tests/ -v
```

## Assumptions

See `ASSUMPTIONS.md` for a full list of stated assumptions.

## Limitations & Improvements

See `LIMITATIONS.md` for production considerations and suggested improvements.
