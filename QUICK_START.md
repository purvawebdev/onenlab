# Quick Start Guide - Financial Reconciliation System

## 30-Second Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run Streamlit Web App (Option A)
streamlit run streamlit_app.py

# 3. OR Run FastAPI Server (Option B)
uvicorn api:app --reload

# 4. Open browser
# Streamlit: http://localhost:8501
# API Docs: http://localhost:8000/docs
```

---

## Complete Setup (5 minutes)

### Prerequisites
- Python 3.8+
- pip
- Virtual environment (recommended)

### Step 1: Clone & Setup Environment

```bash
# Navigate to project
cd f:\project\onenlab

# Create virtual environment
python -m venv .venv

# Activate environment
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate
```

### Step 2: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 3: Choose Your Option

#### Option A: Streamlit Web Interface (Recommended for non-technical users)

```bash
streamlit run streamlit_app.py
```

Then:
1. Open `http://localhost:8501` in your browser
2. Select **"Generate Synthetic Data"** or upload CSV files
3. Click **"Run Reconciliation"**
4. View results and download reports

#### Option B: FastAPI REST Endpoint (For developers/automation)

```bash
uvicorn api:app --reload
```

Then:
1. Visit `http://localhost:8000/docs` for interactive API documentation
2. Use `/reconcile` endpoint with JSON payload
3. Or `/reconcile/csv` endpoint to upload CSV files

#### Option C: Both (Production setup with Docker)

```bash
docker-compose up --build
```

Then:
- Streamlit app: `http://localhost:8501`
- API docs: `http://localhost:8000/docs`

---

## Example Usage

### Via Web App (Streamlit)

1. **Start the app:**
   ```bash
   streamlit run streamlit_app.py
   ```

2. **In the sidebar:**
   - Select "Generate Synthetic Data"
   - Click "Generate Data"

3. **Main area:**
   - Click "Run Reconciliation"
   - View results in dashboard
   - Download JSON/CSV reports

### Via API (FastAPI)

#### Using cURL

```bash
# Start API
uvicorn api:app --reload

# In another terminal, test endpoint
curl -X POST http://localhost:8000/reconcile \
  -H "Content-Type: application/json" \
  -d '{
    "transactions": [
      {"txn_id": "TXN001", "merchant_id": "MER001", "amount": "100.00", 
       "currency": "USD", "txn_type": "payment", 
       "timestamp": "2026-03-15T10:30:00", "customer_ref": "CUST001"}
    ],
    "settlements": [
      {"settlement_id": "STL001", "txn_id": "TXN001", "amount": "100.00",
       "currency": "USD", "settled_date": "2026-03-16", "bank_ref": "BANK001"}
    ]
  }' | python -m json.tool
```

#### Using Python

```python
import requests
import json

api_url = "http://localhost:8000/reconcile"

data = {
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

response = requests.post(api_url, json=data)
result = response.json()
print(json.dumps(result, indent=2))
```

#### Using CSV Upload

```bash
# Create sample files first (or use test_data/sample_*.csv)

# Upload via API
curl -X POST http://localhost:8000/reconcile/csv \
  -F "transactions_file=@test_data/sample_transactions.csv" \
  -F "settlements_file=@test_data/sample_settlements.csv" | python -m json.tool
```

---

## Sample Data

### Quick Test Data (JSON)

```json
{
  "transactions": [
    {"txn_id": "T001", "merchant_id": "M001", "amount": "500.00", 
     "currency": "USD", "txn_type": "payment", 
     "timestamp": "2026-03-10T10:00:00", "customer_ref": "C001"},
    {"txn_id": "T002", "merchant_id": "M002", "amount": "250.00", 
     "currency": "USD", "txn_type": "payment", 
     "timestamp": "2026-03-15T14:30:00", "customer_ref": "C002"}
  ],
  "settlements": [
    {"settlement_id": "S001", "txn_id": "T001", "amount": "500.00", 
     "currency": "USD", "settled_date": "2026-03-11", "bank_ref": "B001"},
    {"settlement_id": "S002", "txn_id": "T002", "amount": "249.99", 
     "currency": "USD", "settled_date": "2026-03-16", "bank_ref": "B002"}
  ]
}
```

### CSV Files

See `test_data/sample_transactions.csv` and `test_data/sample_settlements.csv`

---

## Common Issues & Solutions

### Issue: "ModuleNotFoundError: No module named 'streamlit'"

**Solution:**
```bash
# Activate virtual environment first
.venv\Scripts\activate  # Windows

# Then install
pip install -r requirements.txt
```

### Issue: "Port 8501 is already in use"

**Solution:**
```bash
# Use different port
streamlit run streamlit_app.py --server.port 8502

# Or kill process on port 8501
# Windows:
netstat -ano | findstr :8501
taskkill /PID <PID> /F

# Linux/macOS:
lsof -ti:8501 | xargs kill -9
```

### Issue: "Port 8000 already in use" (API)

**Solution:**
```bash
# Use different port
uvicorn api:app --port 8001
```

### Issue: CSV parsing errors

**Solution:**
- Ensure CSV headers match exactly (case-sensitive)
- Check date format: `YYYY-MM-DD`
- Check timestamp format: `ISO 8601` (2026-03-15T10:30:00)
- Use UTF-8 encoding

---

## Next Steps

1. **Explore the Streamlit UI:** Generate synthetic data, see how reconciliation works
2. **Read the algorithm details:** See `Financial Reconciliation System Development.md`
3. **Try the API:** Use the `/docs` endpoint at `http://localhost:8000/docs`
4. **Integrate with your system:** Use the API endpoint in your pipelines
5. **Deploy to production:** See `DEPLOYMENT_GUIDE.md`

---

## Project Structure

```
onenlab/
├── streamlit_app.py          # Web UI
├── api.py                    # REST API
├── requirements.txt          # Python dependencies
├── reconciliation/
│   ├── engine.py            # Core reconciliation logic
│   ├── models.py            # Data models
│   ├── generator.py         # Synthetic data generation
│   ├── reporter.py          # Report formatting
│   ├── visualizer.py        # Charts & graphs
│   ├── config.py            # Configuration
│   └── tests/               # Unit tests
├── test_data/
│   ├── sample_transactions.csv
│   └── sample_settlements.csv
├── Dockerfile               # Docker image for Streamlit
├── Dockerfile.api           # Docker image for API
├── docker-compose.yml       # Run both services
├── WEB_APP_GUIDE.md        # Detailed documentation
└── DEPLOYMENT_GUIDE.md     # Production deployment
```

---

## Quick Reference Commands

```bash
# Development
streamlit run streamlit_app.py                    # Start Streamlit
uvicorn api:app --reload                         # Start API (auto-reload)
pytest reconciliation/tests/test_reconciliation.py # Run tests

# Production
streamlit run streamlit_app.py --logger.level=info
uvicorn api:app --host 0.0.0.0 --port 8000 --workers 4

# Docker
docker-compose up                                 # Run both services
docker-compose build                              # Rebuild images
docker-compose down                               # Stop services

# Testing
curl http://localhost:8000/health                # API health check
curl http://localhost:8501/_stcore/health        # Streamlit health check
```

---

## Support

For detailed information:
- **Web App**: See `WEB_APP_GUIDE.md`
- **Deployment**: See `DEPLOYMENT_GUIDE.md`
- **Algorithm**: See `Financial Reconciliation System Development.md`
- **API Docs**: Start API and visit `http://localhost:8000/docs`

Happy reconciling! 🎉
