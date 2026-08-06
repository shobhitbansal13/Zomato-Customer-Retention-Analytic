-- The customer level table the whole analysis runs on.
-- MySQL 8. Run after 05_intermediate_layer.sql.

-- One row per customer who has placed at least one completed order.
--
-- The KPI, word for word:
--
--   30 day repeat rate = new customers who place another completed order
--   within 30 days of their first, divided by all eligible new customers.
--
--   New customer      first completed order is in the analysis window, with no
--                     earlier completed order
--   Completed order   order_status = 'delivered'. Cancelled and failed are out
--                     of both the top and the bottom of the fraction.
--   First order       earliest completed order, ties broken by lower order_id
--   Repeat window     later in time than the first order, and no more than 30
--                     days after it
--   Eligible          needs a full 30 days of data after the first order
--   Same day repeat   counts, as long as it is a different order placed later
--   Cancelled repeat  does not count

USE zomato_retention;

DROP TABLE IF EXISTS mart_customer_retention;
CREATE TABLE mart_customer_retention AS
WITH data_end AS (
    -- The last day covered by the data. Everything about eligibility hangs off
    -- this, so it is worked out from the data rather than typed in.
    SELECT MAX(order_date) AS last_day
    FROM int_orders
    WHERE order_status = 'delivered'
),
ranked_repeats AS (
    -- Row 1 is the customer's second order. Numbering them lets the value of
    -- that specific order come through, which a MIN could not do.
    SELECT customer_id, order_datetime, order_value, days_after_first,
           ROW_NUMBER() OVER (PARTITION BY customer_id
                              ORDER BY order_datetime, order_id) AS rn
    FROM int_repeat_orders
),
repeats AS (
    SELECT
        r.customer_id,
        MAX(CASE WHEN r.rn = 1 THEN r.order_datetime END) AS second_order_datetime,
        MAX(CASE WHEN r.rn = 1 THEN r.order_value END)    AS second_order_value,
        MIN(CASE WHEN r.days_after_first <= 30 THEN r.days_after_first END)
                                                          AS days_to_repeat_in_window
    FROM ranked_repeats r
    GROUP BY r.customer_id
)
SELECT
    c.customer_id,
    c.signup_date,
    c.city,
    c.acquisition_channel,

    f.order_id       AS first_order_id,
    f.order_datetime AS first_order_datetime,
    f.order_date     AS first_order_date,
    -- The month a customer was acquired. Cohort analysis groups on this.
    DATE_FORMAT(f.order_date, '%Y-%m') AS cohort_month,

    o.order_value      AS first_order_value,
    o.discount_amount  AS first_order_discount,
    o.discount_pct     AS first_order_discount_pct,
    o.payment_method   AS first_order_payment,
    o.order_hour       AS first_order_hour,

    o.promised_minutes AS first_order_promised_minutes,
    o.actual_minutes   AS first_order_actual_minutes,
    o.minutes_late     AS first_order_minutes_late,
    CASE WHEN o.minutes_late IS NULL THEN 'not known'
         WHEN o.minutes_late <= 0    THEN 'early or on time'
         WHEN o.minutes_late <= 10   THEN '1-10 late'
         WHEN o.minutes_late <= 20   THEN '11-20 late'
         WHEN o.minutes_late <= 30   THEN '21-30 late'
         WHEN o.minutes_late <= 45   THEN '31-45 late'
         ELSE '45+ late'
    END AS first_order_late_band,

    o.rating         AS first_order_rating,
    o.rating_band    AS first_order_rating_band,
    o.complaint_flag AS first_order_complaint,
    o.cuisine        AS first_order_cuisine,
    o.price_category AS first_order_price_band,

    DATE(r.second_order_datetime) AS second_order_date,
    r.second_order_value,
    DATEDIFF(DATE(r.second_order_datetime), f.order_date) AS days_to_second_order,
    r.days_to_repeat_in_window AS days_to_repeat,

    -- The KPI itself
    CASE WHEN r.days_to_repeat_in_window IS NOT NULL THEN 1 ELSE 0 END AS repeat_30d_flag,

    -- Customers whose first order is inside the last 30 days of data have not
    -- had a full 30 days to come back, so their outcome cannot be known. They
    -- stay in the table with this flag set to 0 and are excluded from the KPI
    -- only. Keeping them makes the exclusion visible instead of hiding it.
    CASE WHEN f.order_date <= DATE_SUB(e.last_day, INTERVAL 30 DAY) THEN 1 ELSE 0 END AS is_eligible,
    DATEDIFF(e.last_day, f.order_date) AS days_observed

FROM int_first_orders f
JOIN stg_customers c ON f.customer_id = c.customer_id
JOIN int_orders o    ON f.order_id = o.order_id
LEFT JOIN repeats r  ON f.customer_id = r.customer_id
CROSS JOIN data_end e;

ALTER TABLE mart_customer_retention ADD PRIMARY KEY (customer_id);
CREATE INDEX idx_mart_cohort ON mart_customer_retention (cohort_month, is_eligible);


-- ---------------------------------------------------------------------------
-- The headline number
-- ---------------------------------------------------------------------------

SELECT
    COUNT(*)                                                     AS customers_with_an_order,
    SUM(is_eligible)                                             AS eligible,
    COUNT(*) - SUM(is_eligible)                                  AS excluded_not_enough_time,
    SUM(CASE WHEN is_eligible = 1 THEN repeat_30d_flag ELSE 0 END) AS repeated_within_30d,
    ROUND(100 * SUM(CASE WHEN is_eligible = 1 THEN repeat_30d_flag ELSE 0 END)
                / SUM(is_eligible), 2)                           AS repeat_rate_pct
FROM mart_customer_retention;


-- How many customers never completed an order at all. They are not in the mart,
-- because a retention question needs somebody who was actually acquired, but
-- the number belongs in the write up.
SELECT
    (SELECT COUNT(*) FROM stg_customers)            AS customers_in_total,
    (SELECT COUNT(*) FROM mart_customer_retention)  AS customers_who_ordered,
    (SELECT COUNT(*) FROM stg_customers)
      - (SELECT COUNT(*) FROM mart_customer_retention) AS signed_up_but_never_ordered;
