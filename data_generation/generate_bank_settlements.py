import pandas as pd
import numpy as np
from pathlib import Path

PAYMENT_FILE = Path(__file__).resolve().parent.parent / "data" / "olist_order_payments_dataset.csv"
ORDERS_FILE = Path(__file__).resolve().parent.parent / "data" / "olist_orders_dataset.csv"
GATEWAY_FILE = Path(__file__).resolve().parent.parent / "data" / "gateway_transactions.csv"
OUTPUT_FILE = Path(__file__).resolve().parent.parent / "data" / "bank_settlements.csv"

GATEWAY_FEE_RATE = 0.02  # Assumed 2% fee
BANK_FEE_RATE = 0.001 

rng = np.random.default_rng(42)

gateway = pd.read_csv(GATEWAY_FILE)
successful_trans = gateway[gateway["transaction_status"] == "success"].copy()

bank = successful_trans.reset_index(drop=True)

bank["settlement_id"] = [f"BST{i:07d}" for i in range(1, len(bank) + 1)]
bank["gross_amount"] = bank["transaction_amount"]
bank["bank_fee"] = (bank["gross_amount"] * BANK_FEE_RATE)*round(2)
bank["settled_amount"] = (bank["gross_amount"] - bank["gateway_fee"] - bank["bank_fee"])*round(2)
bank["transaction_date"] = pd.to_datetime(bank["transaction_date"], errors='coerce')
bank["expected_settlement_date"] = (bank["transaction_date"] + pd.Timedelta(days=2))

scenario = rng.random(len(bank))
missing = scenario < 0.02
pending = (scenario >= 0.02) & (scenario < 0.05)
late = (scenario >= 0.05) & (scenario < 0.6)
mismatch = (scenario >= 0.6) & (scenario < 0.7)
duplicate = (scenario >= 0.7) & (scenario < 0.8)

bank["settlement_status"] = "SETTLED"

bank["settlement_date"] = (bank["expected_settlement_date"] + pd.Timedelta(days=0))

bank.loc[pending, "settlement_status"] = "PENDING"
bank.loc[pending, "settlement_date"] = pd.NaT
bank.loc[pending, "settled_amount"] = 0.00

bank.loc[late, "settlement_date"] = bank.loc[late, "expected_settlement_date"] + pd.Timedelta(days=7)

bank.loc[mismatch, "settled_amount"] = (bank.loc[mismatch, "settled_amount"] - bank.loc[mismatch, "gross_amount"] * 0.05).round(2)
bank = bank.loc[~mismatch].copy()

bank["source_payment_key"] = (bank["order_id"].astype(str)+ "_"+ bank["payment_sequential"].astype(str))
duplicate_rows = bank.loc[bank["source_payment_key"].isin(successful_trans.loc[duplicate, "source_payment_key"])].copy()
duplicate_rows["settlement_id"] = [f"BNK-DUP-{i:07d}" for i in range(1, len(duplicate_rows) + 1)]

bank = pd.concat([bank, duplicate_rows], ignore_index=True)
bank["currency"] = "BRL"
bank["is_synthetic"] = True

bank = bank[
    [
        "settlement_id",
        "gateway_transaction_id",
        "source_payment_key",
        "order_id",
        "payment_sequential",
        "gross_amount",
        "gateway_fee",
        "bank_fee",
        "settled_amount",
        "expected_settlement_date",
        "settlement_date",
        "settlement_status",
        "currency",
        "is_synthetic"
    ]
]

# Create output directory if it doesn't exist
OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

# Save generated dataset
bank.to_csv(OUTPUT_FILE, index=False)

# Basic validation
print("Bank dataset generated successfully!")
print("Total records:", len(bank))
print("\nSettlement status distribution:")
print(bank["settlement_status"].value_counts())

print("\nMissing values:")
print(bank.isnull().sum())

print("\nSample records:")
print(bank.head())

print("\nSaved to:", OUTPUT_FILE)