import pandas as pd
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

for file in DATA_DIR.glob('*.csv'):
    df = pd.read_csv(file)
    print(f"Exploring {file.name}")
    print("*" * 60)

    print("Data Dimensions")
    print(f"Rows: {df.shape[0]}, Columns: {df.shape[1]}")

    print("\nData Types")
    print(df.dtypes)

    print("\nMissing Values")
    print(df.isnull().sum())

    print("Duplicate Rows")
    print(df.duplicated().sum())

    print("\nSummary")
    print(df.describe(include='all'))

    print("Sample Data")
    print(df.head())

    print("\n" + "=" * 60 + "\n")

orders = pd.read_csv(DATA_DIR / "olist_orders_dataset.csv")
payments = pd.read_csv(DATA_DIR / "olist_order_payments_dataset.csv")
items = pd.read_csv(DATA_DIR / "olist_order_items_dataset.csv")

print("Total Orders:", len(orders))
print("Unique order ids:", orders['order_id'].nunique())

payments_per_order = payments.groupby('order_id').size()
print("Orders with multiple payments:", (payments_per_order > 1).sum())

payment_total = (
    payments.groupby('order_id')['payment_value'].sum().reset_index()
)

comparison = orders[['order_id']].merge(
    payment_total, on='order_id', how='left', indicator=True
)

print("Payment value summary:", payments['payment_value'].describe())
print("Payment type distribution:", payments['payment_type'].value_counts())

"""
Why are we doing this?

An order can have multiple payment records. For example, 
a customer might pay using two different payment methods. 
If we assume one order always equals one payment record, 
our reconciliation logic will produce incorrect results.
"""