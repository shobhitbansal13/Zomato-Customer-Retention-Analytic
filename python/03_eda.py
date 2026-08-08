"""
Retention and cohort analysis.

Answers three questions:
  1. What is the 30 day repeat rate, and how sure are we of it?
  2. When do people come back, if they come back at all?
  3. Is retention getting better or worse over time?

Then profiles repeaters against non-repeaters, which is where the driver
analysis starts.

Reads data/processed/mart_customer_retention.csv, which is the export of
mart_customer_retention from MySQL.

Writes outputs/retention_summary.csv and outputs/analysis_outputs/.
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

sys.path.append(str(Path(__file__).resolve().parent))
from utils.data import (CHARTS, OUTPUTS, load_mart, load_repeat_orders,
                        repeat_rate_by, wilson_interval)

INK = "#22252a"
MUTED = "#6b7280"
ACCENT = "#c0392b"
GREY = "#c9ccd1"
GRID = "#e6e8eb"

plt.rcParams.update({
    "figure.dpi": 150, "savefig.bbox": "tight", "savefig.facecolor": "white",
    "figure.facecolor": "white", "font.size": 9,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.spines.left": False,
    "axes.edgecolor": "#d0d3d7", "axes.labelcolor": MUTED, "text.color": INK,
    "xtick.color": MUTED, "ytick.color": MUTED,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5,
    "axes.labelsize": 8.5, "axes.titlesize": 10.5,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.7,
    "axes.axisbelow": True, "legend.frameon": False, "legend.fontsize": 8,
    "xtick.bottom": True, "ytick.left": False,
})


def titled(ax, title, subtitle=None):
    """Bold title with a quieter line underneath, left aligned like a report."""
    ax.set_title(title, loc="left", fontweight="semibold", pad=16 if subtitle else 8)
    if subtitle:
        ax.text(0, 1.03, subtitle, transform=ax.transAxes, fontsize=8,
                color=MUTED, va="bottom")


def headline(mart, everyone):
    repeaters = int(mart.repeat_30d_flag.sum())
    eligible = len(mart)
    rate = repeaters / eligible
    low, high = wilson_interval(repeaters, eligible)

    print("THE HEADLINE\n")
    print(f"  customers who placed a first order   {len(everyone):>8,}")
    print(f"  excluded, not enough time to judge   {len(everyone) - eligible:>8,}")
    print(f"  eligible                             {eligible:>8,}")
    print(f"  came back within 30 days             {repeaters:>8,}")
    print(f"\n  30 day repeat rate                   {rate:>8.2%}")
    print(f"  95% confidence interval              {low:.2%} to {high:.2%}")
    print(f"\n  So roughly {1 - rate:.0%} of customers we spend money acquiring")
    print("  never place a second order inside a month.")

    pd.DataFrame([{
        "metric": "30_day_repeat_rate",
        "customers_with_first_order": len(everyone),
        "excluded_insufficient_window": len(everyone) - eligible,
        "eligible_customers": eligible,
        "repeat_customers": repeaters,
        "repeat_rate": round(rate, 4),
        "ci_low": round(low, 4),
        "ci_high": round(high, 4),
    }]).to_csv(OUTPUTS / "retention_summary.csv", index=False)

    return rate


def return_curve(mart, repeats):
    """When do the returners come back? Day by day, then cumulative."""
    in_window = repeats[repeats.days_after_first.between(0, 30)]
    first_return = in_window.groupby("customer_id").days_after_first.min()
    first_return = first_return[first_return.index.isin(mart.customer_id)]

    eligible = len(mart)
    daily = first_return.value_counts().sort_index().reindex(range(0, 31), fill_value=0)
    curve = pd.DataFrame({
        "day": daily.index,
        "customers_returning": daily.values,
        "cumulative_repeat_rate": daily.cumsum().values / eligible,
    })
    curve.to_csv(CHARTS / "return_curve.csv", index=False)

    half = curve[curve.cumulative_repeat_rate >= curve.cumulative_repeat_rate.iloc[-1] / 2].day.iloc[0]
    by_14 = curve[curve.day == 14].cumulative_repeat_rate.iloc[0]
    final = curve.cumulative_repeat_rate.iloc[-1]

    print("\n\nWHEN THEY COME BACK\n")
    print(f"  half of all returners are back by day {half}")
    print(f"  by day 14 the rate is already {by_14:.2%} of the eventual {final:.2%}")
    print(f"  that is {by_14 / final:.0%} of everyone who will ever return inside the window")
    print("\n  The window that matters is the first fortnight, not the full month.")

    fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 3.8), gridspec_kw={"wspace": 0.22})

    early = curve.day <= 14
    a.bar(curve.day[~early], curve.customers_returning[~early], color=GREY, width=0.82)
    a.bar(curve.day[early], curve.customers_returning[early], color=ACCENT, width=0.82)
    a.axvline(half, color=INK, lw=0.9, ls=(0, (4, 3)))
    a.annotate(f"half are back\nby day {half}", (half, curve.customers_returning.max() * 0.97),
               xytext=(8, 0), textcoords="offset points", fontsize=8, color=INK, va="top")
    titled(a, "Most second orders land in the first two weeks",
           "customers placing their second order, by day")
    a.set_xlabel("days after first order")
    a.set_ylabel("customers")
    a.set_xlim(-0.8, 30.8)

    b.fill_between(curve.day, curve.cumulative_repeat_rate * 100, color=ACCENT, alpha=0.10)
    b.plot(curve.day, curve.cumulative_repeat_rate * 100, color=ACCENT, lw=2.2)
    b.plot([14], [by_14 * 100], "o", color=ACCENT, ms=6,
           mec="white", mew=1.4, zorder=5)
    b.annotate(f"day 14: {by_14:.1%}\n{by_14 / final:.0%} of everyone\nwho ever returns",
               (14, by_14 * 100), xytext=(10, -46), textcoords="offset points",
               fontsize=8, color=INK)
    b.annotate(f"day 30: {final:.1%}", (30, final * 100), xytext=(-8, 8),
               textcoords="offset points", fontsize=8, color=MUTED, ha="right")
    titled(b, "The repeat rate is three quarters built by day 14",
           "share of eligible customers who have come back")
    b.set_xlabel("days after first order")
    b.set_ylabel("repeat rate %")
    b.set_xlim(0, 31); b.set_ylim(0, final * 100 * 1.25)

    fig.savefig(CHARTS / "return_curve.png"); plt.close(fig)
    return curve


def cohorts(mart):
    """Group customers by the month of their first order and compare."""
    c = repeat_rate_by(mart, "cohort_month").sort_values("cohort_month")
    c.to_csv(CHARTS / "cohort_trend.csv", index=False)

    first, last = c.iloc[0], c.iloc[-1]
    change = (last.repeat_rate - first.repeat_rate) * 100
    overlap = first.ci_low <= last.ci_high and last.ci_low <= first.ci_high

    print("\n\nIS IT GETTING BETTER OR WORSE?\n")
    print(c.assign(repeat_rate=lambda d: (d.repeat_rate * 100).round(1),
                   ci_low=lambda d: (d.ci_low * 100).round(1),
                   ci_high=lambda d: (d.ci_high * 100).round(1))
           .to_string(index=False, columns=["cohort_month", "customers", "repeat_rate",
                                            "ci_low", "ci_high"]))
    print(f"\n  first cohort {first.cohort_month}: {first.repeat_rate:.1%}")
    print(f"  last cohort  {last.cohort_month}: {last.repeat_rate:.1%}")
    print(f"  change over the period: {change:+.1f} percentage points")

    # Comparing only the first and last cohorts throws away eleven months of
    # data and leans on whichever two months happen to sit at the ends. A
    # straight line fitted through every cohort uses all of them.
    slope, intercept = np.polyfit(range(len(c)), c.repeat_rate * 100, 1)
    print(f"\n  trend across all {len(c)} cohorts: {slope:+.2f} points per month")

    # The last cohort sits below the rest. Is that a real drop or just a quiet
    # month? Chi square asks whether the split of repeat against no repeat in
    # that cohort differs from every other cohort by more than chance would give.
    tail = mart[mart.cohort_month == last.cohort_month]
    rest = mart[mart.cohort_month != last.cohort_month]
    table = np.array([
        [tail.repeat_30d_flag.sum(), len(tail) - tail.repeat_30d_flag.sum()],
        [rest.repeat_30d_flag.sum(), len(rest) - rest.repeat_30d_flag.sum()],
    ])
    chi2, p, _, _ = stats.chi2_contingency(table)
    cramers_v = np.sqrt(chi2 / table.sum())

    print(f"\n  last cohort {last.cohort_month} against all the others:")
    print(f"    {last.repeat_rate:.1%} versus {rest.repeat_30d_flag.mean():.1%}")
    print(f"    chi square p = {p:.4f},  Cramer's V = {cramers_v:.3f}")

    if p < 0.05:
        print("\n    The gap is bigger than chance would usually produce, so it is")
        print("    real. But Cramer's V measures how large it is, and at "
              f"{cramers_v:.3f}")
        print("    it is tiny. On 32,000 customers almost any gap comes out")
        print("    significant, which is exactly why the size gets reported next")
        print("    to it. One month is not a trend. Worth watching, not acting on.")
    else:
        print("\n    Not distinguishable from an ordinary quiet month.")

    if overlap:
        print("\n  Across the whole period retention is flat. It is not decaying and")
        print("  it is not improving. That points at a standing problem rather than")
        print("  something that broke recently, and a standing problem needs a fix")
        print("  rather than a rollback.")

    avg = mart.repeat_30d_flag.mean() * 100
    fig, ax = plt.subplots(figsize=(8.6, 3.6))
    x = np.arange(len(c))

    ax.fill_between(x, c.ci_low * 100, c.ci_high * 100, color=ACCENT, alpha=0.13, lw=0)
    ax.axhline(avg, color=MUTED, ls=(0, (4, 3)), lw=0.9)
    ax.plot(x, c.repeat_rate * 100, color=ACCENT, lw=2, marker="o", ms=4.5,
            mec="white", mew=1.2)

    ax.annotate(f"average {avg:.1f}%", (len(c) / 2, avg), xytext=(0, -14),
                textcoords="offset points", fontsize=8, color=MUTED, ha="center")
    for i in (0, len(c) - 1):
        ax.annotate(f"{c.repeat_rate.iloc[i]:.1%}", (x[i], c.repeat_rate.iloc[i] * 100),
                    xytext=(0, 12), textcoords="offset points", fontsize=8,
                    color=INK, ha="center", fontweight="semibold")

    labels = [pd.Period(m).strftime("%b %y") for m in c.cohort_month]
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8)
    ax.set_xlim(-0.6, len(c) - 0.4)
    ax.set_ylim(0, max(c.ci_high) * 100 * 1.35)
    titled(ax, f"Retention has held flat for {len(c)} months",
           f"30 day repeat rate by month of first order, trend {slope:+.2f} points per month. "
           "Shaded band is the 95% confidence interval.")
    ax.set_ylabel("repeat rate %")
    fig.savefig(CHARTS / "cohort_trend.png"); plt.close(fig)
    return c


def profile(mart):
    """How do repeaters and non-repeaters differ, before adjusting for anything."""
    numeric = ["first_order_value", "first_order_discount_pct", "first_order_minutes_late",
               "first_order_rating", "first_order_complaint", "days_observed"]
    rows = []
    for col in numeric:
        rep = mart.loc[mart.repeat_30d_flag == 1, col].dropna()
        non = mart.loc[mart.repeat_30d_flag == 0, col].dropna()
        pooled = np.sqrt((rep.var() + non.var()) / 2)
        rows.append({
            "variable": col,
            "repeaters": round(rep.mean(), 3),
            "non_repeaters": round(non.mean(), 3),
            "difference": round(rep.mean() - non.mean(), 3),
            "std_difference": round((rep.mean() - non.mean()) / pooled, 3) if pooled else np.nan,
        })
    prof = pd.DataFrame(rows).sort_values("std_difference", key=abs, ascending=False)
    prof.to_csv(CHARTS / "repeaters_vs_non_repeaters.csv", index=False)

    print("\n\nREPEATERS AGAINST NON-REPEATERS\n")
    print(prof.to_string(index=False))
    print("\n  The last column is the difference measured in standard deviations,")
    print("  which lets variables on different scales be compared. Anything under")
    print("  about 0.1 is a difference too small to build a plan on.")
    return prof


def add_bands(mart):
    """Bands used by the driver analysis. Defined here, once."""
    mart = mart.copy()

    mart["discount_band"] = pd.cut(
        mart.first_order_discount_pct,
        [-0.001, 0.001, 0.10, 0.20, 0.30, 1.0],
        labels=["no discount", "1-10%", "10-20%", "20-30%", "30%+"])

    # Deciles rather than fixed cut offs, so each group holds the same number of
    # customers and no group is too small to read.
    mart["value_decile"] = pd.qcut(mart.first_order_value, 10, labels=False, duplicates="drop") + 1

    mart["late_band"] = pd.Categorical(
        mart.first_order_late_band,
        ["early or on time", "1-10 late", "11-20 late", "21-30 late",
         "31-45 late", "45+ late", "not known"], ordered=True)

    mart["rating_band"] = pd.Categorical(
        mart.first_order_rating_band, ["1-2", "3", "4", "5", "not rated"], ordered=True)

    return mart


def drivers(mart):
    """Repeat rate by each candidate driver, on its own, before adjusting."""
    print("\n\nWHAT SEPARATES THEM, ONE VARIABLE AT A TIME\n")

    spread = []
    for col, label in [("late_band", "delivery"), ("rating_band", "rating"),
                       ("discount_band", "discount"), ("city", "city"),
                       ("acquisition_channel", "channel"), ("value_decile", "order value"),
                       ("first_order_cuisine", "cuisine"), ("first_order_price_band", "price band")]:
        t = repeat_rate_by(mart.dropna(subset=[col]), col)
        t.to_csv(CHARTS / f"driver_{col}.csv", index=False)

        real = t[~t.small_group]
        gap = (real.repeat_rate.max() - real.repeat_rate.min()) * 100
        spread.append({"driver": label, "column": col, "groups": len(t),
                       "smallest_group": int(t.customers.min()),
                       "lowest_rate": round(real.repeat_rate.min() * 100, 1),
                       "highest_rate": round(real.repeat_rate.max() * 100, 1),
                       "gap_points": round(gap, 1)})

        print(f"  {label}")
        for r in t.itertuples():
            flag = "  (small group, read with care)" if r.small_group else ""
            print(f"    {str(getattr(r, col)):<20}{r.customers:>7,}   "
                  f"{r.repeat_rate:>6.1%}   [{r.ci_low:.1%} to {r.ci_high:.1%}]{flag}")
        print()

    summary = pd.DataFrame(spread).sort_values("gap_points", ascending=False)
    summary.to_csv(CHARTS / "driver_summary.csv", index=False)
    print("  Widest gap between best and worst group, in percentage points:\n")
    print(summary.to_string(index=False, columns=["driver", "lowest_rate", "highest_rate", "gap_points"]))
    print("\n  A wide gap here is a reason to look closer, not a finding. Two of")
    print("  these are explained by something else, which is the next section.")
    return summary


def confounding(mart):
    """
    Two variables that look like drivers on their own. Are they?

    The test is simple and easy to say out loud: if discount really drives
    retention, the pattern should still be there inside a single acquisition
    channel. If it only exists when channels are mixed together, the channel was
    doing the work.
    """
    print("\n\nDOES THE EFFECT SURVIVE WHEN YOU HOLD SOMETHING ELSE STILL?\n")

    # --- discount, once channel is held still ---------------------------------
    raw = repeat_rate_by(mart.dropna(subset=["discount_band"]), "discount_band")
    print("  Discount, all channels mixed together:")
    for r in raw.itertuples():
        print(f"    {str(r.discount_band):<14}{r.customers:>7,}   {r.repeat_rate:>6.1%}")
    raw_gap = (raw.repeat_rate.iloc[0] - raw.repeat_rate.iloc[-1]) * 100
    print(f"    gap from no discount to 30%+: {raw_gap:+.1f} points\n")

    within = (mart.dropna(subset=["discount_band"])
                  .groupby(["acquisition_channel", "discount_band"], observed=True)
                  .repeat_30d_flag.agg(["mean", "size"]).reset_index())
    within.columns = ["channel", "discount_band", "repeat_rate", "customers"]
    within.to_csv(CHARTS / "discount_within_channel.csv", index=False)

    print("  Discount, inside each channel separately:")
    print(f"    {'channel':<16}{'no disc':>9}{'1-10%':>9}{'10-20%':>9}{'20-30%':>9}{'30%+':>9}{'gap':>8}")
    gaps = []
    for ch, g in within.groupby("channel"):
        g = g.set_index("discount_band").reindex(raw.discount_band)
        cells = "".join(f"{v:>9.1%}" if pd.notna(v) else f"{'-':>9}" for v in g.repeat_rate)
        gap = (g.repeat_rate.iloc[0] - g.repeat_rate.iloc[-1]) * 100
        gaps.append(gap)
        print(f"    {ch:<16}{cells}{gap:>7.1f}")
    print(f"\n    average gap inside a channel: {np.mean(gaps):+.1f} points")
    print(f"    gap when channels are mixed:  {raw_gap:+.1f} points")
    print("\n    Most of the apparent discount effect is the channel. Offer")
    print("    campaigns discount hard and also bring in weaker customers.")

    # --- city, once delivery is held still ------------------------------------
    print("\n\n  City, and what happens when you only look at deliveries that")
    print("  arrived on time:\n")
    city_raw = repeat_rate_by(mart, "city").set_index("city")
    on_time = mart[mart.first_order_minutes_late <= 0]
    city_ot = repeat_rate_by(on_time, "city").set_index("city")
    late_avg = mart.groupby("city").first_order_minutes_late.mean()

    cmp = pd.DataFrame({
        "customers": city_raw.customers,
        "avg_minutes_late": late_avg.round(1),
        "repeat_rate_all": (city_raw.repeat_rate * 100).round(1),
        "repeat_rate_on_time": (city_ot.repeat_rate * 100).round(1),
    })
    cmp["rank_all"] = cmp.repeat_rate_all.rank(ascending=False).astype(int)
    cmp["rank_on_time"] = cmp.repeat_rate_on_time.rank(ascending=False).astype(int)
    cmp = cmp.sort_values("repeat_rate_all", ascending=False)
    cmp.to_csv(CHARTS / "city_vs_delivery.csv")
    print(cmp.to_string())

    movers = cmp[cmp.rank_all != cmp.rank_on_time]
    if len(movers):
        print("\n    Cities that move once delivery is held still:")
        for c in movers.itertuples():
            print(f"      {c.Index}: {c.rank_all} -> {c.rank_on_time}")
    print("\n    A city with slow delivery is not the same thing as a city with")
    print("    weak customers, and the raw ranking cannot tell them apart.")

    # --- two separate charts, because they make two separate points -----------
    order = raw.discount_band.astype(str).tolist()
    x = np.arange(len(order))

    fig, ax = plt.subplots(figsize=(7.6, 4.0))
    for ch, g in within.groupby("channel"):
        g = g.set_index("discount_band").reindex(raw.discount_band)
        ax.plot(x, g.repeat_rate * 100, color=GREY, lw=1.4, marker="o", ms=3,
                zorder=2)
        ax.annotate(ch, (x[-1], g.repeat_rate.iloc[-1] * 100), xytext=(7, 0),
                    textcoords="offset points", fontsize=7.5, color=MUTED, va="center")
    ax.plot(x, raw.repeat_rate * 100, color=ACCENT, lw=2.8, marker="o", ms=6,
            mec="white", mew=1.4, zorder=4)
    ax.annotate("all channels\ntogether", (x[-1], raw.repeat_rate.iloc[-1] * 100),
                xytext=(7, -13), textcoords="offset points", fontsize=8,
                color=ACCENT, fontweight="semibold", va="center")

    ax.set_xticks(x); ax.set_xticklabels(order)
    ax.set_xlim(-0.45, len(order) - 1 + 1.5)
    ax.set_ylim(min(within.repeat_rate.min(), raw.repeat_rate.min()) * 100 - 2.5,
                max(within.repeat_rate.max(), raw.repeat_rate.max()) * 100 + 2.5)
    ax.grid(axis="x", visible=False)
    titled(ax, "Discounting looks worse than it is",
           f"Repeat rate drops {raw_gap:.0f} points across discount bands overall, "
           f"but only {np.mean(gaps):.0f} points inside a single channel.")
    ax.set_xlabel("discount on the first order"); ax.set_ylabel("repeat rate %")
    fig.savefig(CHARTS / "discount_confounded_by_channel.png"); plt.close(fig)

    # city
    d = cmp.sort_values("repeat_rate_on_time")
    y = np.arange(len(d))
    fig, ax = plt.subplots(figsize=(7.6, 3.9))
    ax.barh(y - 0.21, d.repeat_rate_all, 0.42, color=GREY, label="all deliveries")
    ax.barh(y + 0.21, d.repeat_rate_on_time, 0.42, color=ACCENT,
            label="only deliveries that arrived on time")
    for i, r in enumerate(d.itertuples()):
        ax.text(r.repeat_rate_all + 0.4, i - 0.21, f"{r.repeat_rate_all:.1f}",
                va="center", fontsize=7.5, color=MUTED)
        ax.text(r.repeat_rate_on_time + 0.4, i + 0.21, f"{r.repeat_rate_on_time:.1f}",
                va="center", fontsize=7.5, color=ACCENT, fontweight="semibold")

    labels = [f"{c}\n{d.avg_minutes_late[c]:.1f} min late" for c in d.index]
    ax.set_yticks(y); ax.set_yticklabels(labels, fontsize=8, color=INK)
    ax.tick_params(axis="y", left=False)
    ax.set_xlim(0, d.repeat_rate_on_time.max() * 1.12)
    ax.grid(axis="y", visible=False)
    titled(ax, "Bengaluru has the worst deliveries and the best customers",
           "Repeat rate by city, before and after taking delivery time out of the comparison.")
    ax.set_xlabel("repeat rate %")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncols=2)
    fig.savefig(CHARTS / "city_vs_delivery.png"); plt.close(fig)

    return cmp


def main():
    CHARTS.mkdir(parents=True, exist_ok=True)
    everyone = load_mart(eligible_only=False)
    mart = add_bands(load_mart())
    repeats = load_repeat_orders()

    headline(mart, everyone)
    return_curve(mart, repeats)
    cohorts(mart)
    profile(mart)
    drivers(mart)
    confounding(mart)

    print(f"\n\nwritten to {OUTPUTS}")


if __name__ == "__main__":
    main()
