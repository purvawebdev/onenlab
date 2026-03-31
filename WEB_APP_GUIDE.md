# Financial Reconciliation System - Web Application Guide

## Overview

This document covers the web application and API components of the Financial Reconciliation System.

## Components

### 1. **Streamlit Web Application** (`streamlit_app.py`)
Interactive web interface for data input, reconciliation, and visualization.

### 2. **FastAPI REST Endpoint** (`api.py`)
Programmatic API for automated reconciliation workflows.

### 3. **Python Backend** (`reconciliation/`)
Core reconciliation engine and utilities.

---

## Installation

### Prerequisites
- Python 3.8+
- pip package manager

### Setup

```bash
# Clone or navigate to project directory
cd f:\project\onenlab

# Create virtual environment (optional but recommended)
python -m venv .venv

# Activate virtual environment
# On Windows:
.venv\Scripts\activate
# On Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

## Running the Streamlit Web Application

### Start the Application

```bash
streamlit run streamlit_app.py
```

The application will open in your default browser at `http://localhost:8501`

### Features

#### 1. **Data Input** (Three Methods)

**a) Generate Synthetic Data**
- Creates realistic test datasets with edge cases
- Configurable number of transactions
- Includes: timing mismatches, rounding errors, duplicates, orphan refunds, missing settlements

**b) Upload CSV Files**
- Load transactions and settlements from CSV files
- Required columns for transactions: `txn_id`, `merchant_id`, `amount`, `currency`, `txn_type`, `timestamp`, `customer_ref`
- Required columns for settlements: `settlement_id`, `txn_id`, `amount`, `currency`, `settled_date`, `bank_ref`

**c) Manual JSON Entry**
- Paste JSON arrays directly
- Useful for testing specific scenarios

#### 2. **Reconciliation Process**

1. Select data source and load transactions + settlements
2. Click "Run Reconciliation" button
3. System analyzes all transactions and settlements
4. Categorizes discrepancies automatically

#### 3. **Results Visualization**

- **Summary Metrics**: Total transactions, settlements, matched/unmatched counts
- **Financial Summary**: Matched amount, unmatched amount, total
- **Category Breakdown**: Bar chart of mismatch types
- **Detailed Results Table**: Filterable by category with full details
- **Export Options**: JSON, CSV downloads

#### 4. **Export Options**

- **JSON Report**: Complete reconciliation results with summary
- **CSV Results**: Tabular format for Excel/analysis
- **API Export**: Send results to API endpoint

---

## Running the FastAPI Server

### Start the API

```bash
# Basic startup
uvicorn api:app --reload

# Custom host/port
uvicorn api:app --host 0.0.0.0 --port 8000

# Production mode (no auto-reload)
uvicorn api:app --host 0.0.0.0 --port 8000 --workers 4
```

### API Endpoints

#### Health Check
```
GET /health
```

Response:
```json
{
  "status": "ok",
  "service": "reconciliation-api"
}
```

#### Reconciliation
```
POST /reconcile
Content-Type: application/json
```

Request body:
```json
{
  "transactions": [
    {
      "txn_id": "TXN001",
      "merchant_id": "MER001",
      "amount": "100.50",
      "currency": "USD",
      "txn_type": "payment",
      "timestamp": "2026-03-15T10:30:00",
      "customer_ref": "CUST001",
      "original_txn_id": null
    }
  ],
  "settlements": [
    {
      "settlement_id": "STL001",
      "txn_id": "TXN001",
      "amount": "100.50",
      "currency": "USD",
      "settled_date": "2026-03-16",
      "bank_ref": "BANK001"
    }
  ]
}
```

Response:
```json
{
  "results": [
    {
      "txn_id": "TXN001",
      "category": "matched",
      "has_transaction": true,
      "has_settlement": true,
      "amount_difference": "0.00",
      "notes": ""
    }
  ],
  "summary": {
    "total_transactions": 1,
    "total_settlements": 1,
    "total_matched": 1,
    "total_unmatched": 0,
    "matched_amount": "100.50",
    "unmatched_amount": "0.00",
    "total_amount": "100.50",
    "by_category": {
      "matched": 1
    }
  }
}
```

#### CSV Upload
```
POST /reconcile/csv
Content-Type: multipart/form-data
```

Parameters:
- `transactions_file`: CSV file with transactions
- `settlements_file`: CSV file with settlements

Response: Same as `/reconcile` endpoint

#### API Documentation
```
GET /docs
GET /redoc  # Alternative documentation
```

Interactive documentation available at http://localhost:8000/docs

---

## API Usage Examples

### Using cURL

```bash
# Health check
curl http://localhost:8000/health

# Reconciliation request
curl -X POST http://localhost:8000/reconcile \
  -H "Content-Type: application/json" \
  -d @request.json
```

### Using Python Requests

```python
import requests
import json

# API endpoint
url = "http://localhost:8000/reconcile"

# Prepare data
payload = {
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

# Send request
response = requests.post(url, json=payload)

# Parse results
results = response.json()
print(json.dumps(results, indent=2))
```

### Using JavaScript/Fetch

```javascript
const url = 'http://localhost:8000/reconcile';

const payload = {
    transactions: [
        {
            txn_id: "TXN001",
            merchant_id: "MER001",
            amount: "100.00",
            currency: "USD",
            txn_type: "payment",
            timestamp: "2026-03-15T10:30:00",
            customer_ref: "CUST001"
        }
    ],
    settlements: [
        {
            settlement_id: "STL001",
            txn_id: "TXN001",
            amount: "100.00",
            currency: "USD",
            settled_date: "2026-03-16",
            bank_ref: "BANK001"
        }
    ]
};

fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
})
.then(r => r.json())
.then(data => console.log(JSON.stringify(data, null, 2)))
.catch(err => console.error('Error:', err));
```

---

## CSV File Format

### Transactions CSV

```csv
txn_id,merchant_id,amount,currency,txn_type,timestamp,customer_ref,original_txn_id
TXN001,MER001,100.50,USD,payment,2026-03-15T10:30:00,CUST001,
TXN002,MER001,50.25,USD,refund,2026-03-16T11:00:00,CUST001,TXN001
TXN003,MER002,200.00,USD,payment,2026-03-17T14:15:00,CUST002,
```

**Required Columns:**
- `txn_id`: Unique transaction identifier
- `merchant_id`: Merchant identifier
- `amount`: Transaction amount (positive for payments, negative for refunds)
- `currency`: ISO 4217 currency code
- `txn_type`: Either "payment" or "refund"
- `timestamp`: ISO 8601 timestamp
- `customer_ref`: Customer reference

**Optional Columns:**
- `original_txn_id`: For refunds, references the original transaction ID

### Settlements CSV

```csv
settlement_id,txn_id,amount,currency,settled_date,bank_ref
STL001,TXN001,100.50,USD,2026-03-16,BANK001
STL002,TXN002,50.25,USD,2026-03-17,BANK002
STL003,TXN003,200.00,USD,2026-03-18,BANK003
```

**Required Columns:**
- `settlement_id`: Unique settlement identifier
- `txn_id`: Transaction ID being settled
- `amount`: Settlement amount
- `currency`: ISO 4217 currency code
- `settled_date`: Settlement date (YYYY-MM-DD)
- `bank_ref`: Bank reference number

---

## Deployment

### Streamlit Cloud

1. Push code to GitHub
2. Visit [Streamlit Cloud](https://streamlit.io/cloud)
3. Connect repository and deploy

```bash
# Sample deployment
streamlit run streamlit_app.py --logger.level=info
```

### Docker Deployment

Create `Dockerfile`:
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

EXPOSE 8501
EXPOSE 8000

CMD streamlit run streamlit_app.py --server.port=8501 --server.address=0.0.0.0
```

Build and run:
```bash
docker build -t reconciliation-app .
docker run -p 8501:8501 -p 8000:8000 reconciliation-app
```

### Heroku Deployment

1. Create `Procfile`:
```
web: uvicorn api:app --host 0.0.0.0 --port $PORT
web: streamlit run streamlit_app.py --server.port $PORT --server.address 0.0.0.0
```

2. Deploy:
```bash
heroku login
heroku create your-app-name
git push heroku main
```

### AWS Lambda + API Gateway

Can be deployed using AWS Chalice or Zappa.

---

## Configuration

Update `reconciliation/config.py` to customize:

- **RECON_MONTH/YEAR**: Reconciliation period
- **ROUNDING_TOLERANCE**: Maximum amount difference for rounding errors
- **MAX_SETTLEMENT_LAG_DAYS**: Maximum days between transaction and settlement
- **Dataset generation percentages**: Adjust edge case distribution

---

## Troubleshooting

### Issue: Module not found errors
```bash
# Ensure virtual environment is activated
source .venv/bin/activate  # Linux/macOS
.venv\Scripts\activate     # Windows

# Reinstall dependencies
pip install -r requirements.txt
```

### Issue: Port already in use
```bash
# Change port
streamlit run streamlit_app.py --server.port 8502
uvicorn api:app --port 8001
```

### Issue: CSV parsing errors
- Ensure CSV headers match exactly (case-sensitive)
- Check date format: `YYYY-MM-DD` for dates, `ISO 8601` for timestamps
- Use UTF-8 encoding for CSV files

### Issue: Date/Time parsing errors
- Use ISO 8601 format: `2026-03-15T10:30:00`
- For dates use: `2026-03-15`

---

## Performance Considerations

- **Large datasets**: For >10K transactions, batch processing recommended
- **API timeout**: Configure based on dataset size
- **Memory**: Streamlit loads full dataset in memory
- **Database**: For production, integrate with PostgreSQL/MongoDB

---

## Security

- **Production**: Use HTTPS/TLS
- **CORS**: Configure allowed origins in API
- **Authentication**: Consider adding API key authentication
- **Rate limiting**: Implement for production APIs
- **Data sensitivity**: Don't store sensitive data in logs

---

## Next Steps

1. Run `pip install -r requirements.txt`
2. Start with Streamlit: `streamlit run streamlit_app.py`
3. Or start API: `uvicorn api:app --reload`
4. Try example CSV files in `test_data/` directory
5. Read the main README for algorithm details
