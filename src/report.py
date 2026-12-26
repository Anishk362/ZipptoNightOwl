"""Builds report.pdf. Tables come from the pipeline; figures typed in the text are checked by the tests."""
import json
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Preformatted, Spacer, Table, PageBreak, KeepTogether
from run import load, questions

con = load()
R = json.load(open("results/analysis.json"))
Q = {k: v[1] for k, v in questions(con).items()}
SQL = {k: v[0] for k, v in questions(con).items()}
S = getSampleStyleSheet()
S["BodyText"].fontSize, S["BodyText"].leading = 9.5, 12.5
S["Code"].fontSize, S["Code"].leading, S["Code"].leftIndent = 6.8, 8.2, 0
story = []
def p(text, style="BodyText"): story.append(Paragraph(text, S[style]))
def h(text): p(text, "Heading2")
def bullets(items): [p("&bull; " + i) for i in items]
def table(rows, widths=None):
    cells = [[Paragraph(str(c), S["BodyText"]) for c in r] for r in rows]
    story.append(Table(cells, colWidths=widths, repeatRows=1, style=[
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8ecf4")),
        ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(Spacer(1, 6))
def sql(text): return con.sql(text).fetchall()
def val(text): return sql(text)[0][0]
def period(q, col, name): return Q[q].set_index("period")[col][name]

out = {r["metric"]: r for r in R["outcomes"]}
prim = out["CM per assigned user (primary)"]
night_ord = out["Night orders per user"]
conv = out["Night conversion"]
scen = {(s["arm"], s["name"]): s for s in R["scenarios"]}
ctl = lambda c: scen[("control", c)]
cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
per_week = lambda arm, names: sum(scen[(arm, n)]["pnl_per_store_night"] for n in names) * 4 * 7
observed_week = R["observed_night_pnl"] / 8
refund_order = dict(sql("SELECT city, avg(refund) FROM orders WHERE night AND since_launch AND grp='control' GROUP BY 1"))
def pnl(city, share):   # share of each refunded rupee treated as lost
    s = ctl(city); return s["pnl_per_store_night"] - share * refund_order[city] * s["orders_per_store_night"]
periods = {(x["period"], x["metric"]): x for x in R["periods"]}
early = periods[("weeks 9-10", "night orders per user")]["lift_pct"]
late = periods[("weeks 13-16", "night orders per user")]["lift_pct"]
last = round([w for w in R["weekly"] if w["metric"] == "orders"][-1]["lift_pct"], 1) + 0.0

# ---------- page 1: CFO memo ----------
p("CFO memo: Zippto night delivery", "Title")
p("From: Anish Kalra &nbsp;|&nbsp; 25 December 2026 &nbsp;|&nbsp; Data: 3 Aug to 22 Nov 2026, night = 00:00-04:00 IST")
h("Decision")
bullets([
 "<b>End free night delivery now</b> and charge Rs 25 again.",
 "<b>Close night delivery in Gurugram and Hyderabad.</b>",
 "<b>Keep Bengaluru and Mumbai for a 4-week conditional trial.</b> A city stays only if night margin per order is zero or better, with refunds treated the way Finance books them."])
h("Evidence")
bullets([
 f"<b>Night delivery loses money.</b> Contribution margin is Rs {period('Q6','cm_per_order','night'):.2f} per night order against Rs {period('Q6','cm_per_order','day'):.2f} by day: Rs {-R['observed_night_pnl']/1e5:.1f} lakh lost in 8 weeks. All four cities are negative.",
 f"<b>Free delivery loses more than it brings.</b> Night orders rose {Q['Q12'].lift_pct[0]:.2f}%, with no clear gain in new night users (+{100*conv['diff']:.2f} points, 95% CI {100*conv['lo']:.2f} to {100*conv['hi']:.2f}). Margin per assigned user fell Rs {-prim['diff']:.2f} (95% CI Rs {-prim['hi']:.2f} to {-prim['lo']:.2f}). The order lift slid from {early:.0f}% in weeks 9-10 to {late:.0f}% in weeks 13-16.",
 f"<b>Volume decides which city can work.</b> At a Rs 25 fee a store needs about 37 night orders. Bengaluru averages {ctl('Bengaluru')['orders_per_store_night']:.0f}, Mumbai {ctl('Mumbai')['orders_per_store_night']:.0f}, Gurugram {ctl('Gurugram')['orders_per_store_night']:.0f}, Hyderabad {ctl('Hyderabad')['orders_per_store_night']:.0f}."])
h("Expected effect on night profit per week (cost-sheet basis)")
table([["Option", "Rs per week"],
 ["Observed (half of users on free delivery)", f"{observed_week:,.0f}"],
 ["Free delivery for everyone, all cities", f"{per_week('free_delivery', cities):,.0f}"],
 ["Rs 25 for everyone, all cities", f"{per_week('control', cities):,.0f}"],
 ["<b>Proposed: Rs 25, Bengaluru and Mumbai only</b>", f"<b>{per_week('control', cities[:2]):+,.0f}</b>"]], [330, 100])
h("Risks")
bullets([
 f"<b>Refunds can reverse the city call.</b> The cost sheet leaves them out. If each refunded rupee is fully lost, Bengaluru moves from Rs {pnl('Bengaluru',0):+,.0f} to Rs {pnl('Bengaluru',1):+,.0f} per store-night and Mumbai to Rs {pnl('Mumbai',1):+,.0f}. Finance must confirm the treatment first.",
 "The projection assumes every customer behaves like the control group, and that other cities keep their day orders after night closes. Churn from closing was not tested.",
 f"Not tested: two night stores instead of four in Gurugram and Hyderabad would take about {2*ctl('Gurugram')['orders_per_store_night']:.0f} orders each if none were lost. There is no location data to check delivery distance.",
 "Only 8 weeks of night data, and both groups share stores and riders."])
story.append(PageBreak())

# ---------- answers ----------
h("1. The 12 questions")
a2 = ", ".join(f"{int(r.rnk)}. {r.city} Rs {r.net_gmv:,.0f}" for r in Q["Q2"].itertuples())
answers = {
 "Q1": f"{Q['Q1'].delivered_orders[0]:,}", "Q2": a2, "Q3": f"{Q['Q3'].night_share_pct[0]}%",
 "Q4": f"Night Rs {period('Q4','aov','night'):.2f}, day Rs {period('Q4','aov','day'):.2f}",
 "Q5": f"Night {period('Q5','on_time_pct','night')}%, day {period('Q5','on_time_pct','day')}%",
 "Q6": f"Night Rs {period('Q6','cm_per_order','night')}, day Rs {period('Q6','cm_per_order','day')}",
 "Q7": f"{Q['Q7'].city[0]} (Rs {Q['Q7'].night_cm_per_order[0]})", "Q8": f"{Q['Q8'].repeat_pct[0]}%",
 "Q9": f"Night {period('Q9','refund_rate_pct','night')}%, day {period('Q9','refund_rate_pct','day')}%",
 "Q10": f"{Q['Q10'].duplicate_rows_removed[0]:,}", "Q11": f"{Q['Q11'].utc_raw_rows[0]:,}",
 "Q12": f"Free {Q['Q12'].free_delivery[0]}, control {Q['Q12'].control[0]}, lift {Q['Q12'].lift_pct[0]}%"}
notes = {
 "Q5": "Not like for like: night orders are promised in 15 minutes, day orders in 10. Within 15 minutes: day 96.8%, night 80.3%. Night is slower.",
 "Q6": "Cost-sheet basis. Deducting refunds in full: night Rs -34.44, day Rs 86.76. All 896 store-nights had at least one order.",
 "Q7": "Close call: Gurugram is Rs -50.65. Deducting refunds in full, Hyderabad is still lowest, by Rs 0.11.",
 "Q8": "Repeat means 2 or more night orders. Counting any second order would give 97.97%.",
 "Q10": "All statuses in the raw file. 3,477 of them are delivered rows; 3,685 if test rows are dropped first.",
 "Q12": "Denominator is every assigned user, including those with no night order."}
table([["Q", "Answer", "Note"]] + [[q, answers[q], notes.get(q, "")] for q in answers], [34, 224, 265])
p("Queries (run on the tables built by sql/01_clean.sql)", "Heading3")
for q, text in SQL.items():
    story.append(KeepTogether([Paragraph(q, S["Heading4"]), Preformatted(text, S["Code"], maxLineLength=118, newLineChars="")]))
story.append(PageBreak())

# ---------- data quality ----------
h("2. Data quality")
spelled = val("SELECT count(*) FROM raw WHERE city NOT IN ('Bengaluru','Mumbai','Gurugram','Hyderabad')")
table([["Issue", "Rows", "Fix", "If missed"],
 ["legacy_pos stamps UTC, app stamps IST", "102,224 raw", "Add 5:30 to legacy_pos", "Night share 13.76% instead of 16.89%; 3,413 false night orders before launch"],
 ["Non-canonical city spellings", f"{spelled:,} raw", "Explicit map; agrees with store city on every row", "City ranking split across spellings"],
 ["Same order logged twice", "3,702 raw", "One row per order_id and status, after IST", "320,442 delivered orders instead of 316,981"],
 ["Test orders (is_test, GMV Rs 1, one customer)", "917 raw; 900 after dedup", "Excluded", "317,851 delivered orders"],
 ["Refunds are negative rows with id suffix -R, 6 hours after the order", "10,128 raw; 10,005 unique", "Strip -R, attach to parent order", "Exact id join matches 0 rows. Using the refund's own time gives night refund rate 3.71% instead of 2.72%"],
 ["Cancelled orders", "8,661", "Excluded", "Inflated orders and GMV"]], [150, 75, 140, 158])
p("<b>Reconciliation:</b> 340,249 raw - 3,702 duplicates - 900 test - 8,661 cancelled - 10,005 refund rows (netted onto parents) = <b>316,981</b> delivered orders.")
p("<b>Checked and found clean:</b> unknown store, rider or customer ids (0), orders before signup (0), rider or customer city differing from store city (0), night orders before launch (0), delivered night orders at non-night stores (0), promo discounts breaking 15% capped at Rs 75 (0), duplicate pairs that disagree after normalising (0). Delivery minutes are empty only on non-delivered rows.")

# ---------- unit economics ----------
h("3. Unit economics")
build = sql("""SELECT night, avg(gmv), avg(discount), avg(0.22*(gmv-discount)), avg(delivery_fee),
 avg(0.22*(gmv-discount)+delivery_fee-cm_variable-7), avg(store_cost), avg(cm_variable-store_cost)
 FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC""")
labels = ["GMV", "Discount", "22% margin on goods after discount", "Delivery fee", "Rider cost", "Packaging", "Night store cost", "Contribution margin"]
n, d = build[0], build[1]
nv = [n[1], -n[2], n[3], n[4], -n[5], -7, -n[6], n[7]]; nv = [x + 0.0 for x in nv]; dv = [d[1], -d[2], d[3], d[4], -d[5], -7, -d[6], d[7]]
table([["Rs per order, since launch", "Night", "Day"]] + [[l, f"{a + 0:.2f}", f"{b + 0:.2f}"] for l, a, b in zip(labels, nv, dv)], [250, 80, 80])
grid = sql("""SELECT CASE WHEN hour<4 THEN '1 Night 00-04' WHEN hour<12 THEN '2 Morning 06-12' WHEN hour<17 THEN '3 Afternoon 12-17'
 WHEN hour<22 THEN '4 Evening 17-22' ELSE '5 Late 22-24' END AS band, city, avg(cm_variable-store_cost) FROM orders WHERE since_launch GROUP BY ALL""")
m = {(b, c): v for b, c, v in grid}
table([["Margin per order, Rs"] + cities] + [[b[2:]] + [f"{m[(b,c)]:.2f}" for c in cities] for b in sorted({b for b, _ in m})], [150, 85, 85, 85, 85])
p("Night orders are not margin-positive as run. Before the store cost each one earns money (control Rs 62, free delivery Rs 37); the Rs 2,300 per store-night is what turns it negative. The store cost is per night, so closing part of the night is not shown to save anything.")
story.append(PageBreak())
p("Rs per store-night if every customer paid the Rs 25 night fee, under three refund treatments:", "Heading4")
table([["City", "Cost sheet (no refunds), 95% range", "Margin lost on refunds (22%)", "Refund fully lost"]] +
 [[c, f"{pnl(c,0):+,.0f} ({ctl(c)['lo']:+,.0f} to {ctl(c)['hi']:+,.0f})", f"{pnl(c,0.22):+,.0f}", f"{pnl(c,1):+,.0f}"] for c in cities], [80, 190, 125, 100])
p("This city split was looked at after seeing that night was negative overall, so treat it as a hypothesis for the trial. Refund rates are similar for late and on-time night orders, so faster delivery is not shown to reduce refunds.")

# ---------- experiment ----------
h("4. Experiment: free night delivery")
p(f"Customer-level randomisation on 28 Sep: {R['n']['free_delivery']:,} free delivery, {R['n']['control']:,} control. Intention to treat: every assigned user counts.")
p(f"<b>Randomisation:</b> sample ratio p = {R['srm_p']:.2f} against 50/50 (the planned split is not stated, 50/50 assumed); city mix p = {R['city_balance_p']:.2f}. Fee applied cleanly: night orders paid Rs 0 in free delivery and Rs 25 in control. NIGHT15 use 18.0% vs 18.3%.")
table([["Before launch, per user", "Free", "Control", "Std. diff", "p"]] +
 [[{"pre_orders": "Orders", "pre_gmv": "GMV, Rs", "pre_cm": "Margin, Rs", "tenure": "Signup age, days"}[b["metric"]], f"{b['free']:.2f}", f"{b['control']:.2f}", f"{b['smd']:.3f}", f"{b['p']:.3f}"] for b in R["balance"]], [170, 80, 80, 80, 60])
p(f"Signup tenure differs (p = 0.009) but by only 3 days. Adjusting for tenure and pre-launch margin gives Rs {R['adjusted']['diff']:.2f} (95% CI {R['adjusted']['lo']:.2f} to {R['adjusted']['hi']:.2f}), the same conclusion.")
table([["Since launch", "Free", "Control", "Difference (95% CI)", "p (Holm)"]] +
 [[o["metric"], f"{o['free']:.4f}" if abs(o['free']) < 10 else f"{o['free']:.2f}", f"{o['control']:.4f}" if abs(o['control']) < 10 else f"{o['control']:.2f}",
   f"{o['diff']:+.4f} ({o['lo']:+.4f} to {o['hi']:+.4f})" if abs(o['control']) < 10 else f"{o['diff']:+.2f} ({o['lo']:+.2f} to {o['hi']:+.2f})",
   f"{o['p']:.3f} (primary)" if "(primary)" in o["metric"] else ("<0.001" if o['p_holm'] < 0.001 else f"{o['p_holm']:.3f}")] for o in R["outcomes"]], [155, 58, 58, 170, 72])
p(f"Intervals: 2,000 user-level bootstrap resamples. CUPED (pre-launch margin) on the primary: Rs {R['cuped']['diff']:.2f} ({R['cuped']['lo']:.2f} to {R['cuped']['hi']:.2f}), variance down {100*R['cuped']['variance_reduction']:.0f}%. AOV is descriptive because it only covers people who ordered. Across all users the primary gap equals about Rs {-prim['diff']*42000/1e5:.1f} lakh over 8 weeks.")
w = R["weekly"]
table([["Week", "Night order lift %", "Night margin per user, Rs difference"]] +
 [[a["week"], f"{round(a['lift_pct'], 1) + 0.0:.1f}", f"{b['diff']:.2f} ({b['lo']:.2f} to {b['hi']:.2f})"] for a, b in zip(w[::2], w[1::2])], [60, 140, 240])
p(f"<b>Novelty:</b> yes. The lift fell from {early:.0f}% (weeks 9-10) to {late:.0f}% (weeks 13-16), and was {last:.1f}% in week 16. The 14.85% average overstates what to expect later; one week is too little to call it zero.")
p("<b>How this could be wrong:</b> the groups share stores and riders, so one can affect the other; 8 weeks cannot show long-term retention; the interval for the primary comes within Rs 1.35 of zero; store cost is left out of the per-user figure because both groups share it.")

# ---------- bonus and AI ----------
h("5. Bonus")
did = R["did"]
p(f"<b>Do night users order more by day?</b> Not measurably. Before launch they already ordered slightly more ({did['groups']['True']['pre']:.2f} vs {did['groups']['False']['pre']:.2f} orders per user). Difference-in-differences: {did['estimate']:+.3f} day orders per user (95% CI {did['lo']:+.3f} to {did['hi']:+.3f}). Night users chose themselves, so this is not causal. The randomised comparison also shows no clear change in day orders.")
f = R["forecast"]
p(f"<b>4-week night demand forecast</b> (model: {f['model']}; holdout error {f['mape'][f['model']]:.1f}% MAPE over the last 14 days):")
table([["Week starting", "Orders if the current mix continues", "Approximate 95% range"]] +
 [[x["week_start"], f"{x['orders']:,.0f}", f"{x['lo']:,.0f} to {x['hi']:,.0f}"] for x in f["weeks"]], [110, 190, 140])
p(f"If free delivery ends, expect about {R['forecast_no_free']:,.0f} a week (control rate of weeks 13-16). The range comes from a short holdout and understates uncertainty. The data has no comparable earlier season.")
p(f"Under the proposed plan (Rs 25, night delivery in Bengaluru and Mumbai only) expect about {sum(ctl(c)['orders_per_store_night'] for c in cities[:2])*4*7:,.0f} a week, at the 8-week control rate.")
h("6. AI judgment")
p("Claude (AI) wrote the SQL, Python, dashboard and first draft of this report.")
bullets([
 "<b>Where it was wrong:</b> before seeing the data it said refund rows carry the original order's order_id. They carry it with a -R suffix, so the join it sketched would have matched no refunds and reported zero refunds with no error. Profiling the file caught it.",
 "<b>Where its expectation did not hold:</b> it flagged store-nights with no orders as the biggest margin trap. The data has none (0 of 896), so it does not change the answer.",
 "<b>How it was checked:</b> the pipeline reconciles row counts to zero difference, and 11 automated tests reconcile rows, recompute key answers in pandas and check the figures typed in this text. These checks were also written by AI."])

SimpleDocTemplate("report.pdf", pagesize=A4, leftMargin=36, rightMargin=36, topMargin=30, bottomMargin=30,
                  title="Zippto Night Owl report", author="Anish Kalra").build(story)
