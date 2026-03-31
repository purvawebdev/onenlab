"""
Streamlit web application for the Financial Reconciliation System.
Provides an interactive UI for uploading datasets, running reconciliation, and visualizing results.

Run with: streamlit run streamlit_app.py
"""

from __future__ import annotations

import streamlit as st
import pandas as pd
import json
from datetime import datetime, date
from decimal import Decimal
from io import StringIO, BytesIO
import requests

from reconciliation.generator import generate_datasets
from reconciliation.engine import reconcile
from reconciliation.visualizer import generate_chart
from reconciliation.models import (
    Transaction,
    Settlement,
    TransactionType,
    MismatchCategory,
)
from reconciliation import config


# ──────────────────────────────────────────────────────────────────────────────
# Page configuration
# ──────────────────────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Financial Reconciliation System",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
    <style>
    .metric-card {
        background-color: #f0f2f6;
        padding: 20px;
        border-radius: 5px;
        margin: 10px 0;
    }
    .matched {
        background-color: #d4edda;
    }
    .unmatched {
        background-color: #f8d7da;
    }
    </style>
    """, unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────────────────────
# Session state initialization
# ──────────────────────────────────────────────────────────────────────────────

if "transactions" not in st.session_state:
    st.session_state.transactions = []
if "settlements" not in st.session_state:
    st.session_state.settlements = []
if "results" not in st.session_state:
    st.session_state.results = None
if "summary" not in st.session_state:
    st.session_state.summary = None


# ──────────────────────────────────────────────────────────────────────────────
# Helper functions
# ──────────────────────────────────────────────────────────────────────────────

def parse_transactions_csv(csv_text: str) -> list:
    """Parse transactions from CSV format."""
    try:
        df = pd.read_csv(StringIO(csv_text))
        transactions = []
        
        for _, row in df.iterrows():
            txn = Transaction(
                txn_id=str(row['txn_id']),
                merchant_id=str(row['merchant_id']),
                amount=Decimal(str(row['amount'])),
                currency=str(row.get('currency', 'USD')),
                txn_type=TransactionType.PAYMENT if str(row['txn_type']).lower() == 'payment' else TransactionType.REFUND,
                timestamp=pd.to_datetime(row['timestamp']),
                customer_ref=str(row['customer_ref']),
                original_txn_id=str(row['original_txn_id']) if pd.notna(row.get('original_txn_id')) else None,
            )
            transactions.append(txn)
        
        return transactions
    except Exception as e:
        st.error(f"Error parsing transactions: {str(e)}")
        return []


def parse_settlements_csv(csv_text: str) -> list:
    """Parse settlements from CSV format."""
    try:
        df = pd.read_csv(StringIO(csv_text))
        settlements = []
        
        for _, row in df.iterrows():
            stl = Settlement(
                settlement_id=str(row['settlement_id']),
                txn_id=str(row['txn_id']),
                amount=Decimal(str(row['amount'])),
                currency=str(row.get('currency', 'USD')),
                settled_date=pd.to_datetime(row['settled_date']).date(),
                bank_ref=str(row['bank_ref']),
            )
            settlements.append(stl)
        
        return settlements
    except Exception as e:
        st.error(f"Error parsing settlements: {str(e)}")
        return []


def results_to_dataframe(results, summary) -> pd.DataFrame:
    """Convert match results to a pandas DataFrame for display."""
    data = []
    for result in results:
        data.append({
            'Transaction ID': result.txn_id,
            'Category': result.category.value,
            'Has Transaction': '✓' if result.transaction else '✗',
            'Has Settlement': '✓' if result.settlement else '✗',
            'Amount Difference': f"${result.amount_difference:.2f}",
            'Notes': result.notes[:100] + '...' if len(result.notes) > 100 else result.notes,
        })
    
    return pd.DataFrame(data)


def export_results_json(results, summary) -> str:
    """Export results as JSON."""
    export_data = {
        'summary': {
            'total_transactions': summary.total_transactions,
            'total_settlements': summary.total_settlements,
            'total_matched': summary.total_matched,
            'total_unmatched': summary.total_unmatched,
            'matched_amount': str(summary.matched_amount),
            'unmatched_amount': str(summary.unmatched_amount),
            'total_amount': str(summary.total_amount),
            'by_category': summary.by_category,
        },
        'results': [
            {
                'txn_id': r.txn_id,
                'category': r.category.value,
                'has_transaction': r.transaction is not None,
                'has_settlement': r.settlement is not None,
                'amount_difference': str(r.amount_difference),
                'notes': r.notes,
            }
            for r in results
        ]
    }
    
    return json.dumps(export_data, indent=2)


# ──────────────────────────────────────────────────────────────────────────────
# Main application
# ──────────────────────────────────────────────────────────────────────────────

st.title("📊 Financial Reconciliation System")
st.markdown(
    "Identify and categorize discrepancies between recorded transactions "
    "and bank settlements."
)

# Sidebar for navigation
with st.sidebar:
    st.header("🔧 Configuration")
    
    data_source = st.radio(
        "Data Source",
        ["Generate Synthetic Data", "Upload CSV Files", "Manual Entry"],
        help="Choose how to provide transaction and settlement data"
    )
    
    st.divider()
    
    if st.button("ℹ️ About", use_container_width=True):
        st.info(
            """
            **Financial Reconciliation System**
            
            This tool helps identify discrepancies between:
            - **Transactions**: Records from the payments platform
            - **Settlements**: Bank settlement records
            
            **Common Issues Detected:**
            - Timing mismatches (different months)
            - Rounding errors
            - Duplicate settlements
            - Missing transactions/settlements
            - Orphan refunds
            """
        )


# ──────────────────────────────────────────────────────────────────────────────
# Data input section
# ──────────────────────────────────────────────────────────────────────────────

st.header("📥 Data Input")

if data_source == "Generate Synthetic Data":
    st.subheader("Generate Synthetic Dataset")
    
    col1, col2 = st.columns(2)
    
    with col1:
        num_transactions = st.number_input(
            "Number of Transactions",
            value=config.NUM_TRANSACTIONS,
            min_value=1,
            max_value=10000,
            step=10,
        )
    
    with col2:
        seed = st.number_input(
            "Random Seed",
            value=config.RANDOM_SEED,
            min_value=0,
            max_value=999999,
        )
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Timing Mismatch %", config.PCT_TIMING_MISMATCH)
    with col2:
        st.metric("Rounding Diff %", config.PCT_ROUNDING_DIFF)
    with col3:
        st.metric("Duplicate %", config.PCT_DUPLICATE_SETTLEMENT)
    
    if st.button("🔄 Generate Data", use_container_width=True):
        with st.spinner("Generating synthetic datasets..."):
            try:
                st.session_state.transactions, st.session_state.settlements = generate_datasets()
                st.success(
                    f"✅ Generated {len(st.session_state.transactions)} transactions "
                    f"and {len(st.session_state.settlements)} settlements"
                )
            except Exception as e:
                st.error(f"Error generating data: {str(e)}")


elif data_source == "Upload CSV Files":
    st.subheader("Upload CSV Files")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.write("**Transactions CSV**")
        txn_file = st.file_uploader(
            "Upload transactions CSV",
            type=['csv'],
            key='txn_upload',
            label_visibility='collapsed'
        )
        
        if txn_file:
            txn_csv = txn_file.read().decode('utf-8')
            st.session_state.transactions = parse_transactions_csv(txn_csv)
            st.success(f"✅ Loaded {len(st.session_state.transactions)} transactions")
    
    with col2:
        st.write("**Settlements CSV**")
        stl_file = st.file_uploader(
            "Upload settlements CSV",
            type=['csv'],
            key='stl_upload',
            label_visibility='collapsed'
        )
        
        if stl_file:
            stl_csv = stl_file.read().decode('utf-8')
            st.session_state.settlements = parse_settlements_csv(stl_csv)
            st.success(f"✅ Loaded {len(st.session_state.settlements)} settlements")
    
    st.divider()
    st.markdown("**CSV Format Requirements:**")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.code("""txn_id,merchant_id,amount,
currency,txn_type,timestamp,
customer_ref,original_txn_id
TXN001,MER001,100.00,USD,
payment,2026-03-15T10:30:00,
CUST001,""", language='csv')
    
    with col2:
        st.code("""settlement_id,txn_id,amount,
currency,settled_date,bank_ref
STL001,TXN001,100.00,USD,
2026-03-16,BANK001""", language='csv')


else:  # Manual Entry
    st.subheader("Manual Data Entry")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.write("**Transactions (JSON)**")
        txn_json = st.text_area(
            "Enter transactions as JSON array",
            height=200,
            placeholder='[{"txn_id": "TXN001", "merchant_id": "MER001", ...}]',
            label_visibility='collapsed'
        )
        
        if txn_json and st.button("📥 Load Transactions"):
            try:
                txn_data = json.loads(txn_json)
                if not isinstance(txn_data, list):
                    st.error("Expected a JSON array")
                else:
                    # Parse JSON to Transaction objects
                    parsed_txns = []
                    for item in txn_data:
                        txn = Transaction(
                            txn_id=item['txn_id'],
                            merchant_id=item['merchant_id'],
                            amount=Decimal(str(item['amount'])),
                            currency=item.get('currency', 'USD'),
                            txn_type=TransactionType.PAYMENT if item.get('txn_type', 'payment') == 'payment' else TransactionType.REFUND,
                            timestamp=datetime.fromisoformat(item['timestamp']),
                            customer_ref=item['customer_ref'],
                            original_txn_id=item.get('original_txn_id'),
                        )
                        parsed_txns.append(txn)
                    st.session_state.transactions = parsed_txns
                    st.success(f"✅ Loaded {len(parsed_txns)} transactions")
            except Exception as e:
                st.error(f"Invalid JSON: {str(e)}")
    
    with col2:
        st.write("**Settlements (JSON)**")
        stl_json = st.text_area(
            "Enter settlements as JSON array",
            height=200,
            placeholder='[{"settlement_id": "STL001", "txn_id": "TXN001", ...}]',
            label_visibility='collapsed'
        )
        
        if stl_json and st.button("📥 Load Settlements"):
            try:
                stl_data = json.loads(stl_json)
                if not isinstance(stl_data, list):
                    st.error("Expected a JSON array")
                else:
                    # Parse JSON to Settlement objects
                    parsed_stls = []
                    for item in stl_data:
                        stl = Settlement(
                            settlement_id=item['settlement_id'],
                            txn_id=item['txn_id'],
                            amount=Decimal(str(item['amount'])),
                            currency=item.get('currency', 'USD'),
                            settled_date=date.fromisoformat(item['settled_date']),
                            bank_ref=item['bank_ref'],
                        )
                        parsed_stls.append(stl)
                    st.session_state.settlements = parsed_stls
                    st.success(f"✅ Loaded {len(parsed_stls)} settlements")
            except Exception as e:
                st.error(f"Invalid JSON: {str(e)}")


# ──────────────────────────────────────────────────────────────────────────────
# Reconciliation section
# ──────────────────────────────────────────────────────────────────────────────

st.header("🔍 Reconciliation")

if st.session_state.transactions and st.session_state.settlements:
    if st.button("▶️ Run Reconciliation", use_container_width=True, type="primary"):
        with st.spinner("Processing reconciliation..."):
            try:
                st.session_state.results, st.session_state.summary = reconcile(
                    st.session_state.transactions,
                    st.session_state.settlements
                )
                st.success("✅ Reconciliation complete!")
            except Exception as e:
                st.error(f"Reconciliation error: {str(e)}")

else:
    st.warning("⚠️ Please load transactions and settlements first")


# ──────────────────────────────────────────────────────────────────────────────
# Results section
# ──────────────────────────────────────────────────────────────────────────────

if st.session_state.results and st.session_state.summary:
    st.header("📈 Results")
    
    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            "Total Transactions",
            st.session_state.summary.total_transactions,
            delta=None
        )
    
    with col2:
        st.metric(
            "Total Settlements",
            st.session_state.summary.total_settlements,
            delta=None
        )
    
    with col3:
        st.metric(
            "Matched",
            st.session_state.summary.total_matched,
            f"{(st.session_state.summary.total_matched / max(1, st.session_state.summary.total_transactions) * 100):.1f}%",
            delta_color="normal"
        )
    
    with col4:
        st.metric(
            "Unmatched",
            st.session_state.summary.total_unmatched,
            f"{(st.session_state.summary.total_unmatched / max(1, st.session_state.summary.total_transactions) * 100):.1f}%",
            delta_color="inverse"
        )
    
    st.divider()
    
    # Financial summary
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric(
            "Matched Amount",
            f"${st.session_state.summary.matched_amount:.2f}"
        )
    
    with col2:
        st.metric(
            "Unmatched Amount",
            f"${st.session_state.summary.unmatched_amount:.2f}"
        )
    
    with col3:
        st.metric(
            "Total Amount",
            f"${st.session_state.summary.total_amount:.2f}"
        )
    
    st.divider()
    
    # Category breakdown
    st.subheader("📊 Breakdown by Category")
    
    category_data = st.session_state.summary.by_category
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.bar_chart(pd.DataFrame(
            list(category_data.items()),
            columns=['Category', 'Count']
        ).set_index('Category'))
    
    with col2:
        for category, count in sorted(category_data.items(), key=lambda x: x[1], reverse=True):
            st.write(f"**{category}**: {count}")
    
    st.divider()
    
    # Detailed results table
    st.subheader("🔎 Detailed Results")
    
    results_df = results_to_dataframe(st.session_state.results, st.session_state.summary)
    
    # Filter options
    col1, col2, col3 = st.columns(3)
    
    with col1:
        category_filter = st.multiselect(
            "Filter by Category",
            options=sorted(category_data.keys()),
            default=sorted(category_data.keys())
        )
    
    with col2:
        show_rows = st.number_input("Rows per page", value=10, min_value=5)
    
    with col3:
        sort_by = st.selectbox(
            "Sort by",
            ["Transaction ID", "Category"]
        )
    
    # Apply filters
    filtered_df = results_df[results_df['Category'].isin(category_filter)]
    
    if sort_by == "Category":
        filtered_df = filtered_df.sort_values('Category')
    
    st.dataframe(filtered_df, use_container_width=True, height=400)
    
    st.divider()
    
    # Export options
    st.subheader("💾 Export Results")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        json_export = export_results_json(st.session_state.results, st.session_state.summary)
        st.download_button(
            label="📥 JSON Report",
            data=json_export,
            file_name="reconciliation_report.json",
            mime="application/json",
            use_container_width=True
        )
    
    with col2:
        csv_export = results_df.to_csv(index=False)
        st.download_button(
            label="📥 CSV Results",
            data=csv_export,
            file_name="reconciliation_results.csv",
            mime="text/csv",
            use_container_width=True
        )
    
    with col3:
        st.write("**API Export:** Send to `/reconcile` endpoint")


# ──────────────────────────────────────────────────────────────────────────────
# Footer
# ──────────────────────────────────────────────────────────────────────────────

st.divider()
st.markdown(
    "---\n"
    "**Financial Reconciliation System** | "
    "[View API Docs](/docs) | "
    "[GitHub](https://github.com) | "
    "[Report Issue](https://github.com)"
)
