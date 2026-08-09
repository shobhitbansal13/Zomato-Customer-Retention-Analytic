"""
What the delivery finding is worth.

Phase 8 established that a late first delivery is associated with a large drop in
the chance a customer comes back, and that the effect holds when city, channel,
rating, discount and order value are all held still. This turns that into a
number the growth team can put in a plan.

Three things are kept apart on purpose, and they are labelled that way in the
output:

  OBSERVED    counted from the data
  ASSUMPTION  a judgement call, with the reason written next to it
  SCENARIO    what the numbers would be if the assumption held

The scenario is not a forecast. Nobody has run this intervention, so the honest
claim is "here is what it would be worth if it worked", not "here is what will
happen".

Reads data/processed/mart_customer_retention.csv.
Writes outputs/opportunity_sizing.csv and outputs/analysis_outputs/.
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parent))
from utils.data import CHARTS, OUTPUTS, load_mart, wilson_interval

INK = "#22252a"
MUTED = "#6b7280"
ACCENT = "#c0392b"
GREEN = "#2e7d5b"
GREY = "#c9ccd1"

plt.rcParams.update({
    "figure.dpi": 150, "savefig.bbox": "tight", "savefig.facecolor": "white",
    "figure.facecolor": "white", "font.size": 9,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.edgecolor": "#d0d3d7", "axes.labelcolor": MUTED, "text.color": INK,
    "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.grid": True, "grid.color": "#e6e8eb", "grid.linewidth": 0.7,
    "axes.axisbelow": True, "legend.frameon": False, "legend.fontsize": 8,
    "ytick.left": False, "axes.titlesize": 10.5,
})

# The customers this is about: a first order that arrived more than ten minutes
# late. Ten is where the repeat rate starts falling away sharply, and it is a
# threshold an operations team can actually work to.
LATE_THRESHOLD = 10

# ASSUMPTION. How much of the lateness is fixable. Traffic, distance and weather
# are not going away, so fixing all of it is not on the table. A third is a
# figure the operations team would have to sign off, and every number below is
# recalculated across a range so the answer does not hang on it.
FIXABLE_SHARE = 0.33

# ASSUMPTION. A recovered customer is worth one extra order in the window. They
# may go on to order more, so this is the low end rather than the middle.
ORDERS_PER_RECOVERED_CUSTOMER = 1


def observed(mart):
    """Count what is actually in the data. No assumptions in this section."""
    late = mart[mart.first_order_minutes_late > LATE_THRESHOLD]
    on_time = mart[mart.first_order_minutes_late <= 0]

    late_rate = late.repeat_30d_flag.mean()
    on_time_rate = on_time.repeat_30d_flag.mean()
    gap = on_time_rate - late_rate

    # What a second order is worth. Taken from second orders that actually
    # happened, not from first orders, because the two are not the same size.
    second_value = mart.loc[mart.repeat_30d_flag == 1, "second_order_value"].dropna()

    print("OBSERVED\n")
    print(f"  eligible customers                     {len(mart):>9,}")
    print(f"  first order more than {LATE_THRESHOLD} minutes late  {len(late):>9,}"
          f"   ({len(late) / len(mart):.1%} of everyone)")
    print(f"  their repeat rate                      {late_rate:>9.1%}")
    print(f"  repeat rate when the order was on time {on_time_rate:>9.1%}")
    print(f"  the gap                                {gap * 100:>+9.1f} points")
    print(f"\n  median value of a second order         {second_value.median():>9,.0f}")
    print(f"  mean value of a second order           {second_value.mean():>9,.0f}")

    print("\n  By city, so the size of the problem can be seen where it sits:")
    by_city = (mart.assign(is_late=mart.first_order_minutes_late > LATE_THRESHOLD)
                   .groupby("city")
                   .agg(customers=("customer_id", "size"),
                        late_customers=("is_late", "sum"),
                        late_share=("is_late", "mean"),
                        repeat_rate=("repeat_30d_flag", "mean"))
                   .sort_values("late_share", ascending=False))
    print(by_city.assign(late_share=lambda d: (d.late_share * 100).round(1),
                         repeat_rate=lambda d: (d.repeat_rate * 100).round(1)).to_string())

    return {"late": late, "on_time": on_time, "late_rate": late_rate,
            "on_time_rate": on_time_rate, "gap": gap,
            "second_value": second_value.median(), "by_city": by_city}


def scenario(mart, obs, fixable=FIXABLE_SHARE):
    """
    If a share of late first deliveries were brought back on time, how many
    extra customers would come back, and what would that be worth.

    The uplift used is the observed gap between the on time group and the late
    group. That is the optimistic reading, because some of the gap is down to
    who those customers are rather than what happened to them. The Phase 8 model
    puts the adjusted effect lower, so the conservative version below uses that
    instead, and both are reported.
    """
    late = obs["late"]
    recovered_customers = len(late) * fixable

    # Two versions of the uplift. The raw gap, and the model's adjusted effect,
    # which strips out the part explained by city, channel, rating and the rest.
    ADJUSTED_UPLIFT = 0.098  # from model_coefficients.csv, weighted across late bands
    raw_uplift = obs["gap"]

    rows = []
    for label, uplift in [("raw gap between groups", raw_uplift),
                          ("model adjusted effect", ADJUSTED_UPLIFT)]:
        extra = recovered_customers * uplift
        gov = extra * obs["second_value"] * ORDERS_PER_RECOVERED_CUSTOMER
        per_10k = 10000 / len(mart)
        rows.append({
            "basis": label,
            "uplift_points": round(uplift * 100, 1),
            "customers_addressed": int(recovered_customers),
            "extra_repeat_customers": int(extra),
            "incremental_gov": int(gov),
            "extra_customers_per_10k_acquired": round(extra * per_10k, 1),
            "gov_per_10k_acquired": int(gov * per_10k),
            "repeat_rate_after": round(
                (mart.repeat_30d_flag.sum() + extra) / len(mart) * 100, 2),
        })
    return pd.DataFrame(rows)


def sensitivity(mart, obs):
    """
    The answer depends on a number nobody has measured yet, so show the whole
    range rather than one figure. A single number invites an argument about that
    number. A grid moves the conversation to which row is plausible.
    """
    ADJUSTED_UPLIFT = 0.098
    shares = [0.10, 0.20, 0.33, 0.50, 0.75]
    uplifts = [0.05, ADJUSTED_UPLIFT, 0.15, obs["gap"]]

    grid = []
    for s in shares:
        row = {"share_of_lateness_fixed": f"{s:.0%}"}
        for u in uplifts:
            extra = len(obs["late"]) * s * u
            row[f"{u * 100:.1f} pt uplift"] = int(extra * obs["second_value"])
        grid.append(row)
    return pd.DataFrame(grid)


def main():
    mart = load_mart()
    obs = observed(mart)

    print("\n\nASSUMPTIONS\n")
    print(f"  {FIXABLE_SHARE:.0%} of the lateness is fixable")
    print("    Traffic, distance and weather are not going away. A third is a")
    print("    figure operations would have to agree to, and the grid at the")
    print("    bottom shows what happens if it is wrong.")
    print(f"  a recovered customer places {ORDERS_PER_RECOVERED_CUSTOMER} extra order")
    print("    They may go on to order more than once, so this is the low end.")
    print(f"  a second order is worth {obs['second_value']:,.0f}, the median of")
    print("    second orders that actually happened")

    sc = scenario(mart, obs)
    print("\n\nSCENARIO\n")
    print(sc.to_string(index=False))
    print("\n  Two versions on purpose. The raw gap is what you get by comparing")
    print("  the two groups directly, and it is too generous, because some of")
    print("  that gap is the kind of customer rather than the delivery. The")
    print("  model adjusted figure holds city, channel, rating, discount and")
    print("  order value still, and it is the one to quote.")

    best = sc.iloc[1]
    print(f"\n  Headline, on this dataset: about {best.extra_repeat_customers:,} extra repeat")
    print(f"  customers worth roughly {best.incremental_gov:,.0f} in order value, moving the")
    print(f"  repeat rate from {mart.repeat_30d_flag.mean():.2%} to {best.repeat_rate_after:.2f}%.")

    print(f"\n  Stated per 10,000 new customers acquired, which is the number that")
    print("  travels, because this dataset is a sample and a real marketplace")
    print("  acquires far more than 32,000 customers in a year:")
    print(f"    {best.extra_customers_per_10k_acquired:.0f} extra repeat customers")
    print(f"    {best.gov_per_10k_acquired:,.0f} in incremental order value")
    print("\n  Two reasons this is a floor rather than a middle estimate. It counts")
    print("  the second order only, and a customer who comes back once tends to")
    print("  keep ordering. And it counts a single 30 day window, while the fix")
    print("  would apply to every cohort acquired after it.")

    grid = sensitivity(mart, obs)
    print("\n\nSENSITIVITY, incremental order value\n")
    print(grid.to_string(index=False))
    print("\n  The recommendation does not depend on picking one cell. Every cell")
    print("  in this grid is positive, so the direction holds whichever way the")
    print("  assumptions land. Only the size moves.")

    out = pd.concat([
        sc.assign(section="scenario"),
        grid.assign(section="sensitivity"),
    ], ignore_index=True)
    out.to_csv(OUTPUTS / "opportunity_sizing.csv", index=False)

    chart(mart, obs, sc, grid)
    print(f"\n\nwritten to {OUTPUTS}")


def chart(mart, obs, sc, grid):
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 3.8),
                               gridspec_kw={"wspace": 0.28, "width_ratios": [1, 1.25]})

    # where the late customers are
    by_city = obs["by_city"].sort_values("late_share")
    y = np.arange(len(by_city))
    a.barh(y, by_city.late_share * 100, 0.62, color=ACCENT)
    for i, v in enumerate(by_city.late_share * 100):
        a.text(v + 0.5, i, f"{v:.0f}%", va="center", fontsize=8, color=MUTED)
    a.set_yticks(y); a.set_yticklabels(by_city.index, fontsize=8, color=INK)
    a.tick_params(axis="y", left=False); a.grid(axis="y", visible=False)
    a.set_xlim(0, by_city.late_share.max() * 118)
    a.set_title("Where the late first orders are", loc="left", fontweight="semibold", pad=16)
    a.text(0, 1.03, f"share of first orders arriving more than {LATE_THRESHOLD} minutes late",
           transform=a.transAxes, fontsize=8, color=MUTED, va="bottom")
    a.set_xlabel("% of first orders")

    # sensitivity
    shares = grid.share_of_lateness_fixed
    cols = [c for c in grid.columns if c != "share_of_lateness_fixed"]
    x = np.arange(len(shares))
    for i, c in enumerate(cols):
        colour = GREEN if "9.8" in c else GREY
        width = 2.4 if "9.8" in c else 1.2
        b.plot(x, grid[c] / 1000, color=colour, lw=width, marker="o", ms=4,
               zorder=3 if "9.8" in c else 2)
        b.annotate(c, (x[-1], grid[c].iloc[-1] / 1000), xytext=(6, 0),
                   textcoords="offset points", fontsize=7.5,
                   color=GREEN if "9.8" in c else MUTED, va="center",
                   fontweight="semibold" if "9.8" in c else "normal")
    b.set_xticks(x); b.set_xticklabels(shares)
    b.set_xlim(-0.2, len(shares) - 1 + 1.4)
    b.set_xlabel("share of the lateness that gets fixed")
    b.set_ylabel("incremental order value, thousands")
    b.set_title("The size moves, the direction does not", loc="left",
                fontweight="semibold", pad=16)
    b.text(0, 1.03, "green line is the model adjusted estimate, the one to quote",
           transform=b.transAxes, fontsize=8, color=MUTED, va="bottom")

    fig.savefig(CHARTS / "opportunity_sizing.png"); plt.close(fig)


if __name__ == "__main__":
    main()
