"""Render README charts (SVG) from the exported gold CSVs. No Spark needed."""
from __future__ import annotations

import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FuncFormatter, PercentFormatter  # noqa: E402

from .config import CHARTS_DIR, RESULTS_DIR  # noqa: E402

BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#b8b8b8"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "axes.titlesize": 12,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.spines.top": False,
    "axes.spines.right": False, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "svg.fonttype": "none", "figure.dpi": 100,
})


def _save(fig, name: str) -> None:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    path = CHARTS_DIR / f"{name}.svg"
    fig.savefig(path, facecolor="white", metadata={"Date": None})
    plt.close(fig)
    path.write_text(minify_svg(path.read_text()))


def minify_svg(svg: str) -> str:
    """Same picture, far fewer bytes: drop metadata and group ids, trim coordinate
    precision to 0.1pt, move repeated inline styles into CSS classes."""
    svg = re.sub(r"<metadata>.*?</metadata>", "", svg, flags=re.S)
    svg = re.sub(r'<g id="[^"]*"', "<g", svg)
    # round numbers inside attribute values (coordinates) only, never visible text
    svg = re.sub(r'="([^"]*)"',
                 lambda m: '="' + re.sub(r"(\d+\.\d)\d+", r"\1", m.group(1)) + '"', svg)
    svg = re.sub(r"\s*\n\s*", " ", svg)
    svg = re.sub(r"<g>\s*</g>", "", svg)
    svg = re.sub(r' transform="rotate\(-?0 [\d. ]+\)"', "", svg)  # no-op rotations
    styles = {}
    for st in re.findall(r' style="([^"]*)"', svg):
        styles[st] = styles.get(st, 0) + 1
    names = {st: f"s{i}" for i, st in enumerate(k for k, n in styles.items() if n > 1)}
    svg = re.sub(r' style="([^"]*)"',
                 lambda m: f' class="{names[m.group(1)]}"' if m.group(1) in names else m.group(0), svg)
    css = "".join(f".{n}{{{st}}}" for st, n in names.items())
    return re.sub(r"(<defs>\s*<style[^>]*>)", lambda m: m.group(1) + css, svg, count=1)


def delivery_vs_review() -> None:
    d = pd.read_csv(RESULTS_DIR / "delivery_vs_review.csv")
    labels = (d.delay_bucket.str.split(": ").str[1]
              .str.replace(" days ", " days\n").str.replace("on the day", "on the\nday"))
    labels = [f"{lab}\nn={n:,}" for lab, n in zip(labels, d.orders)]
    late = d.delay_bucket.str.contains("late")
    fig, ax = plt.subplots(figsize=(8.5, 4.3))
    ax.bar(labels, d.pct_1_2_star, color=[ORANGE if x else BLUE for x in late],
           width=0.62, zorder=2)
    for x, (v, n) in enumerate(zip(d.pct_1_2_star, d.orders)):
        ax.text(x, v + 0.012, f"{v:.0%}", ha="center", fontsize=9, color=INK)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_ylim(0, max(d.pct_1_2_star) * 1.15)
    ax.grid(axis="x", visible=False)
    ax.tick_params(axis="x", labelsize=8.5, pad=4)
    ax.set_ylabel("Share of 1-2 star reviews")
    ax.set_title("Late orders get bad reviews: 1-2 star share by delivery vs. promised date")
    ax.text(0.99, 0.95, "blue = on time or early,  orange = late", transform=ax.transAxes,
            ha="right", fontsize=8.5, color=INK2)
    _save(fig, "01_delivery_vs_review")


def state_delivery() -> None:
    s = pd.read_csv(RESULTS_DIR / "state_logistics.csv")
    s = s[s.orders >= 500].sort_values("avg_delivery_days")
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    y = range(len(s))
    ax.barh(y, s.avg_promised_days, color=GRAY, height=0.7, zorder=2, label="Promised (avg)")
    ax.barh(y, s.avg_delivery_days, color=BLUE, height=0.42, zorder=3, label="Actual (avg)")
    ax.set_yticks(list(y), s.customer_state)
    for i, (a, late) in enumerate(zip(s.avg_delivery_days, s.late_rate)):
        ax.text(a + 0.3, i, f"{a:.1f}d  ({late:.0%} late)", va="center", fontsize=8, color=INK,
                zorder=4)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Days from purchase")
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    ax.set_title("Delivery time by customer state (states with 500+ orders)")
    _save(fig, "02_state_delivery")


def seller_pareto() -> None:
    m = json.loads((RESULTS_DIR / "metrics.json").read_text())
    s = pd.read_csv(RESULTS_DIR / "seller_pareto_curve.csv")
    n = m["sellers_active"]
    fig, ax = plt.subplots(figsize=(8.5, 3.8))
    ax.plot(s.seller_pct, s.cumulative_gmv_share, color=BLUE, lw=2, zorder=3)
    x10 = 0.10
    y10 = m["top_10pct_sellers_gmv_share"]
    ax.axvline(x10, color=GRAY, lw=1, ls="--")
    ax.scatter([x10], [y10], color=BLUE, s=40, zorder=4, edgecolor="white", linewidth=2)
    ax.annotate(f"Top 10% of sellers ({round(n * .1):,}) = {y10:.0%} of GMV",
                (x10, y10), xytext=(12, -18), textcoords="offset points", fontsize=9)
    half = m["sellers_needed_for_50pct_gmv"]
    ax.annotate(f"{half} sellers ({half / n:.1%}) = half of GMV", (half / n, 0.5),
                xytext=(14, -16), textcoords="offset points", fontsize=9)
    ax.scatter([half / n], [0.5], color=BLUE, s=40, zorder=4, edgecolor="white", linewidth=2)
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_xlim(0, 0.5)
    ax.set_ylim(0, 1.0)
    ax.set_xlabel(f"Sellers ranked by GMV (share of {n:,} active sellers)")
    ax.set_ylabel("Cumulative share of GMV")
    ax.set_title("Seller concentration: a small head carries the marketplace")
    _save(fig, "03_seller_pareto")


def monthly_gmv() -> None:
    k = pd.read_csv(RESULTS_DIR / "monthly_kpis.csv")
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    ax.plot(k.purchase_month, k.gmv, color=BLUE, lw=2, marker="o", ms=4, zorder=3)
    nov = k[k.purchase_month == "2017-11"].iloc[0]
    ax.annotate(f"Nov 2017 (Black Friday): R${nov.gmv / 1e6:.2f}M", (nov.purchase_month, nov.gmv),
                xytext=(-230, -2), textcoords="offset points", fontsize=9,
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"R${v / 1e6:.1f}M"))
    ax.tick_params(axis="x", labelrotation=45, labelsize=8)
    ax.grid(axis="x", visible=False)
    ax.set_ylim(0, k.gmv.max() * 1.15)
    ax.set_title("Monthly GMV (items + freight, excl. canceled)")
    _save(fig, "04_monthly_gmv")


def main() -> None:
    delivery_vs_review()
    state_delivery()
    seller_pareto()
    monthly_gmv()


if __name__ == "__main__":
    main()
