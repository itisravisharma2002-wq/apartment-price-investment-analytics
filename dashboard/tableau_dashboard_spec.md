# Tableau dashboard specification

Load `tableau_ready_data.csv` as the Tableau data source.

## Dashboard 1 — Market overview
- KPI tiles: clean listings, median price/sq ft, median net yield,
  strong candidates.
- Horizontal bar: median price per sq ft by city.
- Scatter plot: price per sq ft against net rental yield, coloured by city
  and sized by area.
- Filters: city, locality, BHK, furnishing and investment band.

## Dashboard 2 — Where is the value?
- Locality leaderboard: median investment score, median yield and listing
  count, with a minimum-listing threshold.
- Anomaly view: unusually low/high listings by city and BHK.
- Shortlist table: top listings by investment score with price flag,
  locality value ratio and model price gap.
- Tooltip: rent, maintenance, metro distance, property age and whether rent
  was estimated.

## Design choices
- Yield is always shown beside relative value, so a cheap but weak listing
  does not win on one metric alone.
- Estimated rents are visibly flagged in tooltips and the shortlist.
- Colour is reserved for investment band and anomaly status.
