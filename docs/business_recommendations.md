# Recommendation

One recommendation, because a list of five is a way of avoiding the decision.

---

## Do this

**Put a delivery time guarantee on first orders in Bengaluru and Mumbai, and
measure it as a test rather than rolling it out.**

Concretely: for a randomly chosen half of new customers in those two cities,
treat the first order as a priority job. Tighter courier assignment, no batching
with a second delivery, and a realistic promised time rather than an optimistic
one. Leave the other half as they are. Compare the 30 day repeat rate after three
months.

## Why this and not something else

**Delivery is the largest thing in the data that the business controls.**

Rating separates customers more sharply, but a rating is a symptom. You cannot
instruct a team to raise ratings. You can instruct a team to deliver on time, and
the ratings follow, because a late delivery is what produces a bad rating in the
first place.

Acquisition channel is the third largest driver and the business can act on it,
but shifting spend away from offer campaigns means acquiring fewer customers
overall. That is a different decision with its own trade off, and it belongs in a
separate piece of work.

Discounting looked like an obvious target until it was tested properly. Most of
the apparent effect was the channel rather than the discount, and what remains is
about 3 points at the deepest level. Cutting discounts to chase that would mean
acquiring fewer customers to save a small retention effect.

**Bengaluru and Mumbai, because that is where the loss is concentrated.**

| City | New customers | First orders more than 10 min late | Repeat rate when on time |
|---|---|---|---|
| Bengaluru | 6,461 | 44.6% | 37.4% |
| Mumbai | 7,143 | 35.6% | 34.7% |
| Kolkata | 2,593 | 27.6% | 29.3% |
| Delhi NCR | 8,526 | 24.3% | 32.9% |
| Pune | 3,531 | 21.4% | 32.9% |
| Hyderabad | 4,230 | 18.9% | 33.6% |

Bengaluru is the case for the whole thing. Nearly half its first orders arrive
more than ten minutes late, and when they arrive on time its customers come back
at a higher rate than any other city. Those are the best customers in the
business and they are being lost to the worst deliveries in the business.

Mumbai is the same shape with a smaller gap, and it carries more customers.

**First orders only, because that is where the effect is concentrated.**

Every customer has exactly one first order, and the first order is what the
retention question is about. Prioritising every order in two cities would cost
far more and dilute the effect across customers who have already decided to stay.

## Who it targets

New customers placing a first order in Bengaluru or Mumbai. On the volumes in
this dataset that is 13,604 customers over the period, of whom 5,425 currently
get a first delivery more than ten minutes late.

## What it might be worth

Stated per 10,000 new customers acquired, because this dataset is a sample and an
absolute total from it would be misleading.

| | |
|---|---|
| Extra repeat customers | about 97 |
| Incremental order value | about 35,300 |
| Repeat rate | 28.86% to 29.84% |

That assumes a third of the lateness is fixable and uses the model adjusted
uplift of 9.8 points rather than the raw 11.7 point gap between the groups, since
part of the raw gap is the kind of customer rather than the delivery.

Both assumptions are argued in `outputs/opportunity_sizing.csv`, along with a
grid running from a 10% fix rate to 75% and from a 5 point uplift to 11.7. Every
cell in that grid is positive. The size of the prize moves, the direction does
not, so the decision does not depend on getting the assumption exactly right.

**This is a floor, not a middle estimate.** It counts the second order only, when
a customer who returns once tends to keep ordering. And it counts one 30 day
window, when the fix would apply to every cohort acquired afterwards.

## How to tell whether it worked

The measure is the 30 day repeat rate for new customers in the test group against
the control group, using the definition in `docs/methodology.md` without
modification.

Three months of acquisition in two cities is enough to detect a 3 point
difference. The estimate here is about 1 point across the whole base, but the
test group is the late half of two cities, where the effect should be several
times that.

Two things to watch that would make a positive result misleading:

- **Promised times quietly getting longer.** Lateness is measured against the promise, so a team under pressure can hit the target by promising 45 minutes instead of 30. Track actual delivery minutes as well as lateness.
- **Priority handling in the test group slowing everyone else down.** Couriers are a fixed resource. Track delivery times for non-test orders in the same cities.

## What could be wrong with this

**The data is synthetic.** This is a portfolio project. The finding shows how the
analysis works, not how real customers behave. See `data/README.md`.

**Association is not cause.** Late deliveries and low repeat rates go together,
and the association survives adjusting for city, channel, rating, discount, order
value, cuisine and order hour. It could still be that late deliveries happen more
often in places or at times where customers were less likely to return anyway.
That is precisely why the recommendation is a controlled test rather than a
rollout.

**The model explains part of this, not most of it.** AUC 0.627. Food quality,
competitor offers, whether somebody moved house, none of that is measured.
Fixing delivery will not fix retention on its own.

**One number in the sizing is a guess.** Nobody has measured how much of the
lateness is actually fixable. A third is a placeholder until operations gives a
real figure, which is why the sensitivity grid is there.

**The cost side is missing.** Priority routing has a price and this analysis does
not know what it is. The opportunity figure is a ceiling on what the business
could pay for the fix, not a net gain.

## What was considered and rejected

**Send a discount to customers whose first order arrived late.** It treats the
symptom, and the discount analysis suggests vouchers do not buy loyalty. It also
arrives after the damage.

**Cut spend on offer campaign acquisition.** The effect is real, about 12 fewer
repeat customers per hundred compared with organic. But it reduces the number of
customers acquired, which is a growth decision rather than a retention one, and
it needs a full acquisition cost comparison to answer properly.

**Chase ratings.** Nothing a team can be told to do, only one order in four is rated, and
the rated sample skews towards people who had a bad experience.

**Do something about Kolkata**, which has the lowest repeat rate at 25.8%. Its
delivery times are close to average, so the problem there is something this data
does not measure. Worth a separate look rather than a guess.
