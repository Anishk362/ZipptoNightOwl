# AI log

Tool: Claude. It wrote the SQL, Python, dashboard, tests and the first draft of the report (25 Dec 2026).

## Where AI was wrong
- Before seeing the data: said refund rows carry the parent's `order_id`. They carry `<order_id>-R`. The sketched join would have matched 0 rows and raised no error. Caught by profiling.
- Expected idle store-nights to be the main margin trap. There are none (0 of 896).
- First run of `experiment.py` failed: it used `fetchone()`, which the installed DuckDB rejects. Caught by the error.
- `report.py` claimed every number came from the pipeline; several in the text were typed by hand. Added `sql/03_report_checks.sql` and a test for them.

## Checks run by AI
- Row reconciliation from raw to clean.
- `tests/test_checks.py`: key answers recomputed in pandas without the SQL.

## My own checks (Anish)
- [ ] Traced one duplicate pair from raw CSV to the clean table.
- [ ] Traced one refund to its parent order.
- [ ] Recomputed one store-night's margin by hand.
