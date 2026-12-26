import json, sys
import pandas as pd, streamlit as st
sys.path.insert(0, "src")
from metrics import BANDS, add_bands, breakdown, metrics

st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    return (add_bands(pd.read_parquet("app_data/orders.parquet")), json.load(open("results/analysis.json")),
            json.load(open("results/habit.json")))

df, R, H = load()
st.title("Zippto Night Owl")
tab_explore, tab_decision = st.tabs(["Explore", "Night decision"])

with st.sidebar:
    city = st.multiselect("City", sorted(df.city.unique()))
    band = st.multiselect("Hour band (IST)", list(BANDS))
    weeks = st.slider("Week (launch = week 9)", 1, 16, (9, 16))
    grp = st.multiselect("Experiment group", sorted(df.grp.dropna().unique()))

view = df[df.week.between(*weeks)]
for col, chosen in [("city", city), ("band", band), ("grp", grp)]:
    if chosen:
        view = view[view[col].isin(chosen)]

with tab_explore:
    m = metrics(view)
    if not m:
        st.info("No orders match these filters.")
    else:
        for box, (name, value) in zip(st.columns(len(m)), m.items()):
            box.metric(name, f"{value:,.0f}" if name in ("Orders", "GMV") else f"{value:,.2f}")
        st.caption("Margin = 22% of (GMV - discount) + delivery fee - rider - packaging - night store cost "
                   "(spread over each store-night's orders). Refunds are not deducted. "
                   "Repeat rate = customers with 2+ orders within the current selection.")
        labels = {"City": "city", "Store": "store_id", "Week": "week", "Hour band": "band",
                  "Experiment group": "grp", "Date": "date"}
        by = labels[st.selectbox("Break down by", list(labels))]
        table = breakdown(view, by)
        measure = st.selectbox("Chart", [c for c in table.columns if c != by])
        st.bar_chart(table, x=by, y=measure)
        st.dataframe(table.round(2), hide_index=True)

        st.subheader("Drill down: city, then store, then day")
        c = st.selectbox("Pick a city", sorted(view.city.unique()))
        stores = view[view.city == c]
        st.dataframe(breakdown(stores, "store_id").round(2), hide_index=True)
        s = st.selectbox("Pick a store", sorted(stores.store_id.unique()))
        st.dataframe(breakdown(stores[stores.store_id == s], "date").round(2), hide_index=True)

with tab_decision:
    st.caption("Since launch, all cities. Sidebar filters do not apply here.")
    s = pd.DataFrame(R["scenarios"])
    arm = st.radio("If every customer behaved like", ["control", "free_delivery"], horizontal=True,
                   format_func={"control": "control (Rs 25 night fee)", "free_delivery": "free delivery"}.get)
    level = st.radio("Level", ["city", "store"], horizontal=True)
    part = s[(s.arm == arm) & (s.level == level)]
    st.subheader("Night profit per store per night, after store cost (Rs)")
    st.bar_chart(part, x="name", y="pnl_per_store_night")
    st.dataframe(part[["name", "orders_per_store_night", "breakeven_orders", "pnl_per_store_night", "lo", "hi"]]
                 .round(1), hide_index=True)
    st.subheader("Do night orders replace day orders? Orders per week, launch in week 9")
    st.bar_chart(pd.DataFrame(H["weekly"]), x="week", y=["day", "night"])
    st.subheader("Free delivery lift in night orders, by week (%)")
    w = pd.DataFrame(R["weekly"])
    st.line_chart(w[w.metric == "orders"], x="week", y="lift_pct")
