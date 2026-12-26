# Analysis plan (written before looking at the data)

Based only on the brief, `questions.md` and `README.md`. Any later change is logged at the bottom with its reason.

## Cleaning order
1. Profile raw files. Count UTC-stamped rows (Q11) before changing anything.
2. Convert timestamps to IST using `source_system`; confirm which source is UTC from hour-of-day patterns.
3. Map city spellings explicitly; cross-check with `stores.csv`.
4. Identify test orders from evidence in the data; record the rule.
5. Remove duplicates (Q10) without collapsing refunds into their parent orders.
6. Aggregate refunds per `order_id`; attribute them to the parent order's time and city.

Every step reports rows before and after. The totals must reconcile.

## Metrics
- Night: 00:00 <= IST time < 04:00. Since launch: from 2026-09-28 00:00 IST.
- Contribution margin per order: total margin / total orders. Night store cost covers every store-night, including those with no orders.
- Q8: "2 or more" means 2 or more night orders.
- Refund effect on margin: check the cost sheet, then state the treatment.

## Experiment
- Unit: assigned user, intention-to-treat, zero-order users included.
- Primary metric: contribution margin per assigned user, before fixed store cost.
- Secondary: conversion, night orders per user, AOV (descriptive, since it only covers users who ordered).
- Checks: sample ratio, pre-launch balance, fee actually waived, promo mix.
- Uncertainty: 95% CI from a user-level bootstrap; Holm correction on secondary tests.
- Novelty: lift by week.

## Decision rules
- Free delivery: roll out if the primary CI is fully above 0; stop if fully below 0; otherwise extend the test.
- Night delivery: keep if night margin per order >= 0; if negative, check city and hour for a positive subset before recommending a stop.

## Changes after seeing the data
- Refund rows use `<order_id>-R`, so they are joined after removing the suffix.
- Test orders: the data has an `is_test` flag (one customer, GMV Rs 1).
- Primary metric read as all orders since launch (night and day). Fixed this after seeing group-level order counts and night margins. Night-only margin per user is also reported and points the same way.
- Refunds: the cost sheet's net revenue leaves them out, so Q6 does too. Because this changes the city result, three treatments are reported.
- City and store scenario (everyone pays Rs 25) added after seeing that night margin was negative. It is exploratory.
- No hour subset is proposed: night store cost is charged per night, not per hour.
- Guardrails by group (on-time, refunds) and the city-level experiment effect added after the main result. Exploratory.

## Habit test (added 26 Dec, after the main results)
The first plan missed the brief's second claim: that nights build a habit. Definitions were written before these queries were run.
- Cohort: customers with a night order in weeks 9-10. Outcomes only from later weeks.
- Persistence: ordered at night again in weeks 13-16, against everyone else.
- Moved or extra: change in day orders and in all orders per week, against everyone else.
- Free delivery: night-active, any-active and day orders in weeks 13-16, by randomised group.
