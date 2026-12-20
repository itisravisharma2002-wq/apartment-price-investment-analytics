"""Reusable calculations for apartment price and investment analytics."""

from __future__ import annotations

import numpy as np
import pandas as pd


def gross_rental_yield(monthly_rent: float, price: float) -> float:
    """Annual rent as a percentage of purchase price."""
    if price <= 0:
        raise ValueError("price must be positive")
    return monthly_rent * 12 / price * 100


def net_rental_yield(
    monthly_rent: float,
    monthly_maintenance: float,
    price: float,
    vacancy_rate: float = 0.05,
) -> float:
    """Yield after maintenance and a vacancy allowance, before tax/financing."""
    if price <= 0:
        raise ValueError("price must be positive")
    effective_rent = monthly_rent * (1 - vacancy_rate) - monthly_maintenance
    return effective_rent * 12 / price * 100


def robust_z_scores(values: pd.Series) -> pd.Series:
    """Median/MAD z-scores, which resist distortion from extreme listings."""
    median = values.median()
    mad = (values - median).abs().median()
    if mad == 0 or pd.isna(mad):
        return pd.Series(np.zeros(len(values)), index=values.index)
    return 0.6745 * (values - median) / mad


def investment_score(row: dict) -> float:
    """Blend yield, relative value, connectivity and property age (0-100)."""
    yield_component = min(max(row["net_rental_yield_pct"], 0) / 4.5, 1) * 40
    # locality_value_ratio below 1 means cheaper than the locality median.
    value_component = min(max(1.15 - row["locality_value_ratio"], 0) / 0.4, 1) * 30
    metro_component = min(max(5 - row["metro_distance_km"], 0) / 5, 1) * 15
    age_component = min(max(25 - row["property_age_years"], 0) / 25, 1) * 15
    return round(yield_component + value_component + metro_component + age_component, 1)


def investment_band(score: float) -> str:
    if score >= 65:
        return "Strong candidate"
    if score >= 50:
        return "Worth investigating"
    if score >= 38:
        return "Average"
    return "Weak on current numbers"
