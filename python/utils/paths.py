"""
Folder paths and a loader for the raw files, so every script does not rebuild
the same three lines.
"""

from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
OUTPUTS = ROOT / "outputs"

TABLES = ["customers", "orders", "restaurants", "delivery", "customer_experience"]

# Columns that should come back as dates rather than text
DATE_COLS = {"customers": ["signup_date"], "orders": ["order_datetime"]}

# What each file should contain. Used to catch a file changing shape on us.
EXPECTED_COLUMNS = {
    "customers": ["customer_id", "signup_date", "city", "acquisition_channel"],
    "orders": ["order_id", "customer_id", "restaurant_id", "order_datetime",
               "order_value", "discount_amount", "delivery_fee", "order_status",
               "payment_method"],
    "restaurants": ["restaurant_id", "restaurant_name", "cuisine", "city",
                    "price_category", "rating"],
    "delivery": ["order_id", "promised_delivery_minutes", "actual_delivery_minutes",
                 "delivery_distance_km", "delivery_status"],
    "customer_experience": ["order_id", "rating", "complaint_flag"],
}


def load_raw(name):
    """Read one raw CSV exactly as it is. No cleaning happens here."""
    return pd.read_csv(RAW / f"{name}.csv", parse_dates=DATE_COLS.get(name, []))


def load_all():
    return {name: load_raw(name) for name in TABLES}
