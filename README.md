# Zippto Night Owl

India AI Open, Round 2, Data Analyst (Build). Should Zippto keep night delivery, and does free delivery pay?

- Report with CFO memo and the 12 answers: [report.pdf](report.pdf)
- Live dashboard: https://zipptonightowl-anish.streamlit.app/
- Analysis plan and later changes: [PLAN.md](PLAN.md)
- AI use: [AI_LOG.md](AI_LOG.md)

## Run it

Put the competition CSVs and `cost_sheet.json` in `data/`, then:

```
pip install -r requirements.txt
python src/run.py          # cleaning, 12 answers, dashboard file
python src/experiment.py   # experiment, scenarios, forecast
python src/habit.py        # Growth's habit claim
python src/report.py       # report.pdf
python -m pytest -q tests
streamlit run app.py
```

| Path | What it does |
|---|---|
| `sql/01_clean.sql` | cleaning and order-level margin |
| `sql/02_questions.sql` | the 12 questions |
| `sql/03_report_checks.sql` | queries behind figures typed in the report |
| `src/experiment.py` | experiment, scenarios, forecast |
| `src/habit.py` | do night orders build a habit |
| `app.py`, `src/metrics.py` | dashboard |
| `src/report.py`, `src/charts.py` | report.pdf; dashboard link is read from `links.json` |
| `tests/` | reconciliation and independent recompute |
