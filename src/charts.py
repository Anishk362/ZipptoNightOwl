"""Report charts. Each takes data from the pipeline and returns a reportlab image."""
import io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from reportlab.platypus import Image

NIGHT, DAY, GOOD, BAD, GREY = "#2b2d6e", "#d98e04", "#2e7d32", "#c62828", "#9e9e9e"
CITY = {"Bengaluru": "#2b2d6e", "Mumbai": "#00838f", "Gurugram": "#d98e04", "Hyderabad": "#c62828"}
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titlesize": 8.5, "axes.titleweight": "bold", "legend.frameon": False})


def image(fig, width):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    img = Image(buf)
    ratio = img.imageHeight / img.imageWidth
    img.drawWidth, img.drawHeight = width, width * ratio
    return img


def timezone(written, fixed, width):
    """written / fixed: dicts {source: {hour: orders}}."""
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 1.9), sharey=True)
    for ax, data, title in zip(axes, [written, fixed], ["Before: hour as written", "After: hour in IST"]):
        for source, colour in [("app", NIGHT), ("legacy_pos", DAY)]:
            ax.plot(range(24), [data[source].get(h, 0) / 1000 for h in range(24)], color=colour, label=source)
        ax.axvspan(3.5, 5.5, color=GREY, alpha=0.2)
        ax.set_title(title)
        ax.set_xticks(range(0, 24, 4))
    axes[0].set_ylabel("orders ('000)")
    axes[0].legend()
    return image(fig, width)


def waterfall(night, day, width):
    """night / day: list of (label, rupees) steps that add up to the margin."""
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.4), sharey=True)
    for ax, steps, title in zip(axes, [night, day], ["Night order", "Day order"]):
        total = 0
        for i, (_, v) in enumerate(steps):
            ax.bar(i, abs(v), bottom=min(total, total + v), color=GOOD if v > 0 else BAD)
            total += v
            ax.text(i, max(total, total - v) + 3, f"{v:+.0f}", ha="center", fontsize=7)
        ax.bar(len(steps), total, color=NIGHT)
        ax.text(len(steps), max(total, 0) + 3, f"{total:+.1f}", ha="center", fontweight="bold", fontsize=7.5)
        ax.axhline(0, color="black", linewidth=0.6)
        ax.set_xticks(range(len(steps) + 1), [s[0] for s in steps] + ["Margin"], rotation=35, ha="right")
        ax.set_title(title)
    axes[0].set_ylabel("₹ per order")
    axes[0].set_ylim(-30, 155)
    return image(fig, width)


def stores(rows, breakeven, breakeven_full, width):
    rows = sorted(rows, key=lambda r: -r["orders_per_store_night"])
    fig, ax = plt.subplots(figsize=(7.2, 2.3))
    ax.bar([r["name"] for r in rows], [r["orders_per_store_night"] for r in rows],
           color=[CITY[r["city"]] for r in rows])
    ax.axhline(breakeven, color="black", linewidth=1, label=f"break-even, cost sheet ({breakeven:.0f})")
    ax.axhline(breakeven_full, color=BAD, linewidth=1, linestyle="--",
               label=f"break-even, refunds fully lost ({breakeven_full:.0f})")
    ax.set_ylabel("orders per store-night")
    ax.tick_params(axis="x", rotation=45)
    ax.set_ylim(0, 62)
    handles, _ = ax.get_legend_handles_labels()
    ax.legend(handles=handles + [Patch(color=c, label=n) for n, c in CITY.items()], ncol=3, fontsize=7)
    return image(fig, width)


def forest(rows, width):
    """rows: (label, relative diff %, low %, high %)."""
    fig, ax = plt.subplots(figsize=(7.2, 2.3))
    for i, (_, d, lo, hi) in enumerate(rows):
        colour = GREY if lo <= 0 <= hi else (GOOD if d > 0 else BAD)
        ax.plot([lo, hi], [i, i], color=colour, linewidth=2)
        ax.plot(d, i, "o", color=colour)
        ax.text(max(hi, 0) + 1, i, f"{d:+.1f}%", va="center", fontsize=7)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlabel("free delivery vs control, % of control mean (95% CI).  Grey = not distinguishable from zero")
    return image(fig, width)


def weekly(weeks, lift, lo, hi, width):
    fig, ax = plt.subplots(figsize=(7.2, 1.8))
    ax.errorbar(weeks, lift, yerr=[[a - b for a, b in zip(lift, lo)], [b - a for a, b in zip(lift, hi)]],
                marker="o", color=NIGHT, capsize=2)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xlabel("week (launch = 9)")
    ax.set_ylabel("lift in night orders, %")
    return image(fig, width)


def volume(weeks, day, night, width):
    fig, ax = plt.subplots(figsize=(7.2, 1.9))
    ax.bar(weeks, [d / 1000 for d in day], color=DAY, label="day orders")
    ax.bar(weeks, [n / 1000 for n in night], bottom=[d / 1000 for d in day], color=NIGHT, label="night orders")
    ax.axvline(8.5, color="black", linewidth=0.8, linestyle="--")
    ax.set_xticks(weeks)
    ax.set_xlabel("week (night delivery starts in week 9)")
    ax.set_ylabel("orders per week ('000)")
    ax.set_ylim(0, 27)
    ax.legend(ncol=2, fontsize=7)
    return image(fig, width)


def forecast(actual_weeks, actual, future_weeks, mix, low, high, plan, width):
    fig, ax = plt.subplots(figsize=(7.2, 1.9))
    ax.plot(actual_weeks, actual, marker="o", color=NIGHT, label="actual")
    ax.plot(future_weeks, mix, marker="o", linestyle="--", color=NIGHT, label="forecast, current mix")
    ax.fill_between(future_weeks, low, high, color=NIGHT, alpha=0.15)
    ax.plot(future_weeks, [plan] * len(future_weeks), marker="s", color=DAY, label="proposed plan (2 cities)")
    ax.set_xlabel("week (launch = 9)")
    ax.set_ylabel("night orders per week")
    ax.set_ylim(0, 4600)
    ax.legend(ncol=3, fontsize=7)
    return image(fig, width)
