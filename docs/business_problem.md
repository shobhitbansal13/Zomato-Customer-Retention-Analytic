# The business problem

## The situation

A food delivery marketplace operates in six Indian cities. It spends money
acquiring new customers through search, social, referral and offer campaigns.
Those customers arrive, place a first order, and then most of them are never seen
again.

Over the fourteen months in this dataset, 40,000 customers signed up. 4,974 never
completed an order at all. Of the 32,484 who did and who can be judged fairly,
**9,376 came back within 30 days and 23,108 did not.**

Acquisition is working. Retention is not.

## Who is asking

The customer growth team. Their problem, in their words:

> We are acquiring new customers but not all of them place a second order. We
> need to understand what separates the customers who return from the ones who do
> not, and which single thing to fix first.

Note what they are not asking for. Not a report on how the business is doing, not
a set of dashboards, not a model that predicts churn. They want to know what to
change on Monday.

## Why the second order specifically

A customer who orders twice behaves differently from one who orders once. The
first order tells you the marketing worked. The second tells you the product did.

Thirty days is the window because food delivery is a high frequency category.
Somebody who is going to make a habit of it does so quickly, and the data bears
that out: half of everybody who returns has done so by day 10. Waiting 90 days to
judge would mean waiting three months to learn something that was decided in two
weeks.

Thirty days is still a convention, and `docs/methodology.md` says so plainly.

## The question, written once

> Why do some newly acquired customers place a second order within 30 days while
> others do not, and what should the business do about it?

Everything in this repository exists to answer that. The KPI, the cleaning rules,
the model, the dashboard.

## What is deliberately not in scope

A retention question can turn into a general analytics project very quickly, and
then it answers nothing. These were left out on purpose:

- Restaurant profitability and restaurant ranking
- Marketing return on spend
- Demand forecasting
- Delivery fleet optimisation
- Recommendation engines
- General revenue reporting

Several of these appear as *variables* because they might explain retention.
Acquisition channel is in the model. Restaurant cuisine and price band are
tested. Delivery time is the central finding. But none of them is analysed for
its own sake.

The test applied throughout: does this help explain why a customer came back? If
not, it does not go in.

## What a good answer looks like

The growth team can act on four things:

1. **A number they can track.** One KPI, defined precisely enough that two people calculating it get the same answer.
2. **A ranked list of what separates the two groups**, with the ones that are actually explained by something else marked as such.
3. **One recommendation**, specific enough to brief a team on, with a target segment and a way of telling whether it worked.
4. **The size of the prize**, with the assumptions visible so they can argue with them.

What would not be a good answer: a list of eight correlations, a churn model with
an impressive accuracy figure, or a dashboard that shows what happened without
saying what to do.

## The honest framing

This is a portfolio project and the data is synthetic. No public dataset has
customers, order timestamps, delivery performance and ratings in one place, so
the data was generated. `data/README.md` explains why and how it behaves.

The business situation above is a simulation of a problem a food delivery
marketplace would plausibly have. The analysis is real work on invented data.
What it demonstrates is the method: defining a metric so it holds up, cleaning
data without hiding what was wrong with it, telling a driver from a coincidence,
and turning a finding into a decision somebody could actually take.
