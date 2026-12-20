# Apartment Price & Investment Analytics System

![Python](https://img.shields.io/badge/Python-Pandas-17365D)
![SQL](https://img.shields.io/badge/SQL-Analysis-14919B)
![Tableau](https://img.shields.io/badge/Tableau-Dashboard-E9A23B)
![Power BI](https://img.shields.io/badge/Power%20BI-Ready-F2C811)

**Which apartments look genuinely promising once price, rent, locality value
and connectivity are judged together — and which prices look too good, or too
high, to trust at face value?**

This project analyses 1,000+ apartment listings across eight Indian cities,
compares price and rental yield, flags unusually high or low prices, scores
investment potential, and packages the results for Tableau, Power BI, Excel
and SQL.

![Yield versus price per sq ft](outputs/charts/yield_vs_price_per_sqft.png)

## Headline results

From the committed sample run:

- **1,240 clean listings** remained after removing 28 duplicates and 10
  invalid-area/price records from 1,278 raw rows.
- Median price: **₹1,02,80,000** at **₹8,887 per sq ft**.
- Median gross rental yield is **3.47%**; after maintenance and a 5% vacancy
  allowance, median net yield falls to **2.63%**.
- Robust anomaly checks flag **21 unusually low** and **18 unusually high**
  prices within comparable city + BHK groups.
- **92 listings** reach the Strong candidate investment band.
- **Gachibowli, Hyderabad** has the strongest locality median investment
  score in the sample (**53.7/100**).
- A transparent log-price regression benchmark reaches held-out
  **R² = 0.841** and **MAPE = 16.1%** on normally priced listings.

> **Important:** listings are synthetic sample data for portfolio analytics,
> not live market quotes or investment advice.

## What makes this project stand out

1. **Two independent value checks** — robust median/MAD anomaly detection and
   a log-price regression benchmark must both be considered before a listing
   is called underpriced.
2. **Net yield, not vanity yield** — maintenance and vacancy are deducted
   before listings are ranked.
3. **Relative locality value** — a listing is compared with its own locality
   median, not just with cheaper cities.
4. **Estimated data is labelled** — missing rents are estimated from
   city + BHK medians and flagged with `rent_was_estimated`.
5. **Decision-ready outputs** — Tableau-ready data and calculated fields,
   Power BI DAX, an Excel shortlist, SQL queries, charts and a standalone
   HTML dashboard come from one reproducible pipeline.

## Visual story

### City price levels differ dramatically

![Median price per sq ft by city](outputs/charts/median_price_per_sqft_by_city.png)

### Anomalies are investigated, not silently deleted

![Price anomaly flags](outputs/charts/price_anomaly_flags.png)

### Locality value is more useful than a city average

![Top localities by investment score](outputs/charts/top_localities_by_investment_score.png)

## Methodology

### Cleaning
- Standardised city names and numeric fields.
- Removed duplicate listings and impossible area/price records.
- Estimated 33 missing rents from city + BHK median rent-to-price ratios and
  flagged every estimate.

### Investment score (0–100)
| Component | Weight | Logic |
|---|---:|---|
| Net rental yield | 40 | Yield after maintenance and 5% vacancy |
| Relative locality value | 30 | Price/sq ft versus locality median |
| Metro connectivity | 15 | Closer is better, capped at 5 km |
| Property age | 15 | Newer properties score higher |

Bands: **Strong candidate** 65+, **Worth investigating** 50–64,
**Average** 38–49 and **Weak on current numbers** under 38.

### Anomaly detection
Listings are compared only with the same city and BHK. A robust z-score is
calculated on log price per sq ft using the median and median absolute
deviation, so a few extreme listings cannot distort the benchmark.

### Regression benchmark
A log-price linear regression uses area, BHK, age, metro distance, furnishing,
parking and city. It is trained and tested on normally priced listings, then
used to estimate an expected price and percentage gap for every listing.

## Run it

```bash
pip install -r requirements.txt
python src/generate_sample_data.py
python src/pipeline.py
python -m unittest discover -s tests -v
```

Then open `outputs/dashboard.html`, or load
`dashboard/tableau_ready_data.csv` into Tableau using
[`dashboard/tableau_dashboard_spec.md`](dashboard/tableau_dashboard_spec.md)
and [`dashboard/tableau_calculated_fields.txt`](dashboard/tableau_calculated_fields.txt).
Power BI measures are included in
[`dashboard/powerbi_dax_measures.txt`](dashboard/powerbi_dax_measures.txt).

## Repository guide

```text
data/raw/          Messy sample listings with duplicates and gaps
data/processed/    Cleaned listings and locality summary
src/               Sample generator, analytics functions and pipeline
sql/               City, shortlist, anomaly and locality queries
dashboard/         Tableau-ready data, calculated fields, specs and DAX
outputs/charts/    Publication-ready charts
outputs/reports/   Findings and machine-readable summary
outputs/           Excel investment shortlist and HTML dashboard
tests/             Yield, anomaly and scoring unit tests
notebooks/         Guided exploration notebook
```

## Skills demonstrated

Python · Pandas · data cleaning · rental-yield analysis · robust anomaly
detection · regression benchmarking · SQL · Tableau dashboard design ·
Power BI measures · Excel reporting · data visualisation · unit testing

## Future improvements

- Connect a permissioned live listings feed and track price changes over time.
- Add stamp duty, registration, financing, tax and expected appreciation.
- Model rent growth and vacancy by locality instead of using one allowance.
- Publish interactive Tableau/Power BI dashboards with listing drill-through.

## Author

**Ravi** — data analytics and operations portfolio project.
