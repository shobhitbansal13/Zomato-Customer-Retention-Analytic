-- Joins the clean tables together and works out each customer's first order.
-- MySQL 8. Run after 04_staging_layer.sql.

USE zomato_retention;


-- ---------------------------------------------------------------------------
-- One row per order, with everything known about it
-- ---------------------------------------------------------------------------

DROP TABLE IF EXISTS int_orders;
CREATE TABLE int_orders AS
SELECT
    o.order_id,
    o.customer_id,
    o.restaurant_id,
    o.order_datetime,
    DATE(o.order_datetime) AS order_date,
    HOUR(o.order_datetime) AS order_hour,
    o.order_status,
    o.order_value,
    o.discount_amount,
    o.delivery_fee,
    o.payment_method,

    -- Discount as a share of the order. Null when either side is missing,
    -- rather than guessed at.
    CASE WHEN o.order_value > 0 AND o.discount_amount IS NOT NULL
         THEN o.discount_amount / o.order_value END AS discount_pct,

    d.promised_minutes,
    d.actual_minutes,
    d.distance_km,
    -- Minutes late. Negative means it arrived early, which is worth keeping
    -- rather than flooring at zero, because early delivery is its own group.
    CASE WHEN d.actual_minutes IS NOT NULL AND d.promised_minutes IS NOT NULL
         THEN d.actual_minutes - d.promised_minutes END AS minutes_late,

    e.rating,
    -- Most orders are never rated, and the ones that are skew towards people
    -- who had a bad time. So unrated is kept as its own group instead of being
    -- dropped or filled in.
    CASE WHEN e.rating IS NULL   THEN 'not rated'
         WHEN e.rating <= 2      THEN '1-2'
         WHEN e.rating = 3       THEN '3'
         WHEN e.rating = 4       THEN '4'
         ELSE '5'
    END AS rating_band,
    COALESCE(e.complaint_flag, 0) AS complaint_flag,

    r.cuisine,
    r.price_category,
    r.rating AS restaurant_rating
FROM stg_orders o
LEFT JOIN stg_delivery d            ON o.order_id = d.order_id
LEFT JOIN stg_customer_experience e ON o.order_id = e.order_id
LEFT JOIN stg_restaurants r         ON o.restaurant_id = r.restaurant_id;

ALTER TABLE int_orders ADD PRIMARY KEY (order_id);
CREATE INDEX idx_int_orders_customer ON int_orders (customer_id, order_datetime);


-- ---------------------------------------------------------------------------
-- Each customer's first completed order
-- ---------------------------------------------------------------------------

-- Only delivered orders count. A customer whose first attempt was cancelled
-- has not been acquired yet, so their first order is the first one that
-- actually arrived.
--
-- If two orders share a timestamp, the lower order_id wins. That tie break is
-- arbitrary, but it is fixed and written down, so the same customer always gets
-- the same first order.

DROP TABLE IF EXISTS int_first_orders;
CREATE TABLE int_first_orders AS
SELECT order_id, customer_id, order_datetime, order_date
FROM (
    SELECT
        order_id, customer_id, order_datetime, order_date,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY order_datetime, order_id
        ) AS rn
    FROM int_orders
    WHERE order_status = 'delivered'
) ranked
WHERE rn = 1;

ALTER TABLE int_first_orders ADD PRIMARY KEY (customer_id);


-- ---------------------------------------------------------------------------
-- Every completed order that came after a customer's first
-- ---------------------------------------------------------------------------

DROP TABLE IF EXISTS int_repeat_orders;
CREATE TABLE int_repeat_orders AS
SELECT
    f.customer_id,
    o.order_id,
    o.order_datetime,
    o.order_value,
    -- Counted in whole days between the two dates. A second order later the
    -- same day is 0 days apart but still counts, which is why the time
    -- comparison below is on the timestamp and this is only used for the
    -- 30 day cut off.
    DATEDIFF(o.order_date, f.order_date) AS days_after_first
FROM int_first_orders f
JOIN int_orders o
  ON o.customer_id = f.customer_id
 AND o.order_status = 'delivered'
 AND o.order_datetime > f.order_datetime;

CREATE INDEX idx_int_repeat_customer ON int_repeat_orders (customer_id, days_after_first);


SELECT 'int_orders' AS table_name, COUNT(*) AS row_count FROM int_orders
UNION ALL SELECT 'int_first_orders',  COUNT(*) FROM int_first_orders
UNION ALL SELECT 'int_repeat_orders', COUNT(*) FROM int_repeat_orders;
