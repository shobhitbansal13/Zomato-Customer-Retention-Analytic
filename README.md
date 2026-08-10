# Customer retention analysis for a food delivery marketplace

**Why do some new customers order again within 30 days while others do not, and
what should the business do about it?**

A marketplace signs up 40,000 new customers. 71 in every 100 never place a second
order inside a month. This works out what separates the two groups, what the gap
is worth, and which single thing to fix first.

MySQL 8 · Python · Power BI · 58,250 orders · 32,484 customers in the analysis

> The data is synthetic. No public dataset has customers, order timestamps,
> delivery performance and ratings together, so it was generated. Why, and how it
> behaves, is in [`data/README.md`](data/README.md). The findings demonstrate a
> method rather than describe real customers.

![Retention dashboard](powerbi/screenshots/dashboard.png)

---

## The answer

**Bengaluru has the worst delivery times in the business and the best customers
underneath them.**

| City | First orders 10+ min late | Repeat rate | Repeat rate when delivery was on time |
|---|---|---|---|
| **Bengaluru** | **44.6%** | 29.8% | **37.4%** |
| Mumbai | 35.6% | 28.8% | 34.7% |
| Kolkata | 27.6% | 25.8% | 29.3% |
| Delhi NCR | 24.3% | 28.5% | 32.9% |
| Pune | 21.4% | 28.5% | 32.9% |
| Hyderabad | 18.9% | 30.4% | 33.6% |

Rank cities on repeat rate and Bengaluru looks average. Look only at customers
whose food arrived on time and it is the best city in the business. Its own slow
deliveries were hiding that.

**Recommendation:** guarantee delivery time on first orders in Bengaluru and
Mumbai, and run it as a controlled test rather than a rollout. Worth about 97
extra repeat customers per 10,000 acquired. Full argument, including the four
options rejected and how you would know if it worked, in
[`docs/business_recommendations.md`](docs/business_recommendations.md).

---

## Findings

**30 day repeat rate: 28.86%**, 95% confidence interval 28.37% to 29.36%.

**Delivery time is the strongest thing the business controls.** Holding city,
channel, rating, discount and order value still, a first order more than 45
minutes late is associated with about 26 fewer repeat customers per hundred than
one that arrives on time.

| First order delivery | Repeat rate |
|---|---|
| Early or on time | 33.6% |
| 1 to 10 minutes late | 30.8% |
| 11 to 20 late | 25.2% |
| 21 to 30 late | 20.4% |
| 31 to 45 late | 13.9% |
| More than 45 late | 7.6% |

**Discounting looks worse than it is.** Compare discount bands directly and the
repeat rate falls 8.9 points. Inside a single acquisition channel it falls 3.1.
Offer campaigns discount hardest and also bring in the least loyal customers, so
the discount was taking the blame for the channel.

![Discount confounded by channel](outputs/analysis_outputs/discount_confounded_by_channel.png)

**The window is two weeks, not four.** Half of everyone who returns has done so
by day 10, and 74% by day 14. An intervention firing three weeks after the first
order is aimed at the tail.

![When customers come back](outputs/analysis_outputs/return_curve.png)

**Retention is flat.** Thirteen monthly cohorts, trend −0.17 points per month,
confidence intervals overlapping. The last cohort sits below the rest and a chi
square test calls it significant, p = 0.008, but Cramér's V is 0.015. On 32,000
customers almost anything is significant, so the effect size is what matters. One
month below average is not a trend.

Full write up, including three hypotheses reported as they came out and seven
things that were checked and found nothing:
[`docs/analytical_findings.md`](docs/analytical_findings.md).

---

## The KPI

**30 day repeat rate** = new customers who place another completed order within
30 days of their first, divided by all eligible new customers.

The definitions that decide the number:

- **Completed order** is `order_status = 'delivered'`. Cancelled and failed are excluded from both the top and the bottom of the fraction.
- **First order** is the earliest completed order. Ties broken by lower `order_id`.
- **Repeat window** is later in time than the first order and no more than 30 days after it. A second order the same day counts.
- **Eligible** means the customer had a full 30 days of data after their first order. 2,542 customers whose first order fell in the last 30 days are excluded from the KPI and kept in the table with a flag, so the exclusion is visible rather than hidden.

That last rule is what stops the newest cohorts showing a fake collapse. Full
reasoning in [`docs/methodology.md`](docs/methodology.md).

---

## How it fits together

```
data/raw/*.csv          five files, deliberately messy
      |
MySQL  raw layer        loaded as text, nothing lost           sql/01, 02
      |
       quality          19 checks, 6,912 problem rows found    sql/03
      |
       staging          cleaned, typed, keys added             sql/04
      |
       intermediate     joined, first orders identified        sql/05
      |
       mart             one row per customer                   sql/06
      |
      +--> sql/07_analysis.sql        the same numbers in SQL
      +--> python/03_eda.py           retention, cohorts, drivers
      +--> python/04_statistical_analysis.py   the model
      +--> python/05_opportunity_sizing.py     what it is worth
      +--> powerbi/                   three page dashboard
```

**Every published number is calculated twice**, once in SQL and once in pandas,
and the two are compared. The mart is checked customer by customer rather than on
totals: 35,026 rows, zero disagreements.

---

## Repository

| Folder | What is in it |
|---|---|
| `sql/` | Seven files, MySQL 8, numbered in run order |
| `python/` | The analysis: EDA, the model, opportunity sizing |
| `docs/` | Business problem, methodology, data dictionary, data quality, findings, recommendation |
| `powerbi/` | A Power BI project with the full data model and 20 measures, plus the page spec |
| `outputs/` | Every number behind every chart, as CSV |
| `data/` | The five raw files and the exported mart |

## Running it

```bash
pip install -r requirements.txt
```

1. Run `sql/01` to `sql/06` in MySQL Workbench, in order. `sql/02_raw_layer.sql` explains what to do if `LOAD DATA LOCAL INFILE` is blocked, which it usually is.
2. Export `mart_customer_retention` to `data/processed/mart_customer_retention.csv`. `sql/07_analysis.sql` has the instructions. A copy is already committed, so this is optional.
3. Run the Python:

```bash
python python/03_eda.py
python python/04_statistical_analysis.py
python python/05_opportunity_sizing.py
```

4. Open `powerbi/zomato_retention.pbip` in Power BI Desktop.

---

## What this cannot say

The data is synthetic, so the findings show how the analysis works rather than
how real customers behave.

Even with real data, this is observational. Late deliveries and low repeat rates
go together, and the association survives adjusting for city, channel, rating,
discount, order value, cuisine and order hour. That is not the same as proving
one causes the other, which is exactly why the recommendation is a controlled
test rather than a rollout.

The model reaches an AUC of 0.627. The first order explains a real part of
whether somebody comes back and nowhere near all of it. Food quality, competitor
offers and whether somebody moved house are not in the data.
