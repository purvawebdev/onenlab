"""
FastAPI endpoint for programmatic access to the reconciliation engine.
Allows submitting transactions and settlements as JSON and receiving reconciliation results.

Deploy with: uvicorn api:app --reload --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional, List

from fastapi import FastAPI, HTTPException, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator
import json
import csv
from io import StringIO

from reconciliation.models import (
    Transaction,
    Settlement,
    TransactionType,
    MismatchCategory,
    MatchResult,
)
from reconciliation.engine import reconcile

# ──────────────────────────────────────────────────────────────────────────────
# Pydantic request/response models
# ──────────────────────────────────────────────────────────────────────────────


class TransactionRequest(BaseModel):
    """Incoming transaction record from API client."""
    txn_id: str = Field(..., description="Unique transaction identifier")
    merchant_id: str = Field(..., description="Merchant identifier")
    amount: str = Field(..., description="Transaction amount as string (to preserve precision)")
    currency: str = Field(default="USD", description="ISO 4217 currency code")
    txn_type: str = Field(default="payment", description="'payment' or 'refund'")
    timestamp: str = Field(..., description="ISO 8601 timestamp of transaction")
    customer_ref: str = Field(..., description="Customer reference")
    original_txn_id: Optional[str] = Field(None, description="Original transaction ID (for refunds)")

    @field_validator('txn_type')
    @classmethod
    def validate_txn_type(cls, v: str) -> str:
        if v.lower() not in ["payment", "refund"]:
            raise ValueError("txn_type must be 'payment' or 'refund'")
        return v.lower()

    def to_domain(self) -> Transaction:
        """Convert API request to domain model."""
        return Transaction(
            txn_id=self.txn_id,
            merchant_id=self.merchant_id,
            amount=Decimal(self.amount),
            currency=self.currency,
            txn_type=TransactionType.PAYMENT if self.txn_type == "payment" else TransactionType.REFUND,
            timestamp=datetime.fromisoformat(self.timestamp),
            customer_ref=self.customer_ref,
            original_txn_id=self.original_txn_id,
        )


class SettlementRequest(BaseModel):
    """Incoming settlement record from API client."""
    settlement_id: str = Field(..., description="Unique settlement identifier")
    txn_id: str = Field(..., description="Transaction ID being settled")
    amount: str = Field(..., description="Settlement amount as string")
    currency: str = Field(default="USD", description="ISO 4217 currency code")
    settled_date: str = Field(..., description="YYYY-MM-DD settlement date")
    bank_ref: str = Field(..., description="Bank reference number")

    def to_domain(self) -> Settlement:
        """Convert API request to domain model."""
        return Settlement(
            settlement_id=self.settlement_id,
            txn_id=self.txn_id,
            amount=Decimal(self.amount),
            currency=self.currency,
            settled_date=date.fromisoformat(self.settled_date),
            bank_ref=self.bank_ref,
        )


class MatchResultResponse(BaseModel):
    """Outgoing match result."""
    txn_id: str
    category: str
    has_transaction: bool
    has_settlement: bool
    amount_difference: str
    notes: str

    @staticmethod
    def from_match_result(match: MatchResult) -> "MatchResultResponse":
        return MatchResultResponse(
            txn_id=match.txn_id,
            category=match.category.value,
            has_transaction=match.transaction is not None,
            has_settlement=match.settlement is not None,
            amount_difference=str(match.amount_difference),
            notes=match.notes,
        )


class ReconciliationSummaryResponse(BaseModel):
    """Summary of reconciliation results."""
    total_transactions: int
    total_settlements: int
    total_matched: int
    total_unmatched: int
    
    matched_amount: str
    unmatched_amount: str
    total_amount: str
    
    by_category: dict[str, int]


class ReconciliationRequest(BaseModel):
    """Full reconciliation request payload."""
    transactions: List[TransactionRequest] = Field(..., description="List of transactions")
    settlements: List[SettlementRequest] = Field(..., description="List of settlements")


class ReconciliationResponse(BaseModel):
    """Full reconciliation response."""
    results: List[MatchResultResponse]
    summary: ReconciliationSummaryResponse


# ──────────────────────────────────────────────────────────────────────────────
# FastAPI application setup
# ──────────────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Financial Reconciliation API",
    description="Reconciliation engine for matching transactions to bank settlements",
    version="1.0.0",
)

# CORS middleware to allow web app and other clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ──────────────────────────────────────────────────────────────────────────────
# Endpoints
# ──────────────────────────────────────────────────────────────────────────────


@app.get("/health")
async def health_check() -> dict:
    """Health check endpoint."""
    return {"status": "ok", "service": "reconciliation-api"}


@app.post("/reconcile")
async def reconcile_endpoint(request: ReconciliationRequest) -> ReconciliationResponse:
    """
    Reconcile transactions against settlements.

    **Request body:**
    - `transactions`: List of transaction objects
    - `settlements`: List of settlement objects

    **Response:**
    - `results`: List of match results with categories
    - `summary`: Aggregate statistics

    **Example request:**
    ```json
    {
      "transactions": [
        {
          "txn_id": "TXN001",
          "merchant_id": "MER001",
          "amount": "100.00",
          "currency": "USD",
          "txn_type": "payment",
          "timestamp": "2026-03-15T10:30:00",
          "customer_ref": "CUST001"
        }
      ],
      "settlements": [
        {
          "settlement_id": "STL001",
          "txn_id": "TXN001",
          "amount": "100.00",
          "currency": "USD",
          "settled_date": "2026-03-16",
          "bank_ref": "BANK001"
        }
      ]
    }
    ```
    """
    try:
        # Convert API models to domain models
        transactions = [t.to_domain() for t in request.transactions]
        settlements = [s.to_domain() for s in request.settlements]

        # Run reconciliation
        results, summary = reconcile(transactions, settlements)

        # Convert to response models
        results_response = [MatchResultResponse.from_match_result(r) for r in results]
        
        summary_response = ReconciliationSummaryResponse(
            total_transactions=summary.total_transactions,
            total_settlements=summary.total_settlements,
            total_matched=summary.total_matched,
            total_unmatched=summary.total_unmatched,
            matched_amount=str(summary.matched_amount),
            unmatched_amount=str(summary.unmatched_amount),
            total_amount=str(summary.total_amount),
            by_category=summary.by_category,
        )

        return ReconciliationResponse(results=results_response, summary=summary_response)

    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Reconciliation failed: {str(e)}")


@app.post("/reconcile/csv")
async def reconcile_csv(
    transactions_file: UploadFile = File(...),
    settlements_file: UploadFile = File(...),
) -> ReconciliationResponse:
    """
    Reconcile transactions and settlements from CSV files.

    **Files:**
    - `transactions_file`: CSV with columns: txn_id, merchant_id, amount, currency, txn_type, timestamp, customer_ref, original_txn_id
    - `settlements_file`: CSV with columns: settlement_id, txn_id, amount, currency, settled_date, bank_ref

    **CSV Example (transactions):**
    ```
    txn_id,merchant_id,amount,currency,txn_type,timestamp,customer_ref,original_txn_id
    TXN001,MER001,100.00,USD,payment,2026-03-15T10:30:00,CUST001,
    TXN002,MER001,50.00,USD,refund,2026-03-16T11:00:00,CUST001,TXN001
    ```
    """
    try:
        # Read transactions CSV
        txn_content = await transactions_file.read()
        txn_reader = csv.DictReader(StringIO(txn_content.decode('utf-8')))
        txn_requests = [TransactionRequest(**row) for row in txn_reader]

        # Read settlements CSV
        stl_content = await settlements_file.read()
        stl_reader = csv.DictReader(StringIO(stl_content.decode('utf-8')))
        stl_requests = [SettlementRequest(**row) for row in stl_reader]

        # Create request and process
        request = ReconciliationRequest(
            transactions=txn_requests,
            settlements=stl_requests,
        )

        return await reconcile_endpoint(request)

    except Exception as e:
        raise HTTPException(status_code=400, detail=f"CSV processing failed: {str(e)}")


@app.get("/docs")
async def openapi_docs() -> dict:
    """API documentation redirect."""
    return {"message": "Visit /docs for interactive API documentation"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
