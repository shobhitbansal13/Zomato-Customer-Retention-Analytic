# Data quality

What is wrong with the raw data, how much of it there is, and what was done
about it.

The checks are in `sql/03_data_quality.sql`. They write to a table called
`dq_issues`, so the counts below can be reproduced by running the file rather
than taken on trust.

## How this works

Nineteen checks run against the raw tables. They find problems and count them.
They do not fix anything. Fixing happens in the staging layer, in
`sql/04_staging_layer.sql`.

The two are kept apart on purpose. If the checks also cleaned, then the report
would describe data that no longer exists, and there would be no way to show how
bad the input was.

Each check is written as a business problem rather than a file problem. "An order
dated before the customer signed up" is something a person has to make a decision
about. "Null in column 4" is not.

## What was found

6,912 problem rows. Fourteen of the nineteen checks found something.

| Rows | Problem | What was done |
|---|---|---|
| 2,206 | Payment method written four different ways: `UPI` and `upi`, `Card` and `CARD`, `Cash` and `Cash on Delivery`, `Wallet` and `wallet` | Map each spelling to one label |
| 1,634 | City spelled inconsistently. Six cities, sixteen spellings, including `Bangalore`, `BENGALURU` and `" Mumbai"` with a leading space | Trim spaces, fix casing, map Bangalore to Bengaluru |
| 1,280 | Order with no price on it | Keep the order, leave the price empty |
| 902 | Order status in the wrong case, `DELIVERED` instead of `delivered` | Lowercase it |
| 265 | Order with no delivery record | Keep the order, delivery time stays empty |
| 200 | The same order in the file twice | Keep one row per order |
| 80 | The same customer in the file twice | Keep one row per customer |
| 73 | Discount larger than the order itself | Remove the discount, flag the order |
| 62 | Order dated before the customer signed up | Drop the order |
| 57 | Duplicate order where the two copies disagree on the status | Keep the cancelled version |
| 55 | Order pointing at a restaurant that is not in the restaurants table | Keep the order, restaurant details stay empty |
| 45 | Price of zero or a negative price | Treat as missing |
| 35 | Delivery that took no time, or more than five hours | Remove the delivery time, keep the order |
| 18 | Rating outside the 1 to 5 scale, such as 0 or 6 | Remove the rating, the order counts as unrated |

## The decisions worth explaining

Most of the treatments above are obvious. Five are judgement calls, and these are
the ones to be able to defend.

### Two copies of an order that disagree

Fifty-seven orders appear twice with a different status each time. One row says
`delivered`, the other says `cancelled`. A plain duplicate is easy, you keep one.
This is a decision about which one is true.

**Cancelled wins.** A cancellation is normally an update to an order that was
already recorded, so the later state is the real one.

Fifty-seven rows sounds too small to matter. It is not, necessarily. If one of those is
somebody's first order, then treating it as delivered would count that person as
an acquired customer when they never actually received anything, and the repeat
rate would be measured against a slightly wrong population.

### An order with no price still counts as an order

1,280 orders have no price, and another 45 have a price of zero or less, which is
treated the same way.

They stay in. The repeat rate is about whether somebody ordered again, not about
what they spent, so a missing price does not stop the order counting. What it
does do is take that order out of any average spend figure.

Dropping them would have been easier and wrong. It would remove real orders from
the denominator of a KPI that does not depend on price.

### An order with no restaurant still counts as an order

55 orders point at a restaurant that is not in the restaurants table.

The customer still ordered, so the order stays. Cuisine and price band come
through empty, and in the analysis those orders sit in their own group rather
than being dropped or lumped in with a real cuisine.

### Missing delivery times get their own group

265 orders have no delivery record, and 35 more have a delivery time that cannot
be true.

Both end up with no delivery time. In the analysis they become a category called
"not known" rather than being excluded. If they were excluded, the delivery time
analysis would quietly be based on a different set of customers from every other
analysis, and nobody reading a chart would know.

### Orders dated before signup are dropped

62 orders are dated before the customer's signup date, some by as much as 45
days.

These are dropped rather than corrected. There is no way to know whether the
order date is wrong or the signup date is wrong, and guessing would be worse than
losing 62 rows out of 58,250. Leaving them in is the real danger: the KPI depends
on identifying each customer's first order, so an order that never happened could
become somebody's first order and shift their whole 30 day window.

## Five checks found nothing

These stay in the file rather than being deleted. A check that passes is still
evidence that somebody looked.

- Negative discounts or delivery fees
- Delivery records for orders that do not exist
- Orders with no customer attached
- Promised delivery times of zero or less
- Ratings for orders that do not exist

## Not a data quality problem

Two things get excluded later in the pipeline, and neither belongs in this
report.

**Cancelled and failed orders.** These are real records of things that really
happened. They are excluded from the repeat rate because the KPI counts completed
orders, but that is a business definition, not a data fault. They stay in the raw
and staging layers and can be counted separately.

**Customers whose first order falls in the last 30 days of data.** They have not
had a full 30 days to come back, so their outcome cannot be known yet. They are
kept in the tables with a flag and excluded from the KPI only. This is explained
in `docs/methodology.md`.

## A trap worth knowing about

The first run of the checks against MySQL came back with roughly half the problem rows expected, and the "order status in the wrong case" check found nothing
at all.

The reason is that MySQL's default collation ignores case. So `DELIVERED` counts
as equal to `delivered`, `upi` counts as equal to `UPI`, and `BENGALURU` counts
as equal to `Bengaluru`. All three checks were looking for exactly those
differences, and MySQL was telling them there was nothing there.

The fix is `COLLATE utf8mb4_bin`, which forces an exact comparison. Worth
remembering, because the failure is silent. Nothing errors. The checks just quietly
report that the data is cleaner than it is.

## How the counts were checked

The same nineteen checks were written twice, once in SQL and once in pandas, and
run separately. All nineteen agree.

That matters because the SQL was written to run on MySQL, which was not available
while the project was being built. Two independent implementations producing the
same 6,912 rows is reasonable evidence that the logic is right, rather than
consistently wrong in the same way twice.
