# AI log

Tool: Claude. It wrote the SQL, Python, dashboard, tests and the first draft of the report (25 Dec 2026).

## Where AI was wrong
- Before seeing the data: said refund rows carry the parent's `order_id`. They carry `<order_id>-R`. The sketched join would have matched 0 rows and raised no error. Caught by profiling.
- Expected idle store-nights to be the main margin trap. There are none (0 of 896).
- First run of `experiment.py` failed: it used `fetchone()`, which the installed DuckDB rejects. Caught by the error.
- `report.py` claimed every number came from the pipeline; several in the text were typed by hand. Added `sql/03_report_checks.sql` and a test for them.

- Claimed that de-duplicating on `order_id` alone would delete refunds. Refund ids carry `-R`, so in this data it would not.

- First analysis and memo tested only the CFO's claim, not Growth's habit claim.
- First night-user comparison picked the users from the same weeks it measured. Redone with separate windows.

## Checks run by AI
- Row reconciliation from raw to clean.
- `tests/test_checks.py`: key answers recomputed in pandas without the SQL.
- Audit for duplicates under different order ids, odd ranges and repeated dimension ids: none found. 196 refunds exceed the amount paid, by Rs 4,947 in total.

## My own checks (tick only after doing, and rewrite in your own words)
- [ ] Traced refund O0306630-R to its parent order in the raw file.
- [ ] Recomputed store SGUR00 on 1 Oct by hand: 25 orders, Rs -936.30 after store cost.
- [ ] Re-ran the habit cohort and confirmed that selection weeks and outcome weeks do not overlap.
