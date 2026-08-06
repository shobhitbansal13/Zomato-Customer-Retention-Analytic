-- Cleans the raw tables and gives the columns real types.
-- MySQL 8. Run after 03_data_quality.sql.

-- Every rule in here is a treatment listed in docs/data_quality.md. Nothing is
-- cleaned that was not first counted, and nothing is counted that is not then
-- cleaned.

USE zomato_retention;


-- ---------------------------------------------------------------------------
-- Customers
-- ---------------------------------------------------------------------------

DROP TABLE IF EXISTS stg_customers;
CREATE TABLE stg_customers AS
SELECT
    customer_id,
    CAST(signup_date AS DATE) AS signup_date,
    -- Six cities were written sixteen ways. Trim, then match on upper case so
    -- bengaluru and BENGALURU both land in the same place.
    CASE UPPER(TRIM(city))
        WHEN 'DELHI NCR'  THEN 'Delhi NCR'
        WHEN 'DELHI-NCR'  THEN 'Delhi NCR'
        WHEN 'MUMBAI'     THEN 'Mumbai'
        WHEN 'BENGALURU'  THEN 'Bengaluru'
        WHEN 'BANGALORE'  THEN 'Bengaluru'
        WHEN 'HYDERABAD'  THEN 'Hyderabad'
        WHEN 'PUNE'       THEN 'Pune'
        WHEN 'KOLKATA'    THEN 'Kolkata'
        ELSE NULL
    END AS city,
    acquisition_channel
FROM (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY signup_date) AS rn
    FROM raw_customers
) d
WHERE rn = 1;

ALTER TABLE stg_customers ADD PRIMARY KEY (customer_id);


-- ---------------------------------------------------------------------------
-- Orders
-- ---------------------------------------------------------------------------

DROP TABLE IF EXISTS stg_orders;
CREATE TABLE stg_orders AS
WITH deduped AS (
    SELECT
        order_id,
        customer_id,
        restaurant_id,
        CAST(order_datetime AS DATETIME) AS order_datetime,
        CAST(NULLIF(order_value, '')     AS DECIMAL(12,2)) AS order_value,
        CAST(NULLIF(discount_amount, '') AS DECIMAL(12,2)) AS discount_amount,
        CAST(NULLIF(delivery_fee, '')    AS DECIMAL(12,2)) AS delivery_fee,
        LOWER(TRIM(order_status)) AS order_status,
        CASE UPPER(TRIM(payment_method))
            WHEN 'UPI'              THEN 'UPI'
            WHEN 'CARD'             THEN 'Card'
            WHEN 'CASH'             THEN 'Cash'
            WHEN 'CASH ON DELIVERY' THEN 'Cash'
            WHEN 'WALLET'           THEN 'Wallet'
            ELSE NULL
        END AS payment_method,
        -- One order can appear twice with two different statuses. Cancelled
        -- wins, because a cancellation is an update to an order that was
        -- already recorded, so it is the later truth.
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE LOWER(TRIM(order_status))
                         WHEN 'cancelled' THEN 1
                         WHEN 'failed'    THEN 2
                         ELSE 3
                     END
        ) AS rn
    FROM raw_orders
)
SELECT
    o.order_id,
    o.customer_id,
    o.restaurant_id,
    o.order_datetime,
    -- A price of zero or less is impossible, so it is treated as missing
    CASE WHEN o.order_value > 0 THEN o.order_value END AS order_value,
    -- A discount bigger than the order is impossible, so it goes too
    CASE WHEN o.discount_amount >= 0
          AND o.discount_amount <= o.order_value THEN o.discount_amount END AS discount_amount,
    CASE WHEN o.delivery_fee >= 0 THEN o.delivery_fee END AS delivery_fee,
    o.order_status,
    o.payment_method
FROM deduped o
JOIN stg_customers c ON o.customer_id = c.customer_id
WHERE o.rn = 1
  -- An order cannot happen before the account exists. There is no way to tell
  -- whether the order date or the signup date is wrong, so the order goes.
  AND DATE(o.order_datetime) >= c.signup_date;

ALTER TABLE stg_orders ADD PRIMARY KEY (order_id);
CREATE INDEX idx_stg_orders_customer ON stg_orders (customer_id, order_datetime);


-- ---------------------------------------------------------------------------
-- Restaurants
-- ---------------------------------------------------------------------------

DROP TABLE IF EXISTS stg_restaurants;
CREATE TABLE stg_restaurants AS
SELECT
    restaurant_id,
    restaurant_name,
    cuisine,
    CASE UPPER(TRIM(city))
        WHEN 'DELHI NCR' THEN 'Delhi NCR'
        WHEN 'MUMBAI'    THEN 'Mumbai'
        WHEN 'BENGALURU' THEN 'Bengaluru'
        WHEN 'HYDERABAD' THEN 'Hyderabad'
        WHEN 'PUNE'      THEN 'Pune'
        WHEN 'KOLKATA'   THEN 'Kolkata'
        ELSE NULL
    END AS city,
    price_category,
    CAST(NULLIF(rating, '') AS DECIMAL(3,1)) AS rating
FROM raw_restaurants;

ALTER TABLE stg_restaurants ADD PRIMARY KEY (restaurant_id);


-- ---------------------------------------------------------------------------
-- Delivery
-- ---------------------------------------------------------------------------

DROP TABLE IF EXISTS stg_delivery;
CREATE TABLE stg_delivery AS
SELECT
    d.order_id,
    CASE WHEN CAST(NULLIF(d.promised_delivery_minutes, '') AS SIGNED) > 0
         THEN CAST(d.promised_delivery_minutes AS SIGNED) END AS promised_minutes,
    -- Zero minutes and sixteen hours are both impossible. The order stays, the
    -- delivery time does not.
    CASE WHEN CAST(NULLIF(d.actual_delivery_minutes, '') AS SIGNED) BETWEEN 1 AND 300
         THEN CAST(d.actual_delivery_minutes AS SIGNED) END AS actual_minutes,
    CAST(NULLIF(d.delivery_distance_km, '') AS DECIMAL(6,2)) AS distance_km,
    d.delivery_status
FROM raw_delivery d
JOIN stg_orders o ON d.order_id = o.order_id;

ALTER TABLE stg_delivery ADD PRIMARY KEY (order_id);


-- ---------------------------------------------------------------------------
-- Customer experience
-- ---------------------------------------------------------------------------

DROP TABLE IF EXISTS stg_customer_experience;
CREATE TABLE stg_customer_experience AS
SELECT
    e.order_id,
    -- The app only allows 1 to 5. Anything else is a broken record, so the
    -- rating goes and the order counts as unrated.
    --
    -- Ratings arrive as '4.0' rather than '4'. Going straight to an integer
    -- fails in MySQL strict mode, so it goes through DECIMAL first.
    CASE WHEN CAST(NULLIF(e.rating, '') AS DECIMAL(3,1)) BETWEEN 1 AND 5
         THEN CAST(CAST(e.rating AS DECIMAL(3,1)) AS SIGNED) END AS rating,
    CAST(NULLIF(e.complaint_flag, '') AS SIGNED) AS complaint_flag
FROM raw_customer_experience e
JOIN stg_orders o ON e.order_id = o.order_id;

ALTER TABLE stg_customer_experience ADD PRIMARY KEY (order_id);


-- ---------------------------------------------------------------------------
-- What survived
-- ---------------------------------------------------------------------------

-- Row counts here are lower than the raw layer, and they should be. The
-- difference is duplicates removed and orders dropped for being impossible.

SELECT 'stg_customers' AS table_name, COUNT(*) AS rows_kept FROM stg_customers
UNION ALL SELECT 'stg_orders',              COUNT(*) FROM stg_orders
UNION ALL SELECT 'stg_restaurants',         COUNT(*) FROM stg_restaurants
UNION ALL SELECT 'stg_delivery',            COUNT(*) FROM stg_delivery
UNION ALL SELECT 'stg_customer_experience', COUNT(*) FROM stg_customer_experience;

-- Nothing here should come back with a row.
SELECT 'city failed to standardise' AS problem, COUNT(*) AS rows_left FROM stg_customers WHERE city IS NULL
UNION ALL SELECT 'payment failed to standardise', COUNT(*) FROM stg_orders WHERE payment_method IS NULL
UNION ALL SELECT 'status outside the three allowed', COUNT(*) FROM stg_orders
          WHERE order_status NOT IN ('delivered','cancelled','failed')
UNION ALL SELECT 'order value still zero or less', COUNT(*) FROM stg_orders WHERE order_value <= 0
UNION ALL SELECT 'discount still above order value', COUNT(*) FROM stg_orders
          WHERE discount_amount > order_value;
