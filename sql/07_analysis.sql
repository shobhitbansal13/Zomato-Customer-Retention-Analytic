-- The analysis queries.
-- MySQL 8. Run after 06_retention_mart.sql.

-- These produce the same numbers as python/03_eda.py. That is deliberate. Every
-- figure that ends up in the README or the dashboard is worked out twice, in two
-- different tools, and if the two ever disagree that is a bug rather than a
-- rounding difference.

USE zomato_retention;


-- ---------------------------------------------------------------------------
-- 1. The headline
-- ---------------------------------------------------------------------------

SELECT
    COUNT(*)                                                       AS customers_with_first_order,
    COUNT(*) - SUM(is_eligible)                                    AS excluded_not_enough_time,
    SUM(is_eligible)                                               AS eligible,
    SUM(CASE WHEN is_eligible = 1 THEN repeat_30d_flag ELSE 0 END) AS repeat_customers,
    ROUND(100 * SUM(CASE WHEN is_eligible = 1 THEN repeat_30d_flag ELSE 0 END)
              / SUM(is_eligible), 2)                               AS repeat_rate_pct
FROM mart_customer_retention;


-- ---------------------------------------------------------------------------
-- 2. When do the returners come back
-- ---------------------------------------------------------------------------

-- days_to_repeat is the gap to the second order, counted only when that order
-- landed inside the 30 day window. Day 0 is a second order later the same day.

SELECT
    days_to_repeat AS day,
    COUNT(*)       AS customers_returning,
    ROUND(100 * SUM(COUNT(*)) OVER (ORDER BY days_to_repeat)
              / (SELECT SUM(is_eligible) FROM mart_customer_retention), 2) AS cumulative_repeat_rate_pct
FROM mart_customer_retention
WHERE is_eligible = 1
  AND repeat_30d_flag = 1
GROUP BY days_to_repeat
ORDER BY days_to_repeat;


-- ---------------------------------------------------------------------------
-- 3. Is retention moving over time
-- ---------------------------------------------------------------------------

-- Cohort means the month a customer placed their first order. Grouping this way
-- compares like with like: everybody in a cohort had the same 30 days to come
-- back, so a difference between cohorts is a real difference in behaviour rather
-- than one group having had longer.

SELECT
    cohort_month,
    COUNT(*)                            AS customers,
    SUM(repeat_30d_flag)                AS repeat_customers,
    ROUND(100 * AVG(repeat_30d_flag), 2) AS repeat_rate_pct
FROM mart_customer_retention
WHERE is_eligible = 1
GROUP BY cohort_month
ORDER BY cohort_month;


-- ---------------------------------------------------------------------------
-- 4. Repeaters against non-repeaters
-- ---------------------------------------------------------------------------

-- A first look, before adjusting for anything. Two variables moving together
-- here is not evidence that one causes the other, and several of these will
-- turn out to be explained by something else.

SELECT
    CASE WHEN repeat_30d_flag = 1 THEN 'came back' ELSE 'did not come back' END AS customer_group,
    COUNT(*)                                    AS customers,
    ROUND(AVG(first_order_value), 2)            AS avg_first_order_value,
    ROUND(AVG(first_order_discount_pct), 4)     AS avg_discount_share,
    ROUND(AVG(first_order_minutes_late), 2)     AS avg_minutes_late,
    ROUND(AVG(first_order_rating), 2)           AS avg_rating_when_given,
    ROUND(100 * AVG(first_order_complaint), 2)  AS complaint_pct
FROM mart_customer_retention
WHERE is_eligible = 1
GROUP BY repeat_30d_flag;


-- ---------------------------------------------------------------------------
-- 5. Repeat rate by each candidate driver
-- ---------------------------------------------------------------------------

-- Delivery. The band comes from the mart so the same cut offs are used
-- everywhere. Orders with no delivery record keep their own group rather than
-- being dropped, so nothing disappears quietly.
SELECT first_order_late_band AS band, COUNT(*) AS customers,
       ROUND(100 * AVG(repeat_30d_flag), 1) AS repeat_rate_pct
FROM mart_customer_retention
WHERE is_eligible = 1
GROUP BY first_order_late_band
ORDER BY repeat_rate_pct DESC;

-- Rating. Unrated is kept as a group of its own. Most orders are never rated,
-- and the ones that are skew towards people who had a bad time, so treating
-- unrated as missing would quietly drop two thirds of the customers.
SELECT first_order_rating_band AS band, COUNT(*) AS customers,
       ROUND(100 * AVG(repeat_30d_flag), 1) AS repeat_rate_pct
FROM mart_customer_retention
WHERE is_eligible = 1
GROUP BY first_order_rating_band
ORDER BY band;

-- Acquisition channel
SELECT acquisition_channel, COUNT(*) AS customers,
       ROUND(100 * AVG(repeat_30d_flag), 1) AS repeat_rate_pct
FROM mart_customer_retention
WHERE is_eligible = 1
GROUP BY acquisition_channel
ORDER BY repeat_rate_pct DESC;

-- City
SELECT city, COUNT(*) AS customers,
       ROUND(AVG(first_order_minutes_late), 1) AS avg_minutes_late,
       ROUND(100 * AVG(repeat_30d_flag), 1) AS repeat_rate_pct
FROM mart_customer_retention
WHERE is_eligible = 1
GROUP BY city
ORDER BY repeat_rate_pct DESC;

-- Discount
SELECT CASE WHEN first_order_discount_pct IS NULL THEN 'unknown'
            WHEN first_order_discount_pct <= 0.001 THEN 'no discount'
            WHEN first_order_discount_pct <= 0.10  THEN '1-10%'
            WHEN first_order_discount_pct <= 0.20  THEN '10-20%'
            WHEN first_order_discount_pct <= 0.30  THEN '20-30%'
            ELSE '30%+' END AS discount_band,
       COUNT(*) AS customers,
       ROUND(100 * AVG(repeat_30d_flag), 1) AS repeat_rate_pct
FROM mart_customer_retention
WHERE is_eligible = 1
GROUP BY discount_band
ORDER BY repeat_rate_pct DESC;


-- ---------------------------------------------------------------------------
-- 6. Does the discount effect survive holding channel still
-- ---------------------------------------------------------------------------

-- The question is simple. If discounting really pushes customers away, the
-- pattern should still be there inside a single acquisition channel. If it only
-- shows up when channels are mixed together, then the channel was doing the
-- work and the discount was taking the blame.

SELECT
    acquisition_channel,
    CASE WHEN first_order_discount_pct <= 0.001 THEN 'no discount'
         WHEN first_order_discount_pct <= 0.10  THEN '1-10%'
         WHEN first_order_discount_pct <= 0.20  THEN '10-20%'
         WHEN first_order_discount_pct <= 0.30  THEN '20-30%'
         ELSE '30%+' END AS discount_band,
    COUNT(*) AS customers,
    ROUND(100 * AVG(repeat_30d_flag), 1) AS repeat_rate_pct
FROM mart_customer_retention
WHERE is_eligible = 1
  AND first_order_discount_pct IS NOT NULL
GROUP BY acquisition_channel, discount_band
ORDER BY acquisition_channel, discount_band;


-- ---------------------------------------------------------------------------
-- 7. Does the city ranking survive holding delivery still
-- ---------------------------------------------------------------------------

-- Same idea. Comparing cities on their raw repeat rate mixes up two different
-- things: how good the customers are, and how badly the deliveries run. Looking
-- only at customers whose first delivery arrived on time takes the delivery
-- problem out of the comparison.

SELECT
    city,
    COUNT(*)                                     AS customers,
    ROUND(AVG(first_order_minutes_late), 1)      AS avg_minutes_late,
    ROUND(100 * AVG(repeat_30d_flag), 1)         AS repeat_rate_all_pct,
    SUM(CASE WHEN first_order_minutes_late <= 0 THEN 1 ELSE 0 END) AS on_time_customers,
    ROUND(100 * AVG(CASE WHEN first_order_minutes_late <= 0
                         THEN repeat_30d_flag END), 1)            AS repeat_rate_on_time_pct
FROM mart_customer_retention
WHERE is_eligible = 1
GROUP BY city
ORDER BY repeat_rate_all_pct DESC;


-- ---------------------------------------------------------------------------
-- 8. Exporting the mart
-- ---------------------------------------------------------------------------

-- The Python analysis and Power BI both read a CSV export of the mart rather
-- than connecting to MySQL, so the project runs for anyone who clones it
-- without a database.
--
-- SELECT ... INTO OUTFILE only writes to the folder in secure_file_priv, which
-- is usually locked down. The simpler route is Workbench: run
--   SELECT * FROM mart_customer_retention;
-- then use the Export button above the results grid and save to
-- data/processed/mart_customer_retention.csv
