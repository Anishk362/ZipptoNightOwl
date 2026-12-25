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
(none yet)
