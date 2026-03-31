#!/bin/bash
# Financial Reconciliation System - Setup Script for Linux/macOS

echo ""
echo "========================================"
echo "Financial Reconciliation System Setup"
echo "========================================"
echo ""

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed"
    echo "Please install Python 3.8+ from https://www.python.org/"
    exit 1
fi

echo "[1/5] Checking Python installation..."
python3 --version

echo ""
echo "[2/5] Creating virtual environment..."
python3 -m venv venv

echo ""
echo "[3/5] Activating virtual environment..."
source venv/bin/activate

echo ""
echo "[4/5] Installing dependencies..."
pip install -r requirements.txt

echo ""
echo "[5/5] Setup complete!"
echo ""
echo "========================================"
echo "Choose how to start the application:"
echo "========================================"
echo ""
echo "Option 1: Streamlit Web App (Recommended)"
echo "  streamlit run streamlit_app.py"
echo ""
echo "Option 2: FastAPI Server"
echo "  uvicorn api:app --reload"
echo ""
echo "Option 3: Both (in separate terminals)"
echo "  Terminal 1: streamlit run streamlit_app.py"
echo "  Terminal 2: uvicorn api:app --reload"
echo ""
echo "Option 4: Docker (both services)"
echo "  docker-compose up --build"
echo ""
echo "For detailed instructions, see:"
echo "  - QUICK_START.md (5-minute setup)"
echo "  - WEB_APP_GUIDE.md (Complete guide)"
echo "  - DEPLOYMENT_GUIDE.md (Production)"
echo ""
