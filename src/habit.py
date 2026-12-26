"""Growth's claim: do night orders build a habit?
The cohort is picked in weeks 9-10 and judged only on later weeks, so selection and outcome never overlap."""
import json
import numpy as np
from run import load   # also moves to the repo root

con = load()
o = con.sql("SELECT customer_id, week, night FROM orders").df()
users = con.sql("SELECT customer_id, grp FROM experiment").df().set_index("customer_id")

def count(mask):
    return o[mask].groupby("customer_id").size().reindex(users.index, fill_value=0).astype(float)

def compare(x, y):
    d, se = x.mean() - y.mean(), np.sqrt(x.var() / len(x) + y.var() / len(y))
    return {"a": x.mean(), "b": y.mean(), "diff": d, "lo": d - 1.96 * se, "hi": d + 1.96 * se}

early = count(o.night & o.week.isin([9, 10])) > 0
late_night = (count(o.night & (o.week >= 13)) > 0).astype(float)
before = count(o.week <= 8) / 8                     # orders per week before launch
day_after = count((o.week >= 11) & ~o.night) / 6    # weeks 11-16
all_after = count(o.week >= 11) / 6
R = {"early_users": int(early.sum()),
     "persistence": compare(late_night[early], late_night[~early]),
     "levels": {name: {"before": before[m].mean(), "day_after": day_after[m].mean(), "all_after": all_after[m].mean()}
                for name, m in [("early", early), ("rest", ~early)]},
     "day_change": compare((day_after - before)[early], (day_after - before)[~early]),
     "all_change": compare((all_after - before)[early], (all_after - before)[~early])}

# Randomised: does free delivery leave more customers with the habit?
free = users.grp == "free_delivery"
outcomes = [("Ordered at night, weeks 13-16 (share)", late_night),
            ("Ordered at all, weeks 13-16 (share)", (count(o.week >= 13) > 0).astype(float)),
            ("Day orders per user, weeks 13-16", count((o.week >= 13) & ~o.night))]
R["randomised"] = [{"metric": name, **compare(v[free], v[~free])} for name, v in outcomes]

R["weekly"] = [{"week": int(w), "day": int((~g.night).sum()), "night": int(g.night.sum()),
                "active": int(g.customer_id.nunique())} for w, g in o.groupby("week")]

# Is any city growing towards break-even? Night orders per store-night at the Rs 25 fee (control arm, scaled up)
scale = len(users) / (~free).sum()
rows = con.sql("""SELECT city, week >= 13 AS late, count(*) AS n, count(DISTINCT store_id) AS stores, count(DISTINCT ts::DATE) AS nights
    FROM orders WHERE night AND since_launch AND grp = 'control' GROUP BY ALL""").fetchall()
R["density"] = {}
for city, late, n, stores, nights in rows:
    R["density"].setdefault(city, {})["late" if late else "early"] = n * scale / stores / nights
json.dump(R, open("results/habit.json", "w"), indent=1, default=float)
