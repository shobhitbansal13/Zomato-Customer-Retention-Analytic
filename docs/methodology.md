# Methodology

The decisions that shape the answer, and why each one was made that way.

## The KPI, word for word

**30 day repeat rate** = new customers who place another completed order within
30 days of their first, divided by all eligible new customers.

This exact wording is used in the SQL, the Python, the documentation and the
Power BI model. It is copied rather than restated from memory, because a
definition that drifts between files is a definition nobody can trust.

| Term | Definition | Why |
|---|---|---|
| New customer | First completed order is inside the analysis window, with no earlier completed order | Retention is about people the business has just paid to acquire |
| Completed order | `order_status = 'delivered'` | A cancelled order is not a customer experience of the product |
| First order | Earliest completed order, ties broken by lower `order_id` | Arbitrary but fixed, so the same customer always gets the same first order |
| Repeat window | Later in time than the first order, and no more than 30 days after it | 30 days suits food delivery, where people order often |
| Eligible | Needs a full 30 days of data after the first order | Without this the newest cohorts look like a collapse |
| Same day repeat | Counts, if it is a different order placed later that day | It is a real second order |
| Cancelled repeat | Does not count | Consistent with the first order rule |

Cancelled and failed orders are excluded from both the top and the bottom of the
fraction. They stay in the raw and staging layers and can be counted separately,
because they are real records of things that really happened, not data faults.

## The eligibility rule, which matters more than it looks

The data ends on 28 February 2025. A customer whose first order was on 20
February has had eight days to come back, not thirty. Counting them as somebody
who did not return would be punishing them for arriving late.

Since everybody acquired in the last month has that problem, including them makes
the most recent cohorts collapse. That artefact is called censoring, and it is
behind a good number of the retention charts on the internet that appear to show
a business falling apart.

So 2,542 customers are excluded from the KPI. They are **kept in the mart with
`is_eligible = 0`** rather than deleted. Deleting them would make every table
consistent and would also hide the fact that the problem was ever there. The cost
is that row counts differ between tables, which is explained in
`docs/data_dictionary.md`.

Trend charts stop 30 days before the data does. That is the rule working, not a
gap in the data.

## Who is in the analysis

```
40,000  customers
         |
  35,026  placed at least one completed order
         |
  32,484  first order not in the last 30 days   <- the analysis population
```

The 4,974 who never completed an order are excluded and reported on their own
line. Signing up and never ordering is a different problem from ordering once and
leaving, and mixing them would make the repeat rate answer neither question.

## Cleaning

Nineteen checks run against the raw data and find 6,912 problem rows. Each one is
counted before it is fixed, and the count and the treatment sit next to each
other in `docs/data_quality.md`.

Two rules govern the whole cleaning layer:

**Nothing is guessed at.** A missing price stays missing. It is not filled with
the average, because an invented number is worse than a gap, and because the
repeat rate does not depend on price anyway.

**Nothing disappears quietly.** Missing delivery times become a category called
"not known" rather than being dropped. If they were dropped, the delivery
analysis would silently be based on a different set of customers from every other
analysis, and nobody reading the chart would know.

## Statistics

Four things, and only because each one changes the answer.

**A range around the headline number.** The repeat rate comes from one sample, so
the true figure sits near it rather than exactly on it. A confidence interval is
that range. The Wilson version is used because the textbook formula misbehaves
when a group is small or the percentage is near 0 or 100, and some of the groups
here are small.

**A test for whether a gap is real.** Chi square, always reported next to
Cramér's V, which measures how large the difference is on a scale of 0 to 1. On
32,000 customers chi square calls almost everything significant, including gaps
far too small to act on. Reporting the p value without the effect size is how a
half point wobble ends up in a business plan.

That pairing earned its place. The January 2025 cohort looked like the start of a
decline: chi square said p = 0.008, Cramér's V said 0.015. Significant and
meaningless at the same time.

**A model that looks at everything at once.** Logistic regression on
`repeat_30d_flag`.

Comparing one variable at a time cannot separate two things that move together.
Bengaluru has slow deliveries and strong customers, so its raw repeat rate is the
two cancelling out, and no crosstab can tell them apart.

- Inputs are bands rather than raw numbers, so "not known" can be its own group and every coefficient is readable without explaining log odds.
- Reference categories are declared in the code and printed in the output: delivery on time, not rated, no discount, mid order value, Delhi NCR, organic. A reader who does not know the reference cannot read the model.
- Results are reported as odds ratios and then converted to percentage points, because a growth manager can use "6 fewer repeat customers per 100" and cannot use a coefficient.
- VIF checks that no two inputs are measuring the same thing. The first run flagged 45.7, because "discount not known" and "price not recorded" were two labels for the same 777 customers. They were collapsed into one flag and the highest VIF is now 2.14.

**An honest read on how much is explained.** AUC 0.627, where 0.5 is a coin flip.
Calibration matters more here, because the opportunity sizing is built on these
predictions: across ten equal groups the largest gap between predicted and actual
is 1.5 points.

Cut on purpose: Mann Whitney. It compares order values between the two groups,
but the repeat rate by order value decile answers the same question in a chart
anyone can read.

No machine learning. It would not answer the question better and it would make
the recommendation harder to defend.

## Confounding, in two steps

**Stratification first**, because it is easy to explain out loud. If discounting
really pushes customers away, the pattern should still be there inside a single
acquisition channel. It mostly is not: 8.9 points across all channels, 3.1 inside
one.

**Then the model**, which holds everything still at once. Where an effect changes
after adjustment, both numbers are shown.

The city result is the one worth understanding. Bengaluru's odds ratio against
Delhi NCR:

| | Odds ratio |
|---|---|
| City on its own | 1.06 |
| City plus delivery time | 1.24 |
| Full model | 1.26 |

Adjusting for a confounder normally makes an effect smaller. Here it makes it
bigger, because good customers push the repeat rate up while slow delivery pushes
it down, and the raw number is the two cancelling out.

## Checking the numbers

The SQL could not be run while the project was being written, since there was no
MySQL available. Three things were done about that.

1. Every number is calculated twice, in SQL and in pandas, and compared. All 19 quality checks agree at 6,912 rows. The mart agrees on all 35,026 customers, checked row by row rather than on totals.
2. The checking scripts read the real SQL files off disk rather than a copy, so editing the SQL and breaking it makes the check fail.
3. The whole chain was then run on real MySQL, which found two bugs the portable check could not.

Those two are worth knowing, because both failed silently rather than erroring.

**MySQL ignores case by default.** `DELIVERED` compares equal to `delivered`, so
three quality checks reported that data was clean when it was not: 3,104 problem
rows instead of 6,912. Fixed with `COLLATE utf8mb4_bin`.

**MySQL strict mode will not cast `'4.0'` to an integer.** Ratings are written
with a decimal point. Fixed by casting through DECIMAL first.

A portable check proves the logic. It does not prove the dialect.

## What this design cannot answer

Association, not cause. The data is observational, so a relationship that
survives adjustment is still a relationship. The only way to settle whether late
delivery drives customers away is to improve delivery for a randomly chosen group
and compare, which is what the recommendation asks for.

Unmeasured things. Food quality, competitor promotions, price sensitivity and
whether somebody moved house are not in the data and could explain part of any
effect.

Ratings are biased. About one order in four is rated, and rating happens far more
often after something went wrong. Any conclusion from ratings is weaker than the
row count suggests.

Thirty days is a convention. It suits food delivery but it is a choice, and a
different window would give a different headline number.
