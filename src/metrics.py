"""Metric definitions shared by the dashboard and the tests."""
import numpy as np, pandas as pd

BANDS = {"Night 00-04": range(0, 4), "Morning 06-12": range(6, 12), "Afternoon 12-17": range(12, 17),
         "Evening 17-22": range(17, 22), "Late 22-24": range(22, 24)}

def add_bands(df):
    lookup = {h: name for name, hours in BANDS.items() for h in hours}
    return df.assign(band=df.hour.map(lookup), date=df.ts.dt.date)

def metrics(df):
    n = len(df)
    if n == 0:
        return {}
    per_customer = df.groupby("customer_id").size()
    return {"Orders": n, "GMV": df.gmv.sum(), "AOV": df.gmv.mean(),
            "Margin / order": (df.cm_variable - df.store_cost).mean(),
            "Repeat rate %": 100 * (per_customer >= 2).mean(), "On-time %": 100 * df.on_time.mean()}

def breakdown(df, by):
    return pd.DataFrame([{by: key, **metrics(g)} for key, g in df.groupby(by)])
