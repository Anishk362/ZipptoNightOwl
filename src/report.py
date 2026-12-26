"""Builds report.pdf. Numbers come from the SQL pipeline and results/analysis.json; the judgement text is written by hand."""
import json, os
import matplotlib
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (CondPageBreak, KeepTogether, PageBreak, Paragraph, Preformatted,
                                SimpleDocTemplate, Spacer, Table)
import charts
from run import figures, load, questions

con = load()
R = json.load(open("results/analysis.json", encoding="utf-8"))
H = json.load(open("results/habit.json", encoding="utf-8"))
LINKS = json.load(open("links.json", encoding="utf-8"))
QA = questions(con)
Q = {k: v[1] for k, v in QA.items()}
C = figures(con)
def sql(q): return con.sql(q).fetchall()
def val(q): return sql(q)[0][0]

# ---------------------------------------------------------------- styles and helpers
fonts = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")   # DejaVu has the rupee sign on every OS
for name, file in [("D", "DejaVuSans"), ("DB", "DejaVuSans-Bold"), ("DM", "DejaVuSansMono")]:
    pdfmetrics.registerFont(TTFont(name, os.path.join(fonts, file + ".ttf")))
pdfmetrics.registerFontFamily("D", normal="D", bold="DB", italic="D", boldItalic="DB")
INK, SHADE, LINE = colors.HexColor("#2b2d6e"), colors.HexColor("#eef0f8"), colors.HexColor("#c5c9dd")
def style(name, **kw): return ParagraphStyle(name, **{"fontName": "D", "fontSize": 8.6, "leading": 11.6, **kw})
S = {"body": style("body", spaceAfter=4), "cell": style("cell", fontSize=7.6, leading=9.6),
     "title": style("title", fontName="DB", fontSize=15, leading=19, textColor=INK, spaceAfter=3),
     "h1": style("h1", fontName="DB", fontSize=12, leading=15.5, textColor=INK, spaceAfter=6),
     "h2": style("h2", fontName="DB", fontSize=9.4, leading=12, textColor=INK, spaceBefore=5, spaceAfter=3),
     "meta": style("meta", fontSize=7.6, textColor=colors.HexColor("#555555"), spaceAfter=5),
     "code": style("code", fontName="DM", fontSize=5.6, leading=6.8)}
WIDTH = A4[0] - 72
story = []
def p(text, s="body"): story.append(Paragraph(text, S[s]))
def bullets(items): [p("•&nbsp; " + i) for i in items]
def gap(h=5): story.append(Spacer(1, h))
def cell(x): return Paragraph(str(x), S["cell"]) if isinstance(x, (str, int, float)) else x
def table(rows, widths, shade_rows=(), head=True):
    css = [("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
           ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]
    if head:
        css.append(("BACKGROUND", (0, 0), (-1, 0), SHADE))
    css += [("BACKGROUND", (0, i), (-1, i), colors.HexColor("#fff4d6")) for i in shade_rows]
    story.append(Table([[cell(c) for c in r] for r in rows], colWidths=widths, style=css, repeatRows=int(head)))
    gap()
def box(text):
    story.append(Table([[Paragraph(text, S["body"])]], colWidths=[WIDTH], style=[
        ("BACKGROUND", (0, 0), (-1, -1), SHADE), ("LINEBEFORE", (0, 0), (0, -1), 3, INK)]))
    gap()
def rs(v, d=0): return ("−" if v < 0 else "") + f"₹{abs(v):,.{d}f}"
def signed(v, d=0): return ("+" if v > 0 else "") + rs(v, d)
def lakh(v): return f"₹{abs(v)/1e5:.1f} lakh"

# ---------------------------------------------------------------- numbers used in the text
out = {r["metric"]: r for r in R["outcomes"]}
prim, conv, orders_u = out["CM per assigned user (primary)"], out["Night conversion"], out["Night orders per user"]
scen = {(s["arm"], s["name"]): s for s in R["scenarios"]}
ctl = lambda name: scen[("control", name)]
CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
margin = Q["Q6"].set_index("period").cm_per_order
lift = Q["Q12"].lift_pct[0]
periods = {(x["period"], x["metric"]): x for x in R["periods"]}
early = periods[("weeks 9-10", "night orders per user")]["lift_pct"]
late = periods[("weeks 13-16", "night orders per user")]["lift_pct"]
night_cost = val("SELECT night_store_cost_per_store_per_night_inr FROM cost")
cm_ctl, ref_ctl = sql("SELECT avg(cm_variable), avg(refund) FROM orders WHERE night AND since_launch AND grp='control'")[0]
be, be_full = night_cost / cm_ctl, night_cost / (cm_ctl - ref_ctl)
refund_order = {(g, c): v for g, c, v in sql("SELECT grp, city, avg(refund) FROM orders WHERE night AND since_launch GROUP BY ALL")}
night_refunds = val("SELECT sum(refund) FROM orders WHERE night AND since_launch")
all_refunds = val("SELECT sum(refund) FROM orders WHERE since_launch")
n_weeks = val("SELECT count(DISTINCT week) FROM orders WHERE since_launch")
margin_rate = val("SELECT gross_margin_on_goods FROM cost")

def pnl(city, share, arm="control"):     # per store-night; share = part of each refunded rupee treated as lost
    s = scen[(arm, city)]
    return s["pnl_per_store_night"] - share * refund_order[(arm, city)] * s["orders_per_store_night"]
def week(cities, share, arm="control"):
    return sum(pnl(c, share, arm) * scen[(arm, c)]["stores"] * 7 for c in cities)
def observed(share): return (R["observed_night_pnl"] - share * night_refunds) / n_weeks
SHARES = [0, margin_rate, 1]
plan_orders = sum(ctl(c)["orders_per_store_night"] * ctl(c)["stores"] * 7 for c in CITIES[:2])

# the memo's decisions rest on these; stop if new data breaks one
assert prim["hi"] < 0, "free delivery is no longer clearly loss-making"
assert all(pnl(c, s) < 0 for c in CITIES[2:] for s in SHARES), "a city marked for closure now makes money"
assert H["persistence"]["lo"] > 0 and H["day_change"]["lo"] < 0 < H["day_change"]["hi"], "the habit verdict no longer holds"
assert pnl("Bengaluru", 0) > 0 > pnl("Bengaluru", 1), "the refund caveat on Bengaluru no longer holds"

# ---------------------------------------------------------------- page 1: CFO memo
persist, allc, dayc, lv = H["persistence"], H["all_change"], H["day_change"], H["levels"]["early"]
night_hab = H["randomised"][0]
p("Keep nights only where orders are dense: end free delivery, close two cities, trial two", "title")
p("CFO memo &nbsp;|&nbsp; From: Anish Kalra &nbsp;|&nbsp; 26 December 2026 &nbsp;|&nbsp; Data: 3 Aug to 22 Nov 2026, launch 28 Sep, night = 00:00 to 04:00 IST", "meta")
box(f"<b>The CFO and Growth are both partly right.</b> Nights lost {lakh(R['observed_night_pnl'])} in {n_weeks} weeks ({rs(margin['night'], 2)} per night order). Night ordering does stick, and it adds orders instead of moving them from the day. But over these {n_weeks} weeks its only value is the night order's own margin, which covers a night store only where orders are dense.")
table([["Decision", "Where", "When"],
       ["<b>End free night delivery</b>; charge the ₹25 night fee again", "All cities", "Now"],
       ["<b>Stop night delivery</b>", "Gurugram, Hyderabad", "Now"],
       [f"<b>Trial it</b>: keep a city only if week 4 shows {be:.0f}+ orders per store-night ({be_full:.0f}+ if refunds are booked as a full loss)", "Bengaluru, Mumbai", "4 weeks"]], [310, 125, 88])
p("Three pieces of evidence", "h2")
dens = H["density"]
bullets([
 f"<b>Density decides the money.</b> A fee-paying night order earns {rs(cm_ctl)} before store cost, so a store needs {be:.0f} a night. Weeks 13-16: Bengaluru {dens['Bengaluru']['late']:.0f}, Mumbai {dens['Mumbai']['late']:.0f} (up from {dens['Mumbai']['early']:.0f}), Gurugram {dens['Gurugram']['late']:.0f} and Hyderabad {dens['Hyderabad']['late']:.0f} (both flat).",
 f"<b>The habit is real, and stays at night.</b> {persist['a']:.0%} of customers who ordered at night in weeks 9-10 did so again in weeks 13-16 (others: {persist['b']:.0%}). Their orders rose from {lv['before']:.2f} to {lv['all_after']:.2f} a week while their day orders held, so night orders are extra but do not lift day orders.",
 f"<b>Free delivery does not create it.</b> Night orders rose {lift:.2f}%, but by weeks 13-16 no clearly larger share was ordering at night ({night_hab['a']:.1%} vs {night_hab['b']:.1%}). Margin per assigned user fell {rs(-prim['diff'], 2)} (95% CI {rs(-prim['hi'], 2)} to {rs(-prim['lo'], 2)}), and the order lift slid from {early:.0f}% to {late:.0f}%."])
p("Night profit per week under each option, by how refunds are treated", "h2")
options = [("Observed (half of users free)", [observed(s) for s in SHARES]),
           ("Free delivery for all, all cities", [week(CITIES, s, "free_delivery") for s in SHARES]),
           ("₹25 for all, all cities", [week(CITIES, s) for s in SHARES]),
           ("<b>Proposed trial: ₹25, Bengaluru + Mumbai</b>", [week(CITIES[:2], s) for s in SHARES]),
           ("₹25, Bengaluru only", [week(CITIES[:1], s) for s in SHARES]),
           ("Stop night delivery everywhere", [0, 0, 0])]
table([["Option", "Refunds ignored (cost sheet)", f"Margin on refunds lost ({margin_rate:.0%})", "Refunds fully lost"]] +
      [[n] + [signed(v) for v in vals] for n, vals in options], [208, 105, 105, 105], shade_rows=[4])
p("Risks", "h2")
keep_one = be / (ctl("Gurugram")["orders_per_store_night"] * ctl("Gurugram")["stores"])
bullets([
 f"<b>Refund accounting decides the trial.</b> If refunds are a full loss, stopping everywhere beats the trial by about {rs(-week(CITIES[:2], 1))} a week. <b>Finance should confirm this in week 1.</b>",
 f"<b>Closing gives up real repeat orders.</b> Night users ordered by day as often as others before launch, so we expect them to stay day customers; not tested. One night store per city would break even on {keep_one:.0%} of today's orders, but delivery distance is unknown.",
 f"The estimates assume everyone behaves like the control group, on {n_weeks} weeks of night data. Mumbai is still not shown to differ from break-even."])
story.append(PageBreak())

# ---------------------------------------------------------------- page 2: task and approach
p("The task, and how it was solved", "h1")
rows_raw = C["raw_rows"][0]
p(f"<b>Question:</b> Zippto launched midnight-to-4 AM delivery and waived the fee for a random half. The CFO says nights burn cash; Growth says they build a habit. <b>Data:</b> {rows_raw:,} raw order rows, {val('SELECT count(*) FROM experiment'):,} customers randomised into two groups, {val('SELECT count(*) FROM stores')} stores ({val('SELECT count(*) FROM stores WHERE night_enabled')} open at night).")
table([["Step", "What was done", "How it is proven"],
       ["1. Rules first", "Metrics, primary metric and decision rules written in PLAN.md before the data was opened", "Git commit history"],
       ["2. Profile", "Every column checked for formats, duplicates, spellings, test and refund rows", "Section 2"],
       ["3. Clean", f"One SQL file turns {rows_raw:,} rows into {Q['Q1'].delivered_orders[0]:,} delivered orders", "Row counts reconcile to zero difference"],
       ["4. Measure", "12 questions and unit economics from that one table", "Key answers recomputed in pandas by automated tests"],
       ["5. Test", "Free delivery against control: fairness, effect, uncertainty, novelty", "Bootstrap, adjusted and CUPED estimates agree in sign"],
       ["6. Habit", "Growth's claim: persistence, extra orders or moved orders, effect of free delivery", "Cohort and outcome weeks do not overlap"],
       ["7. Decide", "Fee scenario and refund sensitivity by city and store", "Memo premises are asserted in code"]], [70, 290, 163])
p("How the findings changed the analysis", "h2")
table([["Starting point", "What the data showed", "Change made"],
 ["Some timestamps are UTC", "Only legacy_pos shows orders at 04:00 to 06:00", "Shift that system only"],
 ["Refunds join on order_id", "Refund ids end in -R; an exact join matches nothing", "Strip the suffix"],
 ["Empty store-nights would matter", f"None of {C['store_nights_total_and_idle'][0]} is empty", "Look at order density instead"],
 ["Night on-time looks better", "Night promises 15 minutes, day 10", "Compare at one limit"],
 ["Bengaluru looks profitable", "It turns negative if refunds are fully lost", "Trial, not keep; three treatments"],
 ["Free delivery lifts orders 15%", "The lift fades as control catches up and free falls", "Do not plan on the average"],
 ["First memo answered the CFO only", "The brief also claims nights build a habit", "Section 5 and a new memo"],
 ["Night users picked from all post weeks", "Selection overlapped the outcome, which can bias it", "Pick in weeks 9-10, judge later"]], [150, 223, 150])
p("Judgement calls, and what the other reading would give", "h2")
table([["Point", "Choice made", "Other reading"],
       ["Night window", "00:00 up to, not including, 04:00 IST", "No order falls on 04:00, so no change"],
       ["Refunds in margin (Q6)", "Left out, as the cost sheet defines net revenue", f"Deducted in full: night {rs(C['margin_net_of_refunds_night_and_day'][0], 2)}, day {rs(C['margin_net_of_refunds_night_and_day'][1], 2)}"],
       ["Repeat (Q8)", "2 or more night orders", f"Any second order: {C['repeat_pct_if_any_second_order'][0]}%"],
       ["Duplicates (Q10)", "All duplicate rows in the raw file", f"Without test rows {C['duplicates_delivered_only_and_non_test'][1]:,}; delivered only {C['duplicates_delivered_only_and_non_test'][0]:,}"],
       ["Primary experiment metric", "Margin per assigned user, all orders, before fixed store cost (all-orders reading fixed after seeing group counts)", f"Night margin only: {rs(out['Night CM per user']['diff'], 2)}, same direction"],
       ["Store cost", "Each store-night's cost spread over its orders, as the cost sheet says", f"{C['store_nights_total_and_idle'][1]} of {C['store_nights_total_and_idle'][0]} store-nights had no order"]], [110, 230, 183])
p("Where everything is", "h2")
bullets([f"Code and queries: {LINKS['repo']}"] + [f"Dashboard (app.py): orders, GMV, AOV, margin per order, repeat rate and on-time %, filtered by city, hour band, week and experiment group, with drill-down from city to store to day. {LINKS['dashboard']}"] +
        ["Rebuild: python src/run.py, src/experiment.py, src/habit.py, src/report.py, then pytest. Plan and later changes: PLAN.md."])
story.append(PageBreak())

# ---------------------------------------------------------------- 12 questions
p("1. The 12 business questions, each with its query", "h1")
def per(q, col): d = Q[q].set_index("period")[col]; return d["night"], d["day"]
a4, a5, a9 = per("Q4", "aov"), per("Q5", "on_time_pct"), per("Q9", "refund_rate_pct")
w15 = C["within_15_minutes_day_and_night"]
promise = dict(sql("SELECT night, any_value(promised_minutes) FROM orders WHERE since_launch GROUP BY night"))
ANSWERS = {
 "Q1": ("Delivered orders after cleaning", f"{Q['Q1'].delivered_orders[0]:,}", ""),
 "Q2": ("Net GMV by city since launch, ranked", "<br/>".join(f"{int(r.rnk)}. {r.city} ₹{r.net_gmv:,.0f}" for r in Q["Q2"].itertuples()), "Refunds follow the order's date"),
 "Q3": ("Night share of orders", f"{Q['Q3'].night_share_pct[0]}%", ""),
 "Q4": ("Average order value (GMV)", f"Night ₹{a4[0]:,.2f}<br/>Day ₹{a4[1]:,.2f}", ""),
 "Q5": ("On-time %", f"Night {a5[0]}%<br/>Day {a5[1]}%", f"Not like for like: night promises {promise[True]} min, day {promise[False]}. Within 15 min: day {w15[0]}%, night {w15[1]}%"),
 "Q6": ("Contribution margin per order", f"Night {rs(margin['night'], 2)}<br/>Day {rs(margin['day'], 2)}", "Night includes every store-night's cost"),
 "Q7": ("Most negative city per night order", f"{Q['Q7'].city[0]}<br/>{rs(Q['Q7'].night_cm_per_order[0], 2)}", f"Close: next is {Q['Q7'].city[1]} at {rs(Q['Q7'].night_cm_per_order[1], 2)}"),
 "Q8": ("Night repeat rate", f"{Q['Q8'].repeat_pct[0]}%", f"{Q['Q8'].repeaters[0]:,} of {Q['Q8'].night_customers[0]:,} night customers"),
 "Q9": ("Refund rate (refunded GMV / GMV)", f"Night {a9[0]}%<br/>Day {a9[1]}%", "Refund counted with its parent order"),
 "Q10": ("Duplicate rows removed", f"{Q['Q10'].duplicate_rows_removed[0]:,}", "All statuses"),
 "Q11": ("Raw rows stamped in UTC", f"{Q['Q11'].utc_raw_rows[0]:,}", "Counted before cleaning"),
 "Q12": ("Night orders per assigned user", f"Free {Q['Q12'].free_delivery[0]}<br/>Control {Q['Q12'].control[0]}<br/>Lift {lift}%", "Includes users with no night order")}
rows = [["Q", "Question and note", "Answer", "Query (on tables from sql/01_clean.sql)"]]
for q, (question, answer, note) in ANSWERS.items():
    rows.append([q[1:], f"<b>{question}</b>" + (f"<br/><font color='#555555'>{note}</font>" if note else ""), answer,
                 Preformatted(QA[q][0], S["code"], maxLineLength=69, newLineChars="")])
table(rows, [23, 128, 112, 260])
story.append(PageBreak())

# ---------------------------------------------------------------- data quality
p("2. Data quality: six problems, each fixed and counted", "h1")
spelled = val("SELECT count(*) FROM raw WHERE city NOT IN (SELECT DISTINCT city FROM city_map)")
cross = val("SELECT count(*) FROM (SELECT order_id, status FROM typed GROUP BY ALL HAVING count(DISTINCT source_system)=2)")
tz = C["night_share_and_prelaunch_nights_without_timezone_fix"]
test_raw, test_dedup = C["test_rows_raw_and_dedup"]
ref_raw, ref_unique = C["refund_rows_raw_and_unique"]
dups, delivered = Q["Q10"].duplicate_rows_removed[0], Q["Q1"].delivered_orders[0]
table([["Problem and how it showed", "Rows", "Fix", "If missed"],
 ["<b>Two clocks.</b> legacy_pos stamps end in Z and show orders at 04:00 to 05:59, when app has none", f"{Q['Q11'].utc_raw_rows[0]:,}", "Add 5 h 30 min to legacy_pos, before anything else", f"Night share {tz[0]}% instead of {Q['Q3'].night_share_pct[0]}%; {tz[1]:,} night orders before launch"],
 ["<b>City spellings.</b> Several names for each of 4 cities", f"{spelled:,}", "Explicit map; matches the store's city on every row", "City ranking split across spellings"],
 [f"<b>Duplicates.</b> Same order twice; {cross:,} pairs logged by both systems", f"{dups:,}", "One row per order_id and status, after converting time", f"{C['delivered_if_no_dedup_and_if_tests_kept'][0]:,} delivered orders, not {delivered:,}"],
 ["<b>Test orders.</b> is_test flag, GMV ₹1, one customer", f"{test_raw:,} raw<br/>{test_dedup:,} unique", "Excluded", f"{C['delivered_if_no_dedup_and_if_tests_kept'][1]:,} delivered orders"],
 ["<b>Refunds.</b> Negative rows with id suffix -R, 6 h after the order", f"{ref_raw:,} raw<br/>{ref_unique:,} unique", "Strip -R, sum per order, attach to parent", f"Exact id join matches {C['refund_matches_on_exact_order_id'][0]} rows; dating by the refund row gives night rate {C['night_refund_rate_if_dated_by_refund_row'][0]}%, not {a9[0]}%"],
 ["<b>Cancelled orders.</b> Status CANCELLED", f"{C['cancelled'][0]:,}", "Excluded", "Orders and GMV overstated"]], [190, 55, 135, 143])
p("The clock problem, before and after", "h2")
def by_hour(query):
    d = {}
    for source, hour, n in sql(query):
        d.setdefault(source, {})[int(hour)] = n
    return d
story.append(charts.timezone(
    by_hour("SELECT source_system, substr(created_at,12,2), count(*) FROM raw WHERE status='DELIVERED' AND is_test='False' GROUP BY ALL"),
    by_hour("SELECT source_system, hour(ts), count(*) FROM typed WHERE status='DELIVERED' AND NOT is_test GROUP BY ALL"), WIDTH))
p("Shaded: 04:00 to 06:00, when there are no deliveries. After the fix both systems share that gap.", "meta")
p("Counts before and after", "h2")
table([["Step", "Rows left"], ["Raw rows", f"{rows_raw:,}"], [f"Remove {dups:,} duplicates", f"{rows_raw-dups:,}"],
       [f"Remove {test_dedup:,} test rows", f"{rows_raw-dups-test_dedup:,}"],
       [f"Remove {C['cancelled'][0]:,} cancelled", f"{rows_raw-dups-test_dedup-C['cancelled'][0]:,}"],
       [f"Net {ref_unique:,} refund rows onto their parents: <b>delivered orders</b>", f"<b>{delivered:,}</b>"]], [300, 90])
assert rows_raw - dups - test_dedup - C["cancelled"][0] - ref_unique == delivered
spellings = sql("""SELECT city, string_agg(raw || ' (' || format('{:,}', n) || ')', ', ' ORDER BY n DESC), sum(n) FROM
  (SELECT m.city, r.city AS raw, count(*) AS n FROM raw r JOIN city_map m ON lower(trim(r.city))=m.raw_city GROUP BY ALL) GROUP BY city ORDER BY city""")
table([["City after", "Spellings before, with raw rows", "Rows after mapping"]] + [[c, s, f"{int(n):,}"] for c, s, n in spellings], [80, 353, 90])
p(f"<b>Checked and clean ({sum(C['clean_checks_all_zero'])} rows failing):</b> refunds without a parent, night orders before launch, night orders at non-night stores, customer signup date and city, store and rider city, promo discounts (15%, capped at ₹75).")
story.append(PageBreak())

# ---------------------------------------------------------------- unit economics
p(f"3. Unit economics: night orders are not margin-positive ({rs(margin['night'], 2)} per order)", "h1")
build = sql("""SELECT night, avg(k.gross_margin_on_goods*(gmv-discount)), avg(delivery_fee),
  avg(k.gross_margin_on_goods*(gmv-discount) + delivery_fee - k.packaging_cost_per_order - cm_variable),
  any_value(k.packaging_cost_per_order), avg(store_cost), avg(gmv), avg(discount)
  FROM orders CROSS JOIN cost k WHERE since_launch GROUP BY night ORDER BY night DESC""")
def steps(b): return [("Margin on goods", b[1]), ("Delivery fee", b[2]), ("Rider", -b[3]), ("Packaging", -b[4])] + ([("Store", -b[5])] if b[5] else [])
story.append(charts.waterfall(steps(build[0]), steps(build[1]), WIDTH))
table([["Per order since launch", "GMV", "Discount", f"Net revenue ({margin_rate:.0%} of GMV less discount, plus fee)", "Contribution margin"]] +
      [[n, rs(b[6], 2), rs(-b[7], 2), rs(b[1] + b[2], 2), rs(margin[k], 2)] for n, b, k in [("Night", build[0], "night"), ("Day", build[1], "day")]], [110, 70, 70, 170, 103])
p(f"Before store cost a night order earns {rs(build[0][1] + build[0][2] - build[0][3] - build[0][4], 2)}. The store cost of {rs(build[0][5], 2)} per order turns it negative. That cost is charged per night, so closing part of the night would not be shown to save it.")
p("Margin per order by hour band and city, since launch", "h2")
grid = {(b, c): v for b, c, v in sql("""SELECT CASE WHEN hour<4 THEN '00-04 (night)' WHEN hour<12 THEN '06-12' WHEN hour<17 THEN '12-17'
  WHEN hour<22 THEN '17-22' ELSE '22-24' END, city, avg(cm_variable-store_cost) FROM orders WHERE since_launch GROUP BY ALL""")}
bands = sorted({b for b, _ in grid})
table([["Hour band (IST)"] + CITIES] + [[b] + [rs(grid[(b, c)], 2) for c in CITIES] for b in bands], [115, 102, 102, 102, 102], shade_rows=[1])
story.append(CondPageBreak(300))
p("Store by store: order density decides (every customer paying ₹25)", "h2")
store_rows = [{**s, "city": val(f"SELECT city FROM stores WHERE store_id='{s['name']}'")} for s in R["scenarios"] if s["arm"] == "control" and s["level"] == "store"]
story.append(charts.stores(store_rows, be, be_full, WIDTH))
above = sum(s["orders_per_store_night"] >= be for s in store_rows)
p(f"{above} of {len(store_rows)} night stores reach the cost-sheet break-even; {sum(s['orders_per_store_night'] >= be_full for s in store_rows)} reach it if refunds are fully lost.")
table([["City, per store-night", "Cost sheet (95% range)", "Margin on refunds lost", "Refunds fully lost"]] +
      [[c, f"{signed(pnl(c, 0))} ({signed(ctl(c)['lo'])} to {signed(ctl(c)['hi'])})", signed(pnl(c, margin_rate)), signed(pnl(c, 1))] for c in CITIES], [110, 193, 110, 110])
p("Day orders carry no store cost in this cost sheet, so day and night margins are not built the same way.", "meta")
p("The city and store split was examined after night delivery proved negative overall, so it is a hypothesis for the trial, not a tested result.", "meta")
story.append(PageBreak())

# ---------------------------------------------------------------- experiment
p(f"4. Experiment: {lift:.0f}% more night orders, no clear new night customers, less money", "h1")
bal = {b["metric"]: b for b in R["balance"]}
fee = C["night_delivery_fee_free_control"]; promo = C["night_promo_use_pct_free_control"]
p("Was the comparison fair?", "h2")
table([["Check", "Result", "Verdict"],
 ["Sample ratio (50/50 assumed)", f"{R['n']['free_delivery']:,} vs {R['n']['control']:,}, p = {R['srm_p']:.2f}", "Pass"],
 ["City mix", f"p = {R['city_balance_p']:.2f}", "Pass"],
 ["Orders and margin before launch", f"Standardised differences up to {max(abs(bal[m]['smd']) for m in ['pre_orders', 'pre_gmv', 'pre_cm']):.3f}", "Pass"],
 ["Signup age", f"p = {bal['tenure']['p']:.3f}, but only {abs(bal['tenure']['free']-bal['tenure']['control']):.0f} days apart", "Adjusted for below"],
 ["Treatment delivered", f"Night fee ₹{fee[0]:.0f} (free) vs ₹{fee[1]:.0f} (control)", "Pass"],
 ["Other night offers", f"Promo use {promo[0]}% vs {promo[1]}%", "Pass"]], [160, 270, 93])
p("What changed (intention to treat: every assigned user counts)", "h2")
LABEL = {"CM per assigned user (primary)": "Margin per user (primary)", "Night conversion": "Conversion: ordered at night",
         "Night orders per user": "Frequency: night orders per user", "Day orders per user": "Day orders per user",
         "All orders per user": "All orders per user", "Night CM per user": "Night margin per user",
         "Night AOV (orderers only)": "Night AOV (orderers only)", "Night CM per night order": "Night margin per night order"}
shown = [o for o in R["outcomes"] if o["metric"] in LABEL]
story.append(charts.forest([(LABEL[o["metric"]], 100*o["diff"]/o["control"], 100*o["lo"]/o["control"], 100*o["hi"]/o["control"]) for o in shown], WIDTH))
def num(o, v):
    m = o["metric"]
    if m == "Night conversion": return f"{100*v:.2f}%"
    if "CM" in m or "AOV" in m: return rs(v, 2)
    return f"{v:.3f}"
def diff(o, v): return (f"{100*v:+.2f} pts" if o["metric"] == "Night conversion" else ("+" if v > 0 else "") + num(o, v))
table([["Metric", "Free", "Control", "Difference (95% CI)", "p value"]] +
 [[LABEL[o["metric"]], num(o, o["free"]), num(o, o["control"]), f"{diff(o, o['diff'])} ({diff(o, o['lo'])} to {diff(o, o['hi'])})",
   f"{o['p']:.3f}" if "(primary)" in o["metric"] else ("&lt;0.001" if o["p_holm"] < 0.001 else f"{o['p_holm']:.3f} (Holm)")] for o in shown],
 [155, 62, 62, 172, 72], shade_rows=[1])
p(f"Intervals from 2,000 user-level bootstrap resamples. Primary, adjusted for signup age and pre-launch margin: {rs(R['adjusted']['diff'], 2)} ({rs(R['adjusted']['lo'], 2)} to {rs(R['adjusted']['hi'], 2)}). With CUPED: {rs(R['cuped']['diff'], 2)} ({rs(R['cuped']['lo'], 2)} to {rs(R['cuped']['hi'], 2)}). Across all users the primary gap is about {lakh(prim['diff']*sum(R['n'].values()))} over {n_weeks} weeks.")
story.append(CondPageBreak(230))
p("Novelty effect: yes, the lift is fading", "h2")
wk = [w for w in R["weekly"] if w["metric"] == "orders"]
story.append(charts.weekly([w["week"] for w in wk], [w["lift_pct"] for w in wk], [100*w["lo"]/w["control"] for w in wk], [100*w["hi"]/w["control"] for w in wk], WIDTH))
p(f"Lift of {early:.0f}% in weeks 9-10 against {late:.0f}% in weeks 13-16. The {lift:.2f}% average overstates what to expect from here.")
story.append(CondPageBreak(160))
p("Guardrails and city differences", "h2")
table([["Guardrail", "Free", "Control", "Difference, points (95% CI)"]] +
      [[g["metric"], f"{100*g['free']:.2f}%", f"{100*g['control']:.2f}%", f"{100*g['diff']:+.2f} ({100*g['lo']:+.2f} to {100*g['hi']:+.2f})"] for g in R["guardrails"]], [190, 70, 70, 193])
table([["Margin per user, free minus control"] + [e["city"] for e in R["city_effect"]],
       ["Difference (95% CI)"] + [f"{rs(e['diff'], 1)}<br/>({rs(e['lo'], 1)} to {rs(e['hi'], 1)})" for e in R["city_effect"]]], [131, 98, 98, 98, 98])
p("Guardrails and the city split were added after the main result; treat the city split as exploratory (four comparisons, wide ranges).", "meta")
p("<b>Could this result be wrong?</b> Both groups share stores and riders, so one can affect the other. "
  f"{n_weeks} weeks cannot show long-term retention. The primary interval comes within {rs(-prim['hi'], 2)} of zero. Store cost is left out of the per-user figure because both groups share it.")
story.append(CondPageBreak(330))

# ---------------------------------------------------------------- habit
p("5. Growth's claim: nights do build a habit, but it does not spill into the day", "h1")
story.append(charts.volume([w["week"] for w in H["weekly"]], [w["day"] for w in H["weekly"]], [w["night"] for w in H["weekly"]], WIDTH))
avg = lambda rows, k: sum(x[k] for x in rows) / len(rows)
pre_w, post_w = H["weekly"][:8], H["weekly"][8:]
p(f"Day orders held ({avg(pre_w, 'day'):,.0f} a week before launch, {avg(post_w, 'day'):,.0f} after) and night orders came on top. Customers active in a week rose from {avg(pre_w, 'active'):,.0f} to {avg(post_w, 'active'):,.0f}. This is a before/after view: every city launched at once.")
p(f"Early night users ({H['early_users']:,} customers who ordered at night in weeks 9-10), judged on later weeks only", "h2")
e, o_ = H["levels"]["early"], H["levels"]["rest"]
table([["Measure", "Early night users", "Everyone else", "Difference (95% CI)"],
 ["Ordered at night again, weeks 13-16", f"{persist['a']:.1%}", f"{persist['b']:.1%}", f"{100*persist['diff']:+.1f} pts ({100*persist['lo']:+.1f} to {100*persist['hi']:+.1f})"],
 ["Orders per week before launch", f"{e['before']:.3f}", f"{o_['before']:.3f}", "Similar starting point"],
 ["Day orders per week, weeks 11-16", f"{e['day_after']:.3f}", f"{o_['day_after']:.3f}", f"Change: {dayc['diff']:+.3f} ({dayc['lo']:+.3f} to {dayc['hi']:+.3f})"],
 ["All orders per week, weeks 11-16", f"{e['all_after']:.3f}", f"{o_['all_after']:.3f}", f"Change: {allc['diff']:+.3f} ({allc['lo']:+.3f} to {allc['hi']:+.3f})"]], [190, 90, 80, 163])
p("Does free delivery leave more customers with the habit? (randomised)", "h2")
table([["Outcome", "Free", "Control", "Difference (95% CI)"]] +
 [[x["metric"], f"{x['a']:.3f}", f"{x['b']:.3f}", f"{x['diff']:+.3f} ({x['lo']:+.3f} to {x['hi']:+.3f})"] for x in H["randomised"]], [220, 60, 60, 183])
p(f"<b>Verdict.</b> Night ordering persists and is extra volume, so Growth is right about behaviour. It shows no effect on day orders, so within these {n_weeks} weeks there is no value beyond the night order itself to set against the store cost. Longer-term retention is unknown. Free delivery is not what creates the habit. Early night users chose themselves: persistence may be a preference they already had, and these data cannot separate the two.")
story.append(PageBreak())

# ---------------------------------------------------------------- bonus
p("6. Bonus analysis", "h1")
f = R["forecast"]
p(f"<b>Do night users order more during the day too?</b> No measurable change: {dayc['diff']:+.3f} day orders per week against everyone else (95% CI {dayc['lo']:+.3f} to {dayc['hi']:+.3f}), from the cohort in section 5.")
p("4-week night demand forecast", "h2")
actual = sql("SELECT week, count(*) FROM orders WHERE night AND since_launch GROUP BY week ORDER BY week")
story.append(charts.forecast([a[0] for a in actual], [a[1] for a in actual], [actual[-1][0] + i for i in range(1, 5)],
    [x["orders"] for x in f["weeks"]], [x["lo"] for x in f["weeks"]], [x["hi"] for x in f["weeks"]], plan_orders, WIDTH))
table([["Week starting"] + [x["week_start"] for x in f["weeks"]], ["Orders, current mix"] + [f"{x['orders']:,.0f}" for x in f["weeks"]]], [131, 98, 98, 98, 98])
p(f"Model: {f['model']}, chosen on a 14-day holdout (error {f['mape'][f['model']]:.1f}% MAPE). If free delivery ends, expect about {R['forecast_no_free']:,.0f} a week; under the proposed two-city plan about {plan_orders:,.0f}. The band comes from a short holdout and understates uncertainty.")
story.append(CondPageBreak(150))

# ---------------------------------------------------------------- AI judgment
p("7. AI judgment", "h1")
p("<b>Where AI helped.</b> Claude (an AI model) profiled the data, wrote the SQL, Python, dashboard and charts, and drafted this report.")
p("<b>How it was checked.</b> Row counts reconcile from raw to clean; automated tests recompute key answers in pandas without using the SQL; figures quoted from checks come from labelled queries that the tests assert. These checks were also written with AI.")
ticked = [l[6:] for l in open("AI_LOG.md", encoding="utf-8").read().splitlines() if l.lower().startswith("- [x] ")]
if ticked:
    p("<b>Checked by hand by the author.</b> " + " ".join(ticked))
box(f"<b>One place it was wrong.</b> Before seeing the data, the AI said refund rows carry the original order's order_id. They carry it with a -R suffix. The join it sketched matches {C['refund_matches_on_exact_order_id'][0]} rows and raises no error: {lakh(all_refunds)} of refunds since launch would have vanished, both refund rates would read 0%, and the risk that reverses the Bengaluru call would never have appeared. It was caught by reading refund rows while profiling.")
p(f"<b>Its analysis was also one-sided.</b> Working from questions.md and the dataset README, it wrote a first memo that never tested Growth's habit claim, and its first day-order comparison picked night users from the same weeks it measured. Both were redone.")
p(f"Two smaller ones: it expected store-nights without orders to be the main margin trap (there are {C['store_nights_total_and_idle'][1]}), and an earlier draft of this report claimed every number came from code when several were typed by hand.")

SimpleDocTemplate("report.pdf", pagesize=A4, leftMargin=36, rightMargin=36, topMargin=30, bottomMargin=28,
    title="Zippto Night Owl: CFO memo and analysis", author="Anish Kalra").build(
    story, onLaterPages=lambda c, d: (c.setFont("D", 7), c.drawRightString(A4[0]-36, 16, str(d.page))))
