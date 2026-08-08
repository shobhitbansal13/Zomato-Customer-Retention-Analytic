"""
Loads the retention mart and works out the numbers that get quoted more than
once, so every script uses the same definition.
"""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
OUTPUTS = ROOT / "outputs"
CHARTS = OUTPUTS / "analysis_outputs"

DATE_COLS = ["signup_date", "first_order_date", "first_order_datetime", "second_order_date"]


def load_mart(eligible_only=True):
    """
    The customer table, exported from MySQL after sql/06_retention_mart.sql.

    eligible_only drops customers whose first order fell in the last 30 days of
    data. They have not had a full 30 days to come back, so counting them as
    non-repeaters would understate the rate and would make the newest cohorts
    look like a collapse. They stay in the file, just not in the KPI.
    """
    df = pd.read_csv(PROCESSED / "mart_customer_retention.csv", parse_dates=DATE_COLS)
    return df[df.is_eligible == 1].copy() if eligible_only else df


def load_repeat_orders():
    return pd.read_csv(PROCESSED / "repeat_orders.csv")


def wilson_interval(successes, total, z=1.96):
    """
    A 95% confidence interval for a percentage.

    The textbook formula falls apart on small groups and can hand back a range
    that includes impossible values like minus 2%. This one does not, which
    matters because some of the groups here are small.

    Returns (low, high) as proportions.
    """
    if total == 0:
        return (np.nan, np.nan)
    p = successes / total
    denom = 1 + z**2 / total
    centre = (p + z**2 / (2 * total)) / denom
    spread = z * np.sqrt(p * (1 - p) / total + z**2 / (4 * total**2)) / denom
    return (centre - spread, centre + spread)


def repeat_rate_by(df, column, min_group=100):
    """
    Repeat rate for each value of a column, with a confidence interval.

    Groups smaller than min_group are kept but flagged, rather than dropped.
    A small group is not a reason to hide it, it is a reason to be careful
    reading it.
    """
    g = df.groupby(column, observed=True).repeat_30d_flag.agg(["sum", "size"])
    g.columns = ["repeaters", "customers"]
    g["repeat_rate"] = g.repeaters / g.customers

    bounds = [wilson_interval(r.repeaters, r.customers) for r in g.itertuples()]
    g["ci_low"] = [b[0] for b in bounds]
    g["ci_high"] = [b[1] for b in bounds]
    g["small_group"] = g.customers < min_group
    return g.reset_index()
