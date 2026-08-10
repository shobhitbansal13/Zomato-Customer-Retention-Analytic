# What the analysis found

Every number here comes from `python/03_eda.py`, `python/04_statistical_analysis.py` and
`python/05_opportunity_sizing.py`, and the same figures are produced independently in
`sql/07_analysis.sql`. The data is synthetic, which is explained in
`data/README.md`, so these are findings about a method rather than about real
customers.

## The starting point

| | |
|---|---|
| Customers | 40,000 |
| Signed up but never completed an order | 4,974 |
| Placed a first order | 35,026 |
| Excluded, first order too recent to judge | 2,542 |
| Eligible for the KPI | 32,484 |
| Came back within 30 days | 9,376 |
| **30 day repeat rate** | **28.86%**, 95% interval 28.37% to 29.36% |

About 71 in every 100 customers the business pays to acquire never place a second
order inside a month.

## Three things that were true before any hypothesis was tested

**The window is two weeks, not four.** Half of everyone who comes back has done
so by day 10. By day 14 the rate is 21.3% out of an eventual 28.9%, which is 74%
of everybody who will ever return inside the window. Anything designed to change
behaviour has to land in the first fortnight. A voucher arriving on day 25 is
aimed at the tail.

**Retention is flat.** Thirteen monthly cohorts, first at 29.5% and last at
26.7%, trend −0.17 points per month, confidence intervals overlapping. Nothing
broke and nothing improved.

The last cohort sits below the rest and looked like the start of a decline. A chi
square test says the gap is bigger than chance would usually produce, p = 0.008,
but Cramér's V comes out at 0.015, which is tiny. On 32,000 customers almost any
gap is significant, so the size matters more than the p value. One month below
average is not a trend.

The flatness is itself the finding. This is a standing problem rather than a
recent regression, so it needs a fix rather than a rollback, and the whole period
can be pooled for the driver analysis without worrying about drift.

**Not rating an order is not a bad sign.** Customers who left no rating repeat at
29.7%, between the 4 star group and the 5 star group. Not rating is what an
ordinary experience looks like. Keeping unrated as its own group rather than
treating it as missing data was the right call, and it kept 23,000 customers in
the analysis.

## The hypotheses

These were written after the profiling and before the model, and they are
reported as they came out.

### H1. Longer first order delivery times are associated with lower repeat rates

**Supported, and it is the strongest thing in the data.**

| First order delivery | Customers | Repeat rate |
|---|---|---|
| Early or on time | 8,956 | 33.6% |
| 1 to 10 minutes late | 13,591 | 30.8% |
| 11 to 20 late | 5,858 | 25.2% |
| 21 to 30 late | 2,278 | 20.4% |
| 31 to 45 late | 1,159 | 13.9% |
| More than 45 late | 471 | 7.6% |

A clean ladder with no reversals. In the model, holding city, channel, rating,
discount and order value still, a first order more than 45 minutes late is
associated with about 26 fewer repeat customers per hundred than one that arrives
on time.

### H2. A poor first order experience is associated with lower repeat rates

**Supported, with a caveat that matters.**

A 1 or 2 star rating is associated with about 16 fewer repeat customers per
hundred than not rating at all. A complaint is associated with about 13 fewer.

The caveat: only about one order in four is rated, and rating happens far more
often after something went wrong. So the rated group is not a fair sample of
customers, and any conclusion drawn from ratings is weaker than the row count
suggests. Rating is also downstream of delivery, since people rate badly when
food arrives late, so the two are not independent explanations of the same thing.

Delivery is the more useful of the two, because it is something the business
controls directly. A rating is a symptom.

### H3. Heavier first order discounting does not buy retention

**Partly supported, and the honest version is much smaller than the raw number.**

Compare discount bands directly and the repeat rate falls 8.9 points from no
discount to 30% or more. That looks like a clear case against discounting.

It is mostly not the discount. Offer campaigns hand out the deepest discounts and
also bring in the least loyal customers. Inside a single acquisition channel the
gap averages 3.1 points instead of 8.9. In the model, after holding channel and
everything else still, only the top two discount bands are significant at all,
and the effect at 30%+ is about 3 fewer repeat customers per hundred.

So heavy discounting is associated with slightly worse retention, and most of
what the raw comparison showed was the channel taking the blame elsewhere.

## The finding nobody was looking for

City looked like the weakest driver of the eight tested, a 4.6 point spread
between best and worst. It was hiding the largest opportunity in the data.

| City | Customers | Avg minutes late | Repeat rate | Repeat rate when the delivery was on time |
|---|---|---|---|---|
| Hyderabad | 4,230 | 4.7 | 30.4% | 33.6% |
| **Bengaluru** | **6,461** | **12.8** | **29.8%** | **37.4%** |
| Mumbai | 7,143 | 9.6 | 28.8% | 34.7% |
| Delhi NCR | 8,526 | 6.3 | 28.5% | 32.9% |
| Pune | 3,531 | 5.5 | 28.5% | 32.9% |
| Kolkata | 2,593 | 7.2 | 25.8% | 29.3% |

Bengaluru has the worst delivery performance of the six cities by a wide margin,
and the best customers underneath it. When the food arrives on time, 37.4% of its
new customers come back, better than anywhere else.

The model agrees and puts it more precisely. Bengaluru's odds of a repeat,
compared with Delhi NCR:

| | Odds ratio |
|---|---|
| City on its own | 1.06 |
| City plus delivery time | 1.24 |
| Full model | 1.26 |

On its own Bengaluru looks unremarkable. Add delivery time and the effect appears.
Its own slow deliveries were masking how good its customers are.

This is worth understanding rather than memorising, because it runs against the
usual story. Adjusting for a confounder normally makes an effect smaller. Here it
makes it bigger, because the two forces pull in opposite directions: good
customers push the repeat rate up, slow delivery pushes it down, and the raw
number is the two cancelling out.

## How much of this the first order explains

The model reaches an AUC of 0.627. AUC is the chance that a customer who came
back was scored higher than one who did not, where 0.5 is a coin flip and 1.0 is
perfect.

0.63 means the first order explains a real part of whether somebody returns and
nowhere near all of it. That is what customer behaviour looks like. Food quality,
what a competitor was offering that week, whether somebody moved house, none of
that is in the data. A model scoring 0.9 on a dataset like this would be one
where something had leaked.

Calibration matters more here than AUC, because the opportunity sizing is built
on these predictions. Across ten equal groups the largest gap between predicted
and actual repeat rate is 1.5 points, so the model is not over confident.

## What was checked and found nothing

Reported because a list of only the things that worked is a list somebody has
been picking through.

- Cuisine: 6.6 point spread, no clear pattern
- Restaurant price band: 5.4 points, budget lowest at 26.7%
- Order value: real but modest, 9.9 points across deciles, and about 3 points in the model
- A rating of 4 versus no rating at all: no significant difference
- Discounts below 20%: no significant effect
- Hyderabad and Pune against Delhi NCR: no significant difference
- Whether the price was recorded at all: no significant difference, which is a check rather than a finding, since a missing price should not predict behaviour

## What this cannot say

The data is observational. Nothing here is evidence that late delivery *causes*
customers to leave, only that the two go together, and that the association
survives adjusting for everything else measured.

The obvious alternative explanation is that late deliveries happen more often in
places or at times where customers were less likely to return anyway. City,
channel, order hour and cuisine are all in the model, which covers part of that,
but not all of it. The only way to settle it is to improve delivery times for a
randomly chosen group and see what happens, which is what the recommendation asks
for.
