"""Generate a reproducible sample of Indian apartment listings.

Prices are synthetic and modelled from city/locality price levels, size,
age, furnishing and metro distance. The raw file deliberately includes
duplicates, inconsistent city capitalisation, missing rents and extreme
listings so the cleaning and anomaly stages have real work to do.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw" / "apartment_listings_raw.csv"

CITY_PROFILES = {
    "Bengaluru": (9800, 0.034, ["Whitefield", "HSR Layout", "Hebbal", "Electronic City"]),
    "Mumbai": (21500, 0.030, ["Powai", "Andheri West", "Thane West", "Malad West"]),
    "Pune": (9200, 0.036, ["Hinjewadi", "Baner", "Wakad", "Kharadi"]),
    "Hyderabad": (8600, 0.037, ["Gachibowli", "Kondapur", "Kukatpally", "Uppal"]),
    "Chennai": (8900, 0.034, ["OMR", "Anna Nagar", "Porur", "Velachery"]),
    "Kolkata": (7200, 0.038, ["New Town", "Salt Lake", "Rajarhat", "Behala"]),
    "Delhi NCR": (11800, 0.032, ["Dwarka", "Rohini", "Noida Sector 62", "Gurugram Sector 56"]),
    "Ahmedabad": (6800, 0.039, ["SG Highway", "Bopal", "Maninagar", "Chandkheda"]),
}


def generate(records: int = 1250, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    cities = list(CITY_PROFILES)
    rows = []
    for index in range(1, records + 1):
        city = rng.choice(cities)
        base_ppsf, rent_ratio, localities = CITY_PROFILES[city]
        locality_index = int(rng.integers(0, len(localities)))
        locality_multiplier = [1.22, 1.12, 0.94, 0.82][locality_index]
        bhk = int(rng.choice([1, 2, 3, 4], p=[0.16, 0.44, 0.32, 0.08]))
        area = int(rng.normal({1: 620, 2: 980, 3: 1420, 4: 2050}[bhk], 130))
        area = max(380, area)
        age = int(rng.integers(0, 26))
        metro = round(float(rng.gamma(2.0, 1.25)), 2)
        furnishing = rng.choice(["Furnished", "Semi-furnished", "Unfurnished"],
                                 p=[0.28, 0.47, 0.25])
        furnishing_multiplier = {"Furnished": 1.06, "Semi-furnished": 1.02,
                                 "Unfurnished": 0.97}[furnishing]
        ppsf = (
            base_ppsf * locality_multiplier * furnishing_multiplier
            * (1 - min(age, 25) * 0.006)
            * (1 + max(0, 2.5 - metro) * 0.018)
            * rng.lognormal(0, 0.13)
        )
        price = int(round(area * ppsf / 10000) * 10000)
        monthly_rent = int(round(price * rent_ratio / 12 * rng.lognormal(0, 0.10) / 500) * 500)
        rows.append(
            {
                "listing_id": f"A{index:04d}",
                "city": city,
                "locality": localities[locality_index],
                "bhk": bhk,
                "area_sqft": area,
                "price_inr": price,
                "monthly_rent_inr": monthly_rent,
                "property_age_years": age,
                "furnishing": furnishing,
                "floor": int(rng.integers(0, 31)),
                "total_floors": int(rng.integers(4, 36)),
                "parking": rng.choice(["Yes", "No"], p=[0.72, 0.28]),
                "metro_distance_km": metro,
                "maintenance_monthly_inr": int(rng.integers(1800, 9500)),
                "listed_date": pd.Timestamp("2025-07-01") + pd.Timedelta(days=int(rng.integers(0, 92))),
                "seller_type": rng.choice(["Owner", "Agent", "Builder"], p=[0.34, 0.52, 0.14]),
            }
        )

    frame = pd.DataFrame(rows)
    # A small number of genuinely unusual prices for anomaly detection.
    outlier_index = rng.choice(frame.index, 36, replace=False)
    frame.loc[outlier_index[:18], "price_inr"] = (
        frame.loc[outlier_index[:18], "price_inr"] * rng.uniform(0.48, 0.68, 18)
    ).astype(int)
    frame.loc[outlier_index[18:], "price_inr"] = (
        frame.loc[outlier_index[18:], "price_inr"] * rng.uniform(1.55, 2.15, 18)
    ).astype(int)

    # Data-quality problems for the cleaning stage.
    frame.loc[rng.choice(frame.index, 34, replace=False), "monthly_rent_inr"] = np.nan
    frame.loc[rng.choice(frame.index, 16, replace=False), "city"] = frame.loc[
        rng.choice(frame.index, 16, replace=False), "city"
    ].str.upper()
    frame.loc[rng.choice(frame.index, 10, replace=False), "area_sqft"] = [0, -500, 99999, 12, 8, 0, -1, 75000, 20, 15]
    duplicates = frame.sample(28, random_state=seed).copy()
    duplicates["listing_id"] = [f"D{index:04d}" for index in range(1, 29)]
    return pd.concat([frame, duplicates], ignore_index=True).sample(
        frac=1, random_state=seed
    ).reset_index(drop=True)


def main() -> None:
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    frame = generate()
    frame.to_csv(RAW_PATH, index=False)
    print(f"Wrote {len(frame):,} raw listings to {RAW_PATH}")


if __name__ == "__main__":
    main()
