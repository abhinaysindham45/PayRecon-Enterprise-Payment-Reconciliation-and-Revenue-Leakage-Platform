import pandas as pd
from pathlib import Path
import numpy as np

PAYMENT_FILE = Path(__file__).resolve().parent.parent / "data" / "olist_order_payments_dataset.csv"
ORDERS_FILE = Path(__file__).resolve().parent.parent / "data" / "olist_orders_dataset.csv"
OUTPUT_FILE = Path(__file__).resolve().parent.parent / "data" / "gateway_transactions.csv"

# Simulation settings
RANDOM_SEED = 42
GATEWAY_FEE_RATE = 0.02  # Assumed 2% fee

payments = pd.read_csv(PAYMENT_FILE)

orders = pd.read_csv(ORDERS_FILE, usecols=["order_id", "order_purchase_timestamp"])

gateway = payments.merge(
    orders, on='order_id', how='left',
    validate='many_to_one'
)

gateway = gateway.reset_index(drop=True)

gateway['gateway_transaction_id'] = [
    f"GTX{i:07d}" for i in range(1, len(gateway) + 1)
]

gateway = gateway.rename(columns={"payment_value": "transaction_amount"})

rng = np.random.default_rng(RANDOM_SEED)
gateway["transaction_status"] = rng.choice(
    ["success", "failed", "pending"],
    size=len(gateway),
    p=[0.92, 0.05, 0.03]  # Assuming 92% success, 5% failed, 3% pending
)

processing_delay = pd.to_timedelta(
    rng.integers(1, 5, size=len(gateway)), unit='m'
)

gateway["transaction_date"] = (
    pd.to_datetime(gateway["order_purchase_timestamp"], errors='coerce') + processing_delay
)

gateway["gateway_fee"] = (gateway["transaction_amount"] * GATEWAY_FEE_RATE)*round(2)
gateway["currency"] = "BRL"
gateway["source_payment_key"] = (gateway["order_id"].astype(str)+ "_"+ gateway["payment_sequential"].astype(str))

gateway = gateway[
    [
        "gateway_transaction_id",
        "order_id",
        "payment_sequential",
        "source_payment_key",
        "payment_type",
        "transaction_amount",
        "transaction_status",
        "transaction_date",
        "gateway_fee",
        "currency"
    ]
]

# Create output directory if it doesn't exist
OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

# Save generated dataset
gateway.to_csv(OUTPUT_FILE, index=False)

# Basic validation
print("Gateway dataset generated successfully!")
print("Total records:", len(gateway))
print("\nTransaction status distribution:")
print(gateway["transaction_status"].value_counts())

print("\nMissing values:")
print(gateway.isnull().sum())

print("\nSample records:")
print(gateway.head())

print("\nSaved to:", OUTPUT_FILE)
