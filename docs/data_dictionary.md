# Data dictionary

The tables in MySQL, and what every column in the analytical table means.

## The layers

Each layer has one job, and the names say which layer a table belongs to.

| Prefix | Job | Tables |
|---|---|---|
| `raw_` | Hold the CSVs exactly as they arrived, losing nothing | raw_customers, raw_orders, raw_restaurants, raw_delivery, raw_customer_experience |
| `dq_` | Record what is wrong with the raw data | dq_issues |
| `stg_` | Clean and typed. Every treatment in `docs/data_quality.md` is applied here | stg_customers, stg_orders, stg_restaurants, stg_delivery, stg_customer_experience |
| `int_` | Joined together and enriched | int_orders, int_first_orders, int_repeat_orders |
| `mart_` | The analytical table the whole project reads | mart_customer_retention |

Every column in the raw layer is text, including numbers and dates. That looks
wrong and it is deliberate: if `order_value` were a decimal, the 1,280 blank
prices would either fail the load or be silently turned into zero, and a zero is
a lie. As text they arrive exactly as they are and the quality checks can count
them. Types go on in staging, once the bad values have been dealt with on
purpose.

The raw layer also has no primary keys. A primary key would reject the 200
duplicate orders at load time, and then they could never be counted or explained.

## Row counts, and why they differ

| Table | Rows | Why it changed |
|---|---|---|
| raw_customers | 40,080 | |
| stg_customers | 40,000 | 80 duplicates removed |
| raw_orders | 58,250 | |
| stg_orders | 57,988 | 200 duplicates removed, 62 orders dated before signup dropped |
| int_first_orders | 35,026 | customers with at least one delivered order |
| mart_customer_retention | 35,026 | one row per those customers |

Of the 35,026 in the mart, 32,484 are eligible for the KPI. The other 2,542
placed their first order in the last 30 days of data, so their outcome cannot be
known yet. They stay in the table with `is_eligible = 0` rather than being
deleted, which is what makes the exclusion visible.

## mart_customer_retention

One row per customer who placed at least one completed order. This is the table
the Python analysis and Power BI both read.

| Column | What it is | Missing | Example |
|---|---|---|---|
| `customer_id` | Who the customer is. One row per customer, so this is the key. | none | C000002 |
| `signup_date` | When they created an account. | none | 2024-02-08 |
| `city` | One of six. Standardised in staging from sixteen different spellings. | none | Bengaluru, Delhi NCR, Hyderabad, Kolkata, Mumbai, Pune |
| `acquisition_channel` | How they arrived: organic, paid_search, paid_social, referral, offer_campaign. | none | offer_campaign, organic, paid_search, paid_social, referral |
| `first_order_id` | Their first completed order. | none | O0004338 |
| `first_order_datetime` | When that order was placed, to the minute. | none | 2024-02-10 19:17:00 |
| `first_order_date` | The same thing as a date, used for the 30 day window. | none | 2024-02-10 |
| `cohort_month` | Month of the first order. Cohort analysis groups on this. | none | 2024-02 |
| `first_order_value` | What they spent. Empty when the price was missing or impossible. | 847 | 170.33 |
| `first_order_discount` | Discount in rupees. Empty when it was larger than the order. | 864 | 32.82 |
| `first_order_discount_pct` | Discount as a share of the order. Empty when either side is missing. | 865 | 0.1926847883520225 |
| `first_order_payment` | UPI, Card, Cash or Wallet. Standardised from eight spellings. | none | Card, Cash, UPI, Wallet |
| `first_order_hour` | Hour of day, 0 to 23. Lunch and dinner peaks show up here. | none | 19 |
| `first_order_promised_minutes` | How long delivery was promised to take. | 165 | 20.0 |
| `first_order_actual_minutes` | How long it took. Empty when impossible or not recorded. | 179 | 26.0 |
| `first_order_minutes_late` | Actual minus promised. Negative means it arrived early. | 179 | 6.0 |
| `first_order_late_band` | The above grouped into bands, with 'not known' kept as its own group. | none | 1-10 late, 11-20 late, 21-30 late, 31-45 late, 45+ late, early or on t |
| `first_order_rating` | 1 to 5, empty if they did not rate it. Most did not. | 24,938 | 5.0 |
| `first_order_rating_band` | Rating grouped, with 'not rated' kept as its own group. | none | 1-2, 3, 4, 5, not rated |
| `first_order_complaint` | 1 if they complained about that order. | none | 0 |
| `first_order_cuisine` | Cuisine of the restaurant. Empty for orders pointing at a restaurant not in the table. | 36 | South Indian |
| `first_order_price_band` | budget, mid or premium. | 36 | budget, mid, premium |
| `second_order_date` | Their next completed order, at any distance. Empty if there was not one. | 21,619 | 2024-05-17 |
| `second_order_value` | What that order was worth. Used to price a recovered customer. | 21,898 | 639.81 |
| `days_to_second_order` | Days between first and second order, at any distance. | 21,619 | 97.0 |
| `days_to_repeat` | Days to the second order only when it fell inside 30 days. | 25,103 | 9.0 |
| `repeat_30d_flag` | 1 if they came back within 30 days. This is the KPI. | none | 0 |
| `is_eligible` | 1 if they had a full 30 days of data after their first order. The KPI counts only these. | none | 1 |
| `days_observed` | Days between their first order and the end of the data. | none | 384 |

## The intermediate tables

**`int_orders`** is one row per cleaned order, joined to its delivery record,
its rating and its restaurant. It adds `minutes_late`, `discount_pct`,
`order_date`, `order_hour` and `rating_band`.

**`int_first_orders`** is one row per customer: their earliest completed order.
Ties on timestamp are broken by the lower `order_id`, which is arbitrary but
fixed and written down, so the same customer always gets the same first order.

**`int_repeat_orders`** is every completed order that came after a customer's
first, with `days_after_first`. A customer can appear many times here.

## dq_issues

One row per quality check. Nineteen rows, written by `sql/03_data_quality.sql`.

| Column | What it is |
|---|---|
| `check_name` | What was looked for, written as a business problem |
| `source_table` | Which raw table it ran against |
| `rows_affected` | How many rows failed. Zero rows are kept, since a check that passes is still evidence somebody looked |
| `what_it_means` | Why it matters, in a sentence |
| `treatment` | What staging does about it, and why |
