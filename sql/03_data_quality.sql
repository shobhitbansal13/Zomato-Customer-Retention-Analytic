-- Finds everything wrong with the raw data. Fixes nothing.
-- MySQL 8. Run after 02_raw_layer.sql.

-- Every check is written as a business problem, not a file problem. "An order
-- dated before the customer signed up" is something a person has to decide
-- about. "Null in column 4" is not.
--
-- The results go into dq_issues, which is the source for docs/data_quality.md.
-- The treatment column says what the staging layer does about each problem, so
-- the decision and the reason sit next to the count.

USE zomato_retention;

DROP TABLE IF EXISTS dq_issues;
CREATE TABLE dq_issues (
    check_name    VARCHAR(120),
    source_table  VARCHAR(40),
    rows_affected INT,
    what_it_means VARCHAR(300),
    treatment     VARCHAR(400)
);


-- ---------------------------------------------------------------------------
-- The same record showing up twice
-- ---------------------------------------------------------------------------

-- COUNT(*) minus COUNT(DISTINCT id) is the number of rows that are a repeat of
-- an id already seen, which is what we want. COUNT(DISTINCT id) on its own
-- would tell us how many orders exist, not how many rows are surplus.
INSERT INTO dq_issues
SELECT 'order_id appears more than once', 'raw_orders',
       COUNT(*) - COUNT(DISTINCT order_id),
       'The same order was sent twice in the extract.',
       'Keep one row per order_id in staging.'
FROM raw_orders;

-- Worse than a plain duplicate: the two copies disagree about what happened.
INSERT INTO dq_issues
SELECT 'duplicate order_id with a different status each time', 'raw_orders',
       COUNT(*),
       'Two copies of one order disagree on whether it was delivered.',
       'Keep cancelled over delivered. A cancellation is an update to an order that was already recorded, so it is the later truth.'
FROM (
    SELECT order_id
    FROM raw_orders
    GROUP BY order_id
    HAVING COUNT(DISTINCT LOWER(order_status)) > 1
) AS conflicting;

INSERT INTO dq_issues
SELECT 'customer_id appears more than once', 'raw_customers',
       COUNT(*) - COUNT(DISTINCT customer_id),
       'The same customer is in the file twice.',
       'Keep one row per customer_id in staging.'
FROM raw_customers;


-- ---------------------------------------------------------------------------
-- Money that cannot be right
-- ---------------------------------------------------------------------------

-- A missing price arrives from the CSV as an empty string, not as NULL,
-- because the raw columns are text. Both are checked.
INSERT INTO dq_issues
SELECT 'order_value is missing', 'raw_orders',
       SUM(CASE WHEN order_value IS NULL OR order_value = '' THEN 1 ELSE 0 END),
       'We do not know what the customer spent.',
       'Keep the order, leave the value null. It still counts as an order for the repeat rate, and it is excluded from average spend.'
FROM raw_orders;

INSERT INTO dq_issues
SELECT 'order_value is zero or negative', 'raw_orders',
       SUM(CASE WHEN CAST(NULLIF(order_value, '') AS DECIMAL(12,2)) <= 0 THEN 1 ELSE 0 END),
       'An order cannot cost nothing or less than nothing.',
       'Set to null and treat like a missing value.'
FROM raw_orders;

INSERT INTO dq_issues
SELECT 'discount is bigger than the order', 'raw_orders',
       SUM(CASE WHEN CAST(NULLIF(discount_amount, '') AS DECIMAL(12,2))
                   > CAST(NULLIF(order_value, '') AS DECIMAL(12,2)) THEN 1 ELSE 0 END),
       'The customer would have been paid to eat.',
       'Set the discount to null and flag the order so it drops out of the discount analysis.'
FROM raw_orders;

INSERT INTO dq_issues
SELECT 'discount or delivery fee is negative', 'raw_orders',
       SUM(CASE WHEN CAST(NULLIF(discount_amount, '') AS DECIMAL(12,2)) < 0
                  OR CAST(NULLIF(delivery_fee, '')    AS DECIMAL(12,2)) < 0 THEN 1 ELSE 0 END),
       'Negative money in a field that should never be negative.',
       'Set to null.'
FROM raw_orders;


-- ---------------------------------------------------------------------------
-- Records pointing at things that do not exist
-- ---------------------------------------------------------------------------

INSERT INTO dq_issues
SELECT 'restaurant_id is not in the restaurants table', 'raw_orders',
       COUNT(*),
       'The order points at a restaurant we have no record of.',
       'Keep the order, since the customer still ordered. Cuisine and price band come through as null and get their own group in the analysis.'
FROM raw_orders o
LEFT JOIN raw_restaurants r ON o.restaurant_id = r.restaurant_id
WHERE r.restaurant_id IS NULL;

INSERT INTO dq_issues
SELECT 'customer_id is not in the customers table', 'raw_orders',
       COUNT(*),
       'An order with nobody attached to it.',
       'Drop it. A retention study needs a customer.'
FROM raw_orders o
LEFT JOIN (SELECT DISTINCT customer_id FROM raw_customers) c
       ON o.customer_id = c.customer_id
WHERE c.customer_id IS NULL;

INSERT INTO dq_issues
SELECT 'order has no delivery record', 'raw_orders',
       COUNT(*),
       'We cannot tell how long this delivery took.',
       'Keep the order. Delivery time is null and gets its own group, so the missing ones stay visible instead of quietly disappearing.'
FROM raw_orders o
LEFT JOIN raw_delivery d ON o.order_id = d.order_id
WHERE d.order_id IS NULL;

INSERT INTO dq_issues
SELECT 'delivery record with no matching order', 'raw_delivery',
       COUNT(*),
       'A delivery for an order that is not in the orders file.',
       'Drop it.'
FROM raw_delivery d
LEFT JOIN (SELECT DISTINCT order_id FROM raw_orders) o ON d.order_id = o.order_id
WHERE o.order_id IS NULL;

INSERT INTO dq_issues
SELECT 'rating with no matching order', 'raw_customer_experience',
       COUNT(*),
       'A rating for an order that is not in the orders file.',
       'Drop it.'
FROM raw_customer_experience e
LEFT JOIN (SELECT DISTINCT order_id FROM raw_orders) o ON e.order_id = o.order_id
WHERE o.order_id IS NULL;


-- ---------------------------------------------------------------------------
-- Things that break the order of events
-- ---------------------------------------------------------------------------

-- Joining straight to raw_customers would double count the 80 duplicated
-- customers, so the join goes to a deduplicated copy. The duplicate rows are
-- exact copies, so DISTINCT is safe here.
INSERT INTO dq_issues
SELECT 'order dated before the customer signed up', 'raw_orders',
       COUNT(*),
       'Someone ordered before they had an account.',
       'Drop the order. It cannot be a first order, and leaving it in would give the customer a first order date that never happened.'
FROM raw_orders o
JOIN (SELECT DISTINCT customer_id, signup_date FROM raw_customers) c
  ON o.customer_id = c.customer_id
WHERE DATE(CAST(o.order_datetime AS DATETIME)) < CAST(c.signup_date AS DATE);


-- ---------------------------------------------------------------------------
-- Values outside the range they are supposed to live in
-- ---------------------------------------------------------------------------

INSERT INTO dq_issues
SELECT 'delivery took no time at all, or over five hours', 'raw_delivery',
       SUM(CASE WHEN CAST(NULLIF(actual_delivery_minutes, '') AS SIGNED) <= 0
                  OR CAST(NULLIF(actual_delivery_minutes, '') AS SIGNED) > 300
                THEN 1 ELSE 0 END),
       'Nobody delivers in zero minutes or after sixteen hours.',
       'Set to null. The order stays, the delivery time does not.'
FROM raw_delivery;

INSERT INTO dq_issues
SELECT 'promised time is zero or negative', 'raw_delivery',
       SUM(CASE WHEN CAST(NULLIF(promised_delivery_minutes, '') AS SIGNED) <= 0 THEN 1 ELSE 0 END),
       'A promise of no time at all.',
       'Set to null.'
FROM raw_delivery;

INSERT INTO dq_issues
SELECT 'rating is outside 1 to 5', 'raw_customer_experience',
       SUM(CASE WHEN CAST(NULLIF(rating, '') AS DECIMAL(4,2)) < 1
                  OR CAST(NULLIF(rating, '') AS DECIMAL(4,2)) > 5 THEN 1 ELSE 0 END),
       'The app only allows 1 to 5, so these are broken records.',
       'Drop the rating. The order stays and counts as unrated.'
FROM raw_customer_experience;


-- ---------------------------------------------------------------------------
-- The same thing written several different ways
-- ---------------------------------------------------------------------------

-- This one matters more than it looks. Grouping by city without fixing it
-- splits Bengaluru into four different cities and every city number is wrong.
-- COLLATE utf8mb4_bin forces a case sensitive, exact byte comparison.
-- Without it MySQL uses its default collation, which ignores case, so
-- BENGALURU would match Bengaluru and this check would miss most of the
-- problem. The same applies to the two checks below.
INSERT INTO dq_issues
SELECT 'city spelled in a non-standard way', 'raw_customers',
       SUM(CASE WHEN city COLLATE utf8mb4_bin NOT IN ('Delhi NCR','Mumbai','Bengaluru','Hyderabad','Pune','Kolkata')
                THEN 1 ELSE 0 END),
       'Six cities are written sixteen different ways, including Bangalore, BENGALURU and Mumbai with a leading space.',
       'Trim the spaces, fix the casing, map Bangalore to Bengaluru.'
FROM raw_customers;

-- And this one matters most of all, because the whole KPI depends on matching
-- the word delivered. DELIVERED would silently fail that test.
INSERT INTO dq_issues
SELECT 'order_status in the wrong case', 'raw_orders',
       SUM(CASE WHEN order_status COLLATE utf8mb4_bin NOT IN ('delivered','cancelled','failed') THEN 1 ELSE 0 END),
       'DELIVERED and delivered are the same thing but do not group together.',
       'Lowercase it in staging.'
FROM raw_orders;

INSERT INTO dq_issues
SELECT 'payment_method written a different way', 'raw_orders',
       SUM(CASE WHEN payment_method COLLATE utf8mb4_bin NOT IN ('UPI','Card','Cash','Wallet') THEN 1 ELSE 0 END),
       'Written as UPI and upi, Card and CARD, Cash and Cash on Delivery, Wallet and wallet.',
       'Map each spelling to one label.'
FROM raw_orders;


-- ---------------------------------------------------------------------------
-- The report
-- ---------------------------------------------------------------------------

SELECT * FROM dq_issues ORDER BY rows_affected DESC;

SELECT SUM(rows_affected)                             AS total_problem_rows,
       SUM(CASE WHEN rows_affected > 0 THEN 1 ELSE 0 END) AS checks_that_found_something,
       COUNT(*)                                       AS checks_run
FROM dq_issues;

-- Checks that found nothing are left in the table rather than deleted. A check
-- that passes is still evidence that somebody looked.
