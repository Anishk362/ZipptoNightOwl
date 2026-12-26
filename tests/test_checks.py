"""Reconciliation, plus key answers recomputed in pandas, independently of the SQL."""
import json, sys
import pandas as pd, pytest
sys.path.insert(0, "src")
from run import load, questions
from metrics import add_bands, metrics

@pytest.fixture(scope="module")
def con(): return load()

@pytest.fixture(scope="module")
def answers(con): return {k: v[1] for k, v in questions(con).items()}

@pytest.fixture(scope="module")
def raw():
    r = pd.read_csv("data/orders.csv")
    utc = r.created_at.str.endswith("Z")
    ts = pd.to_datetime(r.created_at.str.rstrip("Z").str.replace("T", " "))
    return r.assign(utc=utc, ts=ts + pd.to_timedelta(utc * 330, unit="min"))

@pytest.fixture(scope="module")
def clean(raw):
    d = raw.drop_duplicates(["order_id", "status"])
    return d[(d.status == "DELIVERED") & ~d.is_test]

def one(con, sql): return con.sql(sql).fetchall()[0][0]

def test_waterfall(con):
    dedup = one(con, "select count(*) from dedup")
    parts = one(con, "select count(*) from dedup where is_test") + \
            one(con, "select count(*) from dedup where not is_test and status<>'DELIVERED'")
    assert dedup - parts == one(con, "select count(*) from orders")

def test_every_city_mapped(con): assert one(con, "select count(*) from typed where city is null") == 0

def test_duplicates_agree(con):
    assert one(con, "select count(*) from (select order_id,status from typed group by 1,2 having count(distinct "
        "(customer_id,store_id,city,ts,gmv,discount,delivery_fee,delivered_minutes))>1)") == 0

def test_no_night_orders_before_launch(con):
    assert one(con, "select count(*) from orders where night and not since_launch") == 0

def test_every_refund_has_parent(con):
    assert one(con, "select count(*) from refunds r anti join orders o using (order_id)") == 0

def test_store_cost_fully_allocated(con):
    spine = one(con, "select count(*)*2300 from store_nights")
    assert one(con, "select sum(store_cost) from orders") == pytest.approx(spine)

def test_counts_match_pandas(raw, clean, answers):
    assert answers["Q1"].iloc[0, 0] == len(clean)
    assert answers["Q10"].iloc[0, 0] == len(raw) - len(raw.drop_duplicates(["order_id", "status"]))
    assert answers["Q11"].iloc[0, 0] == raw.utc.sum()

def test_night_margin_matches_pandas(clean, answers):
    cost = json.load(open("data/cost_sheet.json"))
    n = clean[(clean.ts >= "2026-09-28") & (clean.ts.dt.hour < 4)]
    revenue = cost["gross_margin_on_goods"] * (n.gmv - n.discount) + n.delivery_fee
    store_nights = pd.read_csv("data/stores.csv").night_enabled.sum() * 56
    cm = (revenue.sum() - len(n) * (58 + cost["packaging_cost_per_order"])
          - store_nights * cost["night_store_cost_per_store_per_night_inr"]) / len(n)
    assert answers["Q6"].set_index("period").cm_per_order["night"] == pytest.approx(cm, abs=0.01)

def test_experiment_matches_pandas(clean, answers):
    groups = pd.read_csv("data/experiment_assignment.csv").set_index("customer_id").experiment_group
    night = clean[(clean.ts >= "2026-09-28") & (clean.ts.dt.hour < 4)]
    per = night.groupby("customer_id").size().reindex(groups.index, fill_value=0).groupby(groups).mean()
    assert answers["Q12"].free_delivery[0] == pytest.approx(per["free_delivery"], abs=1e-4)
    assert answers["Q12"].control[0] == pytest.approx(per["control"], abs=1e-4)

def test_dashboard_matches_answers(answers):
    df = add_bands(pd.read_parquet("app_data/orders.parquet"))
    night = metrics(df[df.since_launch & df.night])
    assert night["Margin / order"] == pytest.approx(answers["Q6"].set_index("period").cm_per_order["night"], abs=0.01)
    assert night["Repeat rate %"] == pytest.approx(answers["Q8"].repeat_pct[0], abs=0.01)

def test_figures_typed_in_report(con):
    import re
    parts = re.split(r"^-- (\w+)\n", open("sql/03_report_checks.sql").read(), flags=re.M)[1:]
    got = {name: con.sql(q.strip().rstrip(";")).fetchall()[0] for name, q in zip(parts[::2], parts[1::2])}
    expected = {
        "raw_rows": (340249,), "test_rows_raw_and_dedup": (917, 900), "refund_rows_raw_and_unique": (10128, 10005),
        "cancelled": (8661,), "delivered_if_no_dedup_and_if_tests_kept": (320442, 317851),
        "duplicates_delivered_only_and_non_test": (3477, 3685),
        "night_share_and_prelaunch_nights_without_timezone_fix": (13.76, 3413),
        "refund_matches_on_exact_order_id": (0,), "night_refund_rate_if_dated_by_refund_row": (3.71,),
        "within_15_minutes_day_and_night": (96.8, 80.3), "margin_net_of_refunds_night_and_day": (-34.44, 86.76),
        "store_nights_total_and_idle": (896, 0),
        "city_night_margin_net_of_refunds_hyderabad_gurugram": (-63.64, -63.53),
        "repeat_pct_if_any_second_order": (97.97,), "variable_margin_per_night_order_control_free": (62, 37),
        "night_promo_use_pct_free_control": (18.0, 18.3), "night_delivery_fee_free_control": (0, 25),
        "clean_checks_all_zero": (0, 0, 0, 0, 0, 0)}
    assert got.keys() == expected.keys()
    for name, value in expected.items():
        assert got[name] == pytest.approx(value, abs=0.001), name

def test_habit_persistence_matches_pandas(clean):
    night = clean[clean.ts.dt.hour < 4]
    early = set(night[(night.ts >= "2026-09-28") & (night.ts < "2026-10-12")].customer_id)
    late = set(night[night.ts >= "2026-10-26"].customer_id)
    habit = json.load(open("results/habit.json"))
    assert habit["early_users"] == len(early)
    assert habit["persistence"]["a"] == pytest.approx(len(early & late) / len(early), abs=1e-6)
