# Data

The data in `raw/` is synthetic. It is not Zomato data, and none of the numbers
in this project are real Zomato numbers. This is a portfolio project built to
look like a real retention analysis for a food delivery marketplace.

## Why the data is synthetic

I looked for real public data first. Nothing works:

| Source | Problem |
|---|---|
| Zomato restaurant data on Kaggle | Restaurants only. No customers, no orders, no dates. |
| Olist Brazilian e-commerce | Real orders, delivery times and reviews, but it is online shopping, not food delivery, and almost nobody buys twice. Nothing to measure. |
| Instacart | People do reorder, but there are no real dates, no delivery times, no ratings and no marketing channel. |

The question needs four things in one dataset: who the customer is, when they
ordered, how the delivery went, and how they rated it. No public dataset has all
four, so the data was generated instead.

## What that means for the findings

The data was built from a set of rules, so the analysis is recovering patterns
that exist by construction. The findings are an example of how the analysis
works, not evidence about how real customers behave.

What the project shows is the process: how the KPI is defined, how bad data is
handled, how the customer table is built, how one variable is checked against
another before drawing a conclusion, and how a finding turns into a number the
business can act on. Better to say that plainly than let the results look like
more than they are.

## How the data behaves

Worth knowing before reading the analysis, because it shapes what the numbers can
and cannot say.

Whether a customer comes back is not decided by a rule like "late delivery means
they leave". Each customer has a chance of returning, built from their first
order experience, and the outcome is drawn from that chance. So a customer with a
good first order can still leave, and a customer whose food turned up late can
still come back. Roughly 3 in 10 return within 30 days.

Things that move the chance up: a high rating, a fast delivery, a larger first
order, arriving through referral or organic search. Things that move it down: a
late delivery, a complaint, a heavy discount, arriving through an offer campaign.
There is also a random element standing in for everything a real company never
gets to measure, such as whether the food was any good or whether a competitor
sent a voucher that week.

Two things about the data make the analysis harder in ways that are realistic:

**Discount and marketing channel move together.** Offer campaigns hand out the
biggest discounts and also bring in the least loyal customers. So a plain
comparison of discount bands will blame the discount for something the channel is
doing. Every channel does give discounts across a wide range, so the comparison
can be made properly by looking within a channel rather than across all of them.

**The city with the worst traffic does not have the worst customers.** Bengaluru
has by far the slowest deliveries, which holds its repeat rate down, but its
customers are the strongest of the six cities once delivery time is accounted
for. Ranking cities on the raw number gives a different answer from ranking them
after adjusting.

**Ratings are sparse and biased.** Only about 1 order in 4 gets rated, rising to
about 2 in 3 when there was a complaint. People who had a bad experience rate
more often, so the rated orders are not a fair sample of all orders. Any
conclusion drawn from ratings is weaker than the row count suggests.

## The files

| File | One row is | Rows |
|---|---|---|
| `raw/customers.csv` | a customer | 40,080 |
| `raw/orders.csv` | an order | 58,250 |
| `raw/restaurants.csv` | a restaurant | 1,200 |
| `raw/delivery.csv` | an order | 57,790 |
| `raw/customer_experience.csv` | an order **that was rated**, so most orders are not in here | 16,815 |

Those row counts include the duplicates and broken records described below. What
every column means is in `docs/data_dictionary.md`.

## The data is deliberately messy

A real export is never clean, so this one is not either. Every problem below is
found, counted and fixed in the SQL layer, and written up in
`docs/data_quality.md`.

| Problem | Rows |
|---|---|
| Payment method written four different ways | 2,206 |
| City spelled inconsistently. Six cities, sixteen spellings, including `Bangalore`, `BENGALURU` and `" Mumbai"` with a leading space. | 1,634 |
| Order with no price on it | 1,280 |
| Order status in mixed case, `DELIVERED` and `delivered` | 902 |
| Order with no delivery record | 265 |
| The same order appearing twice | 200 |
| The same customer appearing twice | 80 |
| Discount larger than the order itself | 73 |
| Order dated before the customer signed up | 62 |
| Duplicate order where the two copies disagree on the status | 57 |
| Order pointing at a restaurant that is not in the restaurants table | 55 |
| Price of zero or a negative price | 45 |
| Delivery that took no time at all, or over five hours | 35 |
| Rating outside the 1 to 5 scale | 18 |

6,912 problem rows in total.

## Reading the data

The CSVs are committed, so the SQL and the analysis run without any setup beyond
loading them into MySQL. `sql/02_raw_layer.sql` does the loading.
