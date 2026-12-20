-- Apartment Price & Investment Analytics
-- Assumes data/processed/apartment_investment_analytics.csv is loaded as
-- apartment_investment_analytics.

-- 1. City market comparison
SELECT
    city,
    COUNT(*) AS listings,
    ROUND(AVG(price_per_sqft), 0) AS average_price_per_sqft,
    ROUND(AVG(net_rental_yield_pct), 2) AS average_net_yield_pct,
    ROUND(AVG(investment_score), 1) AS average_investment_score
FROM apartment_investment_analytics
GROUP BY city
ORDER BY average_investment_score DESC;

-- 2. Investment shortlist: yield + relative value, not yield alone
SELECT TOP 25
    listing_id, city, locality, bhk, area_sqft, price_inr,
    price_per_sqft, monthly_rent_inr, net_rental_yield_pct,
    locality_value_ratio, model_price_gap_pct, investment_score
FROM apartment_investment_analytics
WHERE investment_band = 'Strong candidate'
ORDER BY investment_score DESC;

-- 3. Prices that deserve a second look
SELECT
    listing_id, city, locality, bhk, price_inr, price_per_sqft,
    price_robust_z, price_flag, model_expected_price_inr, model_price_gap_pct
FROM apartment_investment_analytics
WHERE price_flag <> 'Within normal range'
ORDER BY ABS(price_robust_z) DESC;

-- 4. Locality leaderboard
SELECT
    city, locality, COUNT(*) AS listings,
    ROUND(AVG(price_per_sqft), 0) AS average_price_per_sqft,
    ROUND(AVG(net_rental_yield_pct), 2) AS average_net_yield_pct,
    ROUND(AVG(investment_score), 1) AS average_investment_score
FROM apartment_investment_analytics
GROUP BY city, locality
HAVING COUNT(*) >= 15
ORDER BY average_investment_score DESC;
