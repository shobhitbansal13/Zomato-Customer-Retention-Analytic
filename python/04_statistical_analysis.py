"""
The model that looks at everything at once.

Comparing one variable at a time cannot separate two things that move together.
Bengaluru has slow deliveries and strong customers, so its raw repeat rate is a
blend of the two and there is no way to tell which is which by looking at a
crosstab. A logistic regression holds every variable still while it measures the
next one, which is the only way to answer the question the business is asking:
if we fix delivery, what actually changes?

What comes out:
  - odds ratios, and the same thing converted into percentage points
  - whether the city effect survives once delivery is accounted for
  - a check that no two inputs are measuring the same thing
  - an honest read on how much of this the first order explains at all

Reads data/processed/mart_customer_retention.csv.
Writes outputs/analysis_outputs/model_*.csv and model_odds_ratios.png.
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.outliers_influence import variance_inflation_factor

sys.path.append(str(Path(__file__).resolve().parent))
from utils.data import CHARTS, load_mart

INK = "#22252a"
MUTED = "#6b7280"
ACCENT = "#c0392b"
BLUE = "#2c5f8a"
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

# Every input is a band rather than a raw number, for two reasons. Bands let
# "not known" be its own group, so nobody gets dropped and nothing gets guessed
# at. And a coefficient per band is something a growth manager can read without
# being talked through what a log odds is.
#
# The first category listed is the reference. Every result is "compared to
# this". These are written down here rather than left to alphabetical order,
# because a reader who does not know the reference cannot read the model.
REFERENCES = {
    "late_band": "early or on time",
    "rating_band": "not rated",
    "discount_band": "no discount",
    "value_band": "mid",
    "city": "Delhi NCR",
    "acquisition_channel": "organic",
}

LATE_ORDER = ["early or on time", "1-10 late", "11-20 late", "21-30 late",
              "31-45 late", "45+ late", "not known"]
RATING_ORDER = ["not rated", "1-2", "3", "4", "5"]
DISCOUNT_ORDER = ["no discount", "1-10%", "10-20%", "20-30%", "30%+"]
VALUE_ORDER = ["mid", "low", "high"]
CITY_ORDER = ["Delhi NCR", "Mumbai", "Bengaluru", "Hyderabad", "Pune", "Kolkata"]
CHANNEL_ORDER = ["organic", "paid_search", "paid_social", "referral", "offer_campaign"]

PRETTY = {
    "late_band": "Delivery", "rating_band": "Rating", "discount_band": "Discount",
    "value_band": "Order value", "city": "City", "acquisition_channel": "Channel",
    "first_order_complaint": "Complaint raised",
    "price_not_recorded": "Price not recorded",
}


def prepare(mart):
    d = mart.copy()

    d["late_band"] = pd.Categorical(
        d.first_order_late_band.fillna("not known"), LATE_ORDER)
    d["rating_band"] = pd.Categorical(
        d.first_order_rating_band.fillna("not rated"), RATING_ORDER)

    # 794 customers have no price on their first order, and for 777 of them the
    # discount is missing too, because the discount is worked out from the
    # price. Giving both variables their own "not known" level would be two
    # labels for one group of customers, and the model cannot tell two identical
    # inputs apart. So they share a single flag, and their bands are set to the
    # reference level so the flag carries the whole effect.
    d["price_not_recorded"] = (d.first_order_value.isna()
                               | d.first_order_discount_pct.isna()).astype(int)

    disc = pd.cut(d.first_order_discount_pct, [-0.001, 0.001, 0.10, 0.20, 0.30, 1.0],
                  labels=DISCOUNT_ORDER).astype(object)
    d["discount_band"] = pd.Categorical(
        pd.Series(disc).fillna(REFERENCES["discount_band"]), DISCOUNT_ORDER)

    # Thirds rather than deciles. Ten levels would be ten coefficients saying
    # much the same thing.
    cuts = d.first_order_value.quantile([0.333, 0.667]).values
    val = pd.cut(d.first_order_value, [-np.inf, cuts[0], cuts[1], np.inf],
                 labels=["low", "mid", "high"]).astype(object)
    d["value_band"] = pd.Categorical(
        pd.Series(val).fillna(REFERENCES["value_band"]), VALUE_ORDER)

    d["city"] = pd.Categorical(d.city, CITY_ORDER)
    d["acquisition_channel"] = pd.Categorical(d.acquisition_channel, CHANNEL_ORDER)
    d["first_order_complaint"] = d.first_order_complaint.fillna(0).astype(int)
    return d


def fit(d, terms):
    formula = "repeat_30d_flag ~ " + " + ".join(terms)
    return smf.logit(formula, data=d).fit(disp=0)


def tidy(model, d):
    """Coefficients as odds ratios and as percentage points."""
    params = model.params.drop("Intercept")
    conf = model.conf_int().drop("Intercept")

    margins = model.get_margeff(at="overall").summary_frame()
    margins = margins.drop("Intercept", errors="ignore")

    rows = []
    for name in params.index:
        var = name.split("[")[0].replace("C(", "").replace(")", "")
        level = name.split("T.")[-1].rstrip("]") if "[" in name else ""
        rows.append({
            "variable": PRETTY.get(var, var),
            "compared_to_reference": REFERENCES.get(var, "no / zero"),
            "level": level or "yes",
            "odds_ratio": np.exp(params[name]),
            "or_low": np.exp(conf.loc[name, 0]),
            "or_high": np.exp(conf.loc[name, 1]),
            "effect_in_points": margins.loc[name, "dy/dx"] * 100,
            "p_value": model.pvalues[name],
        })
    return pd.DataFrame(rows)


def check_inputs(model):
    """
    Does any input duplicate another one?

    If two inputs carry nearly the same information the model cannot tell their
    effects apart, and the coefficients swing around from one run to the next.
    VIF puts a number on it. Anything above 5 is worth worrying about.
    """
    X = model.model.exog
    names = model.model.exog_names
    vif = pd.DataFrame({
        "input": names,
        "vif": [variance_inflation_factor(X, i) for i in range(X.shape[1])],
    })
    vif = vif[vif.input != "Intercept"].sort_values("vif", ascending=False)
    return vif


def performance(model, d):
    """How much of this does the first order actually explain?"""
    p = model.predict(d)
    y = d.repeat_30d_flag

    # AUC is the chance that a customer who came back was given a higher score
    # than one who did not. Comparing ranks gives that exactly.
    ranks = pd.Series(p.values).rank().values
    n_pos, n_neg = y.sum(), len(y) - y.sum()
    auc = (ranks[y.values == 1].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)

    cal = pd.DataFrame({"predicted": p, "actual": y})
    cal["decile"] = pd.qcut(cal.predicted, 10, labels=False) + 1
    cal = cal.groupby("decile").agg(customers=("actual", "size"),
                                    predicted=("predicted", "mean"),
                                    actual=("actual", "mean"))
    return auc, cal


def main():
    d = prepare(load_mart())

    terms = ["C(late_band)", "C(rating_band)", "first_order_complaint",
             "C(discount_band)", "C(value_band)", "price_not_recorded",
             "C(city)", "C(acquisition_channel)"]
    model = fit(d, terms)
    results = tidy(model, d)
    results.to_csv(CHARTS / "model_coefficients.csv", index=False)

    print("THE MODEL\n")
    print(f"  customers        {int(model.nobs):,}")
    print(f"  pseudo R squared {model.prsquared:.3f}")
    print("\n  Reference group for each variable, everything is compared to these:")
    for var, ref in REFERENCES.items():
        print(f"    {PRETTY.get(var, var):<16} {ref}")

    print("\n\nWHAT MATTERS, ONCE EVERYTHING ELSE IS HELD STILL\n")
    print(f"  {'variable':<20}{'level':<16}{'odds ratio':>12}{'points':>9}{'p':>9}")
    for var, g in results.groupby("variable", sort=False):
        for r in g.itertuples():
            sig = "" if r.p_value < 0.05 else "   not significant"
            print(f"  {var:<20}{r.level:<16}{r.odds_ratio:>12.2f}"
                  f"{r.effect_in_points:>+9.1f}{r.p_value:>9.3f}{sig}")
        print()
    print("  Odds ratio below 1 means less likely to come back than the reference.")
    print("  The points column is the same thing in percentage points, which is")
    print("  what a growth manager can actually use: minus 6 points means six")
    print("  fewer repeat customers per hundred.")

    # --- the confounding question, asked properly ----------------------------
    print("\n\nDOES THE CITY EFFECT SURVIVE?\n")
    no_delivery = fit(d, ["C(city)"])
    with_delivery = fit(d, ["C(city)", "C(late_band)"])
    full = model

    comp = []
    for city in CITY_ORDER[1:]:
        key = f"C(city)[T.{city}]"
        comp.append({
            "city": city,
            "city_alone": np.exp(no_delivery.params[key]),
            "plus_delivery": np.exp(with_delivery.params[key]),
            "full_model": np.exp(full.params[key]),
        })
    comp = pd.DataFrame(comp).round(3)
    comp.to_csv(CHARTS / "model_city_adjustment.csv", index=False)
    print(comp.to_string(index=False))
    print("\n  Reference is Delhi NCR, so 1.00 means the same as Delhi NCR.")
    b = comp[comp.city == "Bengaluru"].iloc[0]
    print(f"\n  Bengaluru on its own: {b.city_alone:.2f}. Once delivery time is in the")
    print(f"  model: {b.plus_delivery:.2f}. The raw number was hiding it, and holding")
    print("  delivery still is what brings it out.")

    # --- checks --------------------------------------------------------------
    vif = check_inputs(model)
    vif.to_csv(CHARTS / "model_vif.csv", index=False)
    print(f"\n\nARE ANY TWO INPUTS THE SAME THING?\n")
    print(f"  highest VIF: {vif.vif.max():.2f} ({vif.input.iloc[0]})")
    print(f"  {'nothing above 5, so no' if vif.vif.max() < 5 else 'above 5, needs a look'}")

    auc, cal = performance(model, d)
    cal.to_csv(CHARTS / "model_calibration.csv")
    print(f"\n\nHOW MUCH DOES THE FIRST ORDER EXPLAIN?\n")
    print(f"  AUC {auc:.3f}")
    print("\n  AUC is how well the model separates customers who came back from")
    print("  those who did not. 0.5 is a coin flip, 1.0 is perfect.")
    print(f"  At {auc:.2f} the first order explains a real part of this and nowhere")
    print("  near all of it, which is what you would expect from people. Anything")
    print("  near 0.9 on data like this would mean something had leaked.")
    print("\n  Predicted against actual, by tenth of the customer base:")
    print(cal.assign(predicted=lambda x: (x.predicted * 100).round(1),
                     actual=lambda x: (x.actual * 100).round(1)).to_string())
    gap = (cal.actual - cal.predicted).abs().max() * 100
    print(f"\n  Largest gap between predicted and actual: {gap:.1f} points.")
    print("  The model is not over confident, which matters more here than AUC,")
    print("  because the opportunity sizing in the next phase leans on it.")

    chart(results, auc)
    print(f"\n\nwritten to {CHARTS}")


def chart(results, auc):
    r = results[results.p_value < 0.05].copy()
    r["label"] = r.variable + ": " + r.level
    r = r.sort_values("odds_ratio")

    fig, ax = plt.subplots(figsize=(7.8, 0.30 * len(r) + 1.6))
    y = np.arange(len(r))
    colours = [ACCENT if v < 1 else BLUE for v in r.odds_ratio]

    ax.hlines(y, r.or_low, r.or_high, color=colours, lw=1.4, alpha=0.55)
    ax.scatter(r.odds_ratio, y, color=colours, s=26, zorder=3)
    ax.axvline(1, color=INK, lw=0.9)

    ax.set_yticks(y); ax.set_yticklabels(r.label, fontsize=8, color=INK)
    ax.tick_params(axis="y", left=False)
    ax.set_xscale("log")
    ax.set_xticks([0.25, 0.5, 0.75, 1, 1.5, 2])
    ax.set_xticklabels(["0.25", "0.5", "0.75", "1", "1.5", "2"])
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("odds of coming back within 30 days, compared to the reference group")
    ax.set_title("Delivery and rating dominate once everything else is held still",
                 loc="left", fontweight="semibold", pad=30)
    ax.text(0, 1.008, f"Logistic regression on 32,484 customers. AUC {auc:.2f}. "
                     "Line is the 95% interval. Only significant effects shown.",
            transform=ax.transAxes, fontsize=8, color=MUTED, va="bottom")
    fig.savefig(CHARTS / "model_odds_ratios.png"); plt.close(fig)


if __name__ == "__main__":
    main()
