"""Clean apartment listings and build price/investment analytics outputs.

Run from the repository root:
    python src/generate_sample_data.py
    python src/pipeline.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from analytics import (
    gross_rental_yield,
    investment_band,
    investment_score,
    net_rental_yield,
    robust_z_scores,
)
from generate_sample_data import generate

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "apartment_listings_raw.csv"
PROCESSED = ROOT / "data" / "processed"
CHARTS = ROOT / "outputs" / "charts"
REPORTS = ROOT / "outputs" / "reports"
TABLEAU_DATA = ROOT / "dashboard" / "tableau_ready_data.csv"

NAVY, TEAL, AMBER, RED, GREY = "#17365D", "#14919B", "#E9A23B", "#C0392B", "#6B7280"
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.titlesize": 13,
                     "axes.labelsize": 10, "figure.dpi": 150})


def clean(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    audit = {"raw_listings": int(len(frame))}
    data = frame.copy()
    data["city"] = data["city"].astype("string").str.strip().str.title().replace(
        {"Delhi Ncr": "Delhi NCR"}
    )
    data["locality"] = data["locality"].astype("string").str.strip()
    for column in ["area_sqft", "price_inr", "monthly_rent_inr"]:
        data[column] = pd.to_numeric(data[column], errors="coerce")

    invalid = ~data["area_sqft"].between(250, 6000) | (data["price_inr"] <= 0)
    audit["invalid_area_or_price_removed"] = int(invalid.sum())
    data = data.loc[~invalid].copy()

    duplicates = data.duplicated(
        subset=[c for c in data.columns if c != "listing_id"], keep="first"
    )
    audit["duplicate_listings_removed"] = int(duplicates.sum())
    data = data.loc[~duplicates].copy()

    # Estimate missing rent from the city+BHK median rent-to-price ratio and
    # flag every estimate so it is never mistaken for an observed rent.
    data["rent_was_estimated"] = data["monthly_rent_inr"].isna()
    audit["missing_rents_estimated"] = int(data["rent_was_estimated"].sum())
    observed = data.loc[~data["rent_was_estimated"]].copy()
    observed["rent_ratio"] = observed["monthly_rent_inr"] / observed["price_inr"]
    ratios = observed.groupby(["city", "bhk"])["rent_ratio"].median()
    global_ratio = observed["rent_ratio"].median()
    for index, row in data.loc[data["rent_was_estimated"]].iterrows():
        ratio = ratios.get((row["city"], row["bhk"]), global_ratio)
        data.at[index, "monthly_rent_inr"] = round(row["price_inr"] * ratio / 500) * 500

    data["listed_date"] = pd.to_datetime(data["listed_date"])
    audit["clean_listings"] = int(len(data))
    return data.reset_index(drop=True), audit


def enrich(data: pd.DataFrame) -> pd.DataFrame:
    data = data.copy()
    data["price_per_sqft"] = data["price_inr"] / data["area_sqft"]
    data["gross_rental_yield_pct"] = [
        gross_rental_yield(rent, price)
        for rent, price in zip(data["monthly_rent_inr"], data["price_inr"])
    ]
    data["net_rental_yield_pct"] = [
        net_rental_yield(rent, maintenance, price)
        for rent, maintenance, price in zip(
            data["monthly_rent_inr"], data["maintenance_monthly_inr"], data["price_inr"]
        )
    ]
    data["price_to_annual_rent"] = data["price_inr"] / (data["monthly_rent_inr"] * 12)

    locality_median = data.groupby(["city", "locality"])["price_per_sqft"].transform("median")
    data["locality_median_price_per_sqft"] = locality_median
    data["locality_value_ratio"] = data["price_per_sqft"] / locality_median

    # Robust anomaly detection within comparable city + BHK groups.
    data["log_price_per_sqft"] = np.log(data["price_per_sqft"])
    data["price_robust_z"] = data.groupby(["city", "bhk"])["log_price_per_sqft"].transform(
        robust_z_scores
    )
    data["price_flag"] = np.select(
        [data["price_robust_z"] <= -2.5, data["price_robust_z"] >= 2.5],
        ["Unusually low — investigate", "Unusually high — investigate"],
        default="Within normal range",
    )
    data["investment_score"] = [investment_score(row) for row in data.to_dict("records")]
    data["investment_band"] = data["investment_score"].map(investment_band)
    return data.sort_values("investment_score", ascending=False).reset_index(drop=True)


def regression_benchmark(data: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Transparent log-price regression used as a second value check."""
    features = pd.DataFrame(
        {
            "intercept": 1.0,
            "log_area": np.log(data["area_sqft"]),
            "bhk": data["bhk"],
            "age": data["property_age_years"],
            "metro_km": data["metro_distance_km"],
            "furnished": (data["furnishing"] == "Furnished").astype(float),
            "parking": (data["parking"] == "Yes").astype(float),
        }
    )
    city_dummies = pd.get_dummies(data["city"], prefix="city", drop_first=True, dtype=float)
    features = pd.concat([features, city_dummies], axis=1)
    target = np.log(data["price_inr"]).to_numpy()
    x = features.to_numpy(dtype=float)

    # Train and test on normally priced listings; anomalous listings are
    # still scored by the model, but they should not distort the benchmark.
    normal_index = np.flatnonzero(data["price_flag"].eq("Within normal range").to_numpy())
    rng = np.random.default_rng(11)
    order = rng.permutation(normal_index)
    split = int(len(order) * 0.8)
    train, test = order[:split], order[split:]
    coefficients, *_ = np.linalg.lstsq(x[train], target[train], rcond=None)
    predicted_log = x @ coefficients
    predicted_price = np.exp(predicted_log)

    test_error = target[test] - predicted_log[test]
    metrics = {
        "test_r2_log_price": round(1 - np.sum(test_error**2) /
                                   np.sum((target[test] - target[test].mean()) ** 2), 3),
        "test_mae_inr": int(np.mean(np.abs(data["price_inr"].to_numpy()[test] -
                                           predicted_price[test]))),
        "test_mape_pct": round(float(np.mean(np.abs(
            data["price_inr"].to_numpy()[test] - predicted_price[test]
        ) / data["price_inr"].to_numpy()[test]) * 100), 1),
    }
    data = data.copy()
    data["model_expected_price_inr"] = predicted_price.round(-3).astype(int)
    data["model_price_gap_pct"] = (
        (data["price_inr"] - data["model_expected_price_inr"])
        / data["model_expected_price_inr"] * 100
    ).round(1)
    return data, metrics


def save_chart(fig: plt.Figure, name: str) -> None:
    fig.tight_layout()
    fig.savefig(CHARTS / name, bbox_inches="tight")
    plt.close(fig)


def build_charts(data: pd.DataFrame, locality: pd.DataFrame) -> None:
    city = data.groupby("city").agg(
        median_ppsf=("price_per_sqft", "median"),
        median_yield=("net_rental_yield_pct", "median"),
    ).sort_values("median_ppsf")
    fig, ax = plt.subplots(figsize=(9, 5))
    bars = ax.barh(city.index, city["median_ppsf"], color=TEAL)
    ax.bar_label(bars, labels=[f"₹{value:,.0f}" for value in city["median_ppsf"]], padding=4)
    ax.set(title="Median apartment price per sq ft by city", xlabel="₹ per sq ft")
    ax.spines[["top", "right"]].set_visible(False)
    save_chart(fig, "median_price_per_sqft_by_city.png")

    fig, ax = plt.subplots(figsize=(9, 5.4))
    for city_name, subset in data.groupby("city"):
        ax.scatter(subset["price_per_sqft"], subset["net_rental_yield_pct"],
                   s=22, alpha=0.55, label=city_name)
    ax.set(title="Higher prices do not automatically mean better rental yield",
           xlabel="Price per sq ft (₹)", ylabel="Net rental yield (%)")
    ax.legend(ncol=2, fontsize=8, frameon=False)
    ax.grid(alpha=0.15)
    ax.spines[["top", "right"]].set_visible(False)
    save_chart(fig, "yield_vs_price_per_sqft.png")

    flags = data["price_flag"].value_counts()
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    colours = [GREY if "normal" in label else RED if "high" in label else AMBER
               for label in flags.index]
    bars = ax.bar(flags.index, flags.values, color=colours)
    ax.bar_label(bars, padding=3)
    ax.set(title="Robust price-anomaly flags within city + BHK groups",
           ylabel="Listings")
    ax.tick_params(axis="x", labelrotation=12)
    ax.spines[["top", "right"]].set_visible(False)
    save_chart(fig, "price_anomaly_flags.png")

    top = locality.sort_values("median_investment_score", ascending=True).tail(12)
    fig, ax = plt.subplots(figsize=(9, 5.6))
    ax.barh(top["city"] + " — " + top["locality"],
            top["median_investment_score"], color=NAVY)
    ax.set(title="Localities with the strongest median investment scores",
           xlabel="Median investment score (0–100)", xlim=(0, 100))
    ax.spines[["top", "right"]].set_visible(False)
    save_chart(fig, "top_localities_by_investment_score.png")


def write_excel(data: pd.DataFrame, locality: pd.DataFrame, summary: dict) -> None:
    workbook = Workbook()
    dashboard = workbook.active
    dashboard.title = "Dashboard"
    dashboard.merge_cells("A1:F1")
    dashboard["A1"] = "Apartment Price & Investment Analytics"
    dashboard["A1"].font = Font(size=18, bold=True, color="FFFFFF")
    dashboard["A1"].fill = PatternFill("solid", fgColor=NAVY[1:])
    dashboard.merge_cells("A2:F2")
    dashboard["A2"] = "Synthetic sample listings. Verify price, rent, title and costs before any investment decision."
    kpis = [
        ("Clean listings", summary["clean_listings"]),
        ("Median price (₹)", summary["median_price_inr"]),
        ("Median net yield (%)", summary["median_net_yield_pct"]),
        ("Unusually low prices", summary["unusually_low"]),
        ("Unusually high prices", summary["unusually_high"]),
        ("Strong candidates", summary["strong_candidates"]),
    ]
    for index, (label, value) in enumerate(kpis, start=4):
        dashboard.cell(row=index, column=1, value=label).font = Font(bold=True)
        dashboard.cell(row=index, column=2, value=value)
    dashboard.column_dimensions["A"].width = 32
    dashboard.column_dimensions["B"].width = 20

    def add_sheet(title: str, frame: pd.DataFrame, widths: list[int]) -> None:
        sheet = workbook.create_sheet(title)
        sheet.append(list(frame.columns))
        for row in frame.itertuples(index=False):
            sheet.append(list(row))
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor=NAVY[1:])
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for index, width in enumerate(widths, start=1):
            sheet.column_dimensions[get_column_letter(index)].width = width

    shortlist_columns = [
        "listing_id", "city", "locality", "bhk", "area_sqft", "price_inr",
        "price_per_sqft", "monthly_rent_inr", "net_rental_yield_pct",
        "locality_value_ratio", "price_flag", "model_price_gap_pct",
        "investment_score", "investment_band",
    ]
    add_sheet("Investment Shortlist", data.head(50)[shortlist_columns],
              [11, 15, 20, 7, 12, 15, 15, 16, 15, 16, 30, 16, 15, 22])
    add_sheet("Locality Summary", locality,
              [15, 22, 12, 18, 16, 18, 20])
    sheet = workbook["Investment Shortlist"]
    sheet.conditional_formatting.add(
        f"M2:M{sheet.max_row}",
        ColorScaleRule(start_type="num", start_value=35, start_color="F4CCCC",
                       mid_type="num", mid_value=55, mid_color="FCE5CD",
                       end_type="num", end_value=80, end_color="D9EAD3"),
    )
    workbook.save(ROOT / "outputs" / "apartment_investment_shortlist.xlsx")


def write_html(summary: dict) -> None:
    cards = "".join(
        f'<section><span>{label}</span><strong>{value}</strong></section>'
        for label, value in [
            ("Clean listings", f"{summary['clean_listings']:,}"),
            ("Median net yield", f"{summary['median_net_yield_pct']}%"),
            ("Unusually low", summary["unusually_low"]),
            ("Strong candidates", summary["strong_candidates"]),
        ]
    )
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Apartment Price & Investment Analytics</title>
<style>body{{font-family:Arial,sans-serif;margin:0;background:#f4f7fa;color:#17365d}}
header{{background:#17365d;color:white;padding:36px}}main{{max-width:1100px;margin:auto;padding:24px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px}}
section,.chart{{background:white;border-radius:14px;padding:20px;box-shadow:0 2px 12px #0001}}
section span{{display:block;color:#6b7280}}section strong{{font-size:34px}}
.chart{{margin-top:18px}}img{{width:100%}}footer{{color:#6b7280;padding:24px}}</style></head>
<body><header><h1>Apartment Price &amp; Investment Analytics</h1>
<p>Where do price, rental yield and relative value line up?</p></header>
<main><div class="cards">{cards}</div>
<div class="chart"><img src="charts/median_price_per_sqft_by_city.png" alt="Median price by city"></div>
<div class="chart"><img src="charts/yield_vs_price_per_sqft.png" alt="Yield versus price"></div>
<div class="chart"><img src="charts/price_anomaly_flags.png" alt="Price anomaly flags"></div>
<div class="chart"><img src="charts/top_localities_by_investment_score.png" alt="Top localities"></div>
</main><footer>Synthetic sample listings for portfolio analytics, not investment advice.</footer>
</body></html>"""
    (ROOT / "outputs" / "dashboard.html").write_text(html, encoding="utf-8")


def main() -> None:
    for directory in [PROCESSED, CHARTS, REPORTS, TABLEAU_DATA.parent]:
        directory.mkdir(parents=True, exist_ok=True)
    if not RAW.exists():
        RAW.parent.mkdir(parents=True, exist_ok=True)
        generate().to_csv(RAW, index=False)

    cleaned, audit = clean(pd.read_csv(RAW))
    data, model_metrics = regression_benchmark(enrich(cleaned))
    data = data.sort_values("investment_score", ascending=False)
    data.to_csv(PROCESSED / "apartment_investment_analytics.csv", index=False)
    data.to_csv(TABLEAU_DATA, index=False)

    locality = (
        data.groupby(["city", "locality"])
        .agg(
            listings=("listing_id", "count"),
            median_price_per_sqft=("price_per_sqft", "median"),
            median_net_yield_pct=("net_rental_yield_pct", "median"),
            median_investment_score=("investment_score", "median"),
            strong_candidates=("investment_band", lambda x: (x == "Strong candidate").sum()),
        )
        .reset_index()
        .round(2)
        .sort_values("median_investment_score", ascending=False)
    )
    locality.to_csv(PROCESSED / "locality_summary.csv", index=False)

    best_locality = locality.iloc[0]
    summary = {
        **audit,
        **model_metrics,
        "median_price_inr": int(data["price_inr"].median()),
        "median_price_per_sqft": int(data["price_per_sqft"].median()),
        "median_gross_yield_pct": round(data["gross_rental_yield_pct"].median(), 2),
        "median_net_yield_pct": round(data["net_rental_yield_pct"].median(), 2),
        "unusually_low": int((data["price_flag"].str.startswith("Unusually low")).sum()),
        "unusually_high": int((data["price_flag"].str.startswith("Unusually high")).sum()),
        "strong_candidates": int((data["investment_band"] == "Strong candidate").sum()),
        "best_locality_by_median_score": (
            f"{best_locality['locality']}, {best_locality['city']}"
        ),
        "best_locality_median_score": float(best_locality["median_investment_score"]),
    }
    (REPORTS / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (REPORTS / "findings.md").write_text(
        f"""# Findings

- Cleaned **{summary['clean_listings']:,} listings** from {summary['raw_listings']:,} raw rows after removing {summary['duplicate_listings_removed']} duplicates and {summary['invalid_area_or_price_removed']} invalid-area/price records.
- Median price is **₹{summary['median_price_inr']:,}** (₹{summary['median_price_per_sqft']:,}/sq ft), with a median net rental yield of **{summary['median_net_yield_pct']}%** after maintenance and a 5% vacancy allowance.
- Robust city+BHK anomaly checks flag **{summary['unusually_low']} unusually low** and **{summary['unusually_high']} unusually high** prices for investigation.
- **{summary['strong_candidates']} listings** reach the Strong candidate investment band.
- The strongest locality by median investment score is **{summary['best_locality_by_median_score']}** ({summary['best_locality_median_score']}/100).
- A transparent log-price regression reaches test R² **{summary['test_r2_log_price']}** and MAPE **{summary['test_mape_pct']}%** on held-out sample listings.

> Synthetic sample listings for portfolio analytics, not investment advice.
""",
        encoding="utf-8",
    )
    build_charts(data, locality)
    write_excel(data, locality, summary)
    write_html(summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
