"""Experiment readout (ITT, user level), fee scenarios, and bonus analyses."""
import json, numpy as np, pandas as pd
from scipy import stats
from run import load   # also moves to the repo root

con = load()
o = con.sql("SELECT *, cm_variable-store_cost AS cm, cm_variable-refund AS cm_ref FROM orders").df()
users = con.sql("SELECT e.*, c.signup_date::DATE AS signup, c.city FROM experiment e "
                "JOIN read_csv('data/customers.csv') c USING (customer_id)").df().set_index("customer_id")
RNG, B = np.random.default_rng(42), 2000
pre, post = o[~o.since_launch], o[o.since_launch]
night = post[post.night]

def per_user(df, col=None):
    g = df.groupby("customer_id")
    s = g.size() if col is None else g[col].sum()
    return s.reindex(users.index, fill_value=0).astype(float)

u = pd.DataFrame({
    "grp": users.grp, "city": users.city,
    "tenure": (pd.Timestamp("2026-09-28") - pd.to_datetime(users.signup)).dt.days,
    "pre_orders": per_user(pre), "pre_gmv": per_user(pre, "gmv"), "pre_cm": per_user(pre, "cm_variable"),
    "night_orders": per_user(night), "day_orders": per_user(post[~post.night]), "orders": per_user(post),
    "cm": per_user(post, "cm_variable"), "cm_ref": per_user(post, "cm_ref"),
    "night_cm": per_user(night, "cm_variable"), "night_gmv": per_user(night, "gmv")})
u["converted"] = (u.night_orders > 0).astype(float)
t, c = u[u.grp == "free_delivery"], u[u.grp == "control"]
R = {"n": {"free_delivery": len(t), "control": len(c)}}
R["srm_p"] = stats.chisquare([len(t), len(c)]).pvalue

def smd(a, b): return (a.mean() - b.mean()) / np.sqrt((a.var() + b.var()) / 2)
R["balance"] = [{"metric": m, "free": t[m].mean(), "control": c[m].mean(), "smd": smd(t[m], c[m]),
                 "p": stats.ttest_ind(t[m], c[m], equal_var=False).pvalue}
                for m in ["pre_orders", "pre_gmv", "pre_cm", "tenure"]]
R["city_balance_p"] = stats.chi2_contingency(pd.crosstab(u.city, u.grp)).pvalue

# user-level bootstrap: one set of resamples shared by every metric
cols = ["cm", "converted", "night_orders", "day_orders", "orders", "night_cm", "cm_ref", "night_gmv"]
def boot(df):
    x = df[cols].to_numpy()
    return np.array([x[RNG.integers(0, len(x), len(x))].mean(0) for _ in range(B)])
bt, bc = boot(t), boot(c)
def row(name, i):
    ci = np.percentile(bt[:, i] - bc[:, i], [2.5, 97.5])
    return {"metric": name, "free": t[cols[i]].mean(), "control": c[cols[i]].mean(),
            "diff": t[cols[i]].mean() - c[cols[i]].mean(), "lo": ci[0], "hi": ci[1],
            "p": stats.ttest_ind(t[cols[i]], c[cols[i]], equal_var=False).pvalue}
names = ["CM per assigned user (primary)", "Night conversion", "Night orders per user",
         "Day orders per user", "All orders per user", "Night CM per user", "CM per user net of refunds"]
rows = [row(n, i) for i, n in enumerate(names)]
def ratio(num, den, name):   # ratio metric: resample users, not orders
    i, j = cols.index(num), cols.index(den)
    ci = np.percentile(bt[:, i] / bt[:, j] - bc[:, i] / bc[:, j], [2.5, 97.5])
    f, g = t[num].sum() / t[den].sum(), c[num].sum() / c[den].sum()
    se = np.std(bt[:, i] / bt[:, j] - bc[:, i] / bc[:, j])
    return {"metric": name, "free": f, "control": g, "diff": f - g, "lo": ci[0], "hi": ci[1],
            "p": 2 * stats.norm.sf(abs(f - g) / se)}
rows += [ratio("night_gmv", "night_orders", "Night AOV (orderers only)"),
         ratio("night_cm", "night_orders", "Night CM per night order")]
# Holm correction over the secondary metrics
running = 0
order = sorted(range(1, len(rows)), key=lambda i: rows[i]["p"])
for k, i in enumerate(order):
    running = max(running, min(1, (len(order) - k) * rows[i]["p"])); rows[i]["p_holm"] = running
R["outcomes"] = rows

# CUPED: remove pre-launch CM variation from the primary metric
theta = np.cov(u.cm, u.pre_cm)[0, 1] / u.pre_cm.var()
adj = u.cm - theta * (u.pre_cm - u.pre_cm.mean())
a, b = adj[u.grp == "free_delivery"], adj[u.grp == "control"]
d, se = a.mean() - b.mean(), np.sqrt(a.var() / len(a) + b.var() / len(b))
R["cuped"] = {"diff": d, "lo": d - 1.96 * se, "hi": d + 1.96 * se,
              "variance_reduction": 1 - adj.var() / u.cm.var()}

# Novelty: the lift week by week
weekly = []
for w, g in night.groupby("week"):
    for metric, col in [("orders", None), ("cm", "cm_variable")]:
        v = per_user(g, col); x, y = v[u.grp == "free_delivery"], v[u.grp == "control"]
        d, se = x.mean() - y.mean(), np.sqrt(x.var() / len(x) + y.var() / len(y))
        weekly.append({"week": int(w), "metric": metric, "control": y.mean(), "diff": d,
                       "lo": d - 1.96 * se, "hi": d + 1.96 * se, "lift_pct": 100 * d / y.mean()})
R["weekly"] = weekly

# Scenario: everyone behaves like one arm. Night P&L per store-night after store cost
cost = con.sql("SELECT night_store_cost_per_store_per_night_inr AS c FROM cost").fetchall()[0][0]
nights = night.ts.dt.date.nunique()
scen = []
for arm in ["control", "free_delivery"]:
    a_users = u.index[u.grp == arm]; scale = len(u) / len(a_users)
    for level, key in [("city", "city"), ("store", "store_id")]:
        for name, g in night.groupby(key):
            stores = g.store_id.nunique()
            per = per_user(g[g.grp == arm], "cm_variable")[u.grp == arm].to_numpy()
            total = per.sum() * scale
            bs = np.array([per[RNG.integers(0, len(per), len(per))].sum() for _ in range(500)]) * scale
            ga = g[g.grp == arm]
            scen.append({"arm": arm, "level": level, "name": name, "stores": stores,
                "orders_per_store_night": len(ga) * scale / stores / nights,
                "breakeven_orders": cost / ga.cm_variable.mean(),
                "pnl_per_store_night": total / stores / nights - cost,
                "lo": np.percentile(bs, 2.5) / stores / nights - cost,
                "hi": np.percentile(bs, 97.5) / stores / nights - cost})
R["scenarios"] = scen
R["observed_night_pnl"] = night.cm.sum()

# Bonus 2: 4-week night demand forecast, model picked on a 14-day holdout
daily = night.groupby(night.ts.dt.normalize()).size().asfreq("D", fill_value=0)
def weekday_mean(tr, idx, k=4):
    last = tr.iloc[-7 * k:]; m = last.groupby(last.index.dayofweek).mean()
    return np.array([m[i.dayofweek] for i in idx])
models = {"same day last week": lambda tr, idx: weekday_mean(tr, idx, 1),
          "weekday mean, last 4 weeks": weekday_mean,
          "overall mean, last 4 weeks": lambda tr, idx: np.repeat(tr.iloc[-28:].mean(), len(idx))}
train, test = daily.iloc[:-14], daily.iloc[-14:]
mape = {k: float(np.mean(np.abs(f(train, test.index) - test) / test) * 100) for k, f in models.items()}
best = min(mape, key=mape.get)
fut = pd.date_range(daily.index[-1] + pd.Timedelta(days=1), periods=28)
fc = pd.Series(models[best](daily, fut), index=fut)
resid = test.to_numpy() - models[best](train, test.index)
sd_week = np.sqrt(7) * resid.std(ddof=1)
R["forecast"] = {"model": best, "mape": mape,
    "weeks": [{"week_start": str(fut[i].date()), "orders": float(fc.iloc[i:i+7].sum()),
               "lo": float(fc.iloc[i:i+7].sum() - 1.96 * sd_week), "hi": float(fc.iloc[i:i+7].sum() + 1.96 * sd_week)}
              for i in range(0, 28, 7)]}
# Early vs late lift, adjusted estimate, and the no-free-delivery forecast
periods = []
for label, weeks in [("weeks 9-10", [9, 10]), ("weeks 13-16", [13, 14, 15, 16])]:
    g = post[post.week.isin(weeks)]
    for metric, v in [("night orders per user", per_user(g[g.night])), ("CM per assigned user", per_user(g, "cm_variable"))]:
        x, y = v[u.grp == "free_delivery"], v[u.grp == "control"]
        d, se = x.mean() - y.mean(), np.sqrt(x.var() / len(x) + y.var() / len(y))
        periods.append({"period": label, "metric": metric, "diff": d, "lo": d - 1.96 * se, "hi": d + 1.96 * se,
                        "lift_pct": 100 * d / y.mean()})
R["periods"] = periods
X = np.column_stack([np.ones(len(u)), u.grp == "free_delivery", u.pre_cm, u.tenure]).astype(float)
beta = np.linalg.lstsq(X, u.cm.to_numpy(), rcond=None)[0]
e = u.cm.to_numpy() - X @ beta
se = np.sqrt(np.linalg.inv(X.T @ X)[1, 1] * (e @ e) / (len(u) - X.shape[1]))
R["adjusted"] = {"diff": beta[1], "lo": beta[1] - 1.96 * se, "hi": beta[1] + 1.96 * se}
late_control = night[(night.week >= 13) & (night.grp == "control")]
R["forecast_no_free"] = len(late_control) / 4 / (u.grp == "control").sum() * len(u)

# Guardrails: did free delivery change service or refunds? Ratio of user-level sums, delta-method CI
def arm_ratio(df, num, den):
    out = {}
    for arm, g in df.groupby("grp"):
        x = g.groupby("customer_id")[[num, den]].sum()
        r = x[num].sum() / x[den].sum()
        e = x[num] - r * x[den]
        out[arm] = (r, e.var() / len(x) / x[den].mean() ** 2)
    d = out["free_delivery"][0] - out["control"][0]
    se = np.sqrt(out["free_delivery"][1] + out["control"][1])
    return {"free": out["free_delivery"][0], "control": out["control"][0], "diff": d, "lo": d - 1.96 * se, "hi": d + 1.96 * se}
g = post.assign(one=1, ot=post.on_time.astype(int))
R["guardrails"] = [{"metric": f"{label}: {name}", **arm_ratio(part, num, den)}
                   for label, part in [("Night", g[g.night]), ("All orders", g)]
                   for name, num, den in [("on-time rate", "ot", "one"), ("refunded share of GMV", "refund", "gmv")]]

# Exploratory: effect of free delivery on margin per assigned user, by city
R["city_effect"] = []
for city, ids in u.groupby("city"):
    x, y = ids.cm[ids.grp == "free_delivery"], ids.cm[ids.grp == "control"]
    d, se = x.mean() - y.mean(), np.sqrt(x.var() / len(x) + y.var() / len(y))
    R["city_effect"].append({"city": city, "diff": d, "lo": d - 1.96 * se, "hi": d + 1.96 * se})
json.dump(R, open("results/analysis.json", "w"), indent=1, default=float)
