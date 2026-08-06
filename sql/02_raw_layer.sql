-- Loads the five CSVs into the raw tables, exactly as they are.
-- MySQL 8. Run after 01_create_database.sql.

-- LOCAL INFILE has to be switched on in two places before this works, and it is
-- off by default in both because it lets the client read files off your disk.
--
-- On the client, in MySQL Workbench:
--   Right click your connection > Edit Connection > Advanced > Others,
--   add on its own line:   OPT_LOCAL_INFILE=1
--   Then close the query tab and reconnect. The flag only applies to a new
--   connection.
--
-- On the server:
--   SET GLOBAL local_infile = 1;   (needs a user with SUPER, so root)
--
-- Error 2068, "file request rejected due to restrictions on access", means the
-- client side is missing. That is the Workbench setting above, not the SET
-- GLOBAL.
--
-- From the command line client the same thing is one flag:
--   mysql --local-infile=1 -u root -p
--
-- If none of that works, there is a fallback that needs no settings at all:
-- sql/02b_raw_layer_inserts.sql loads the same rows with plain INSERT
-- statements. Run it with File > Run SQL Script rather than opening it, since
-- it is 11 MB. It is not committed, because it is the same data as the CSVs.

USE zomato_retention;

SET GLOBAL local_infile = 1;

-- Change this path if the repo is not on your desktop.
-- Forward slashes, even on Windows. MySQL will not accept backslashes here.

LOAD DATA LOCAL INFILE 'C:/Users/91916/Desktop/Zomato-Customer-Retention-Analytics/data/raw/customers.csv'
INTO TABLE raw_customers
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES;

LOAD DATA LOCAL INFILE 'C:/Users/91916/Desktop/Zomato-Customer-Retention-Analytics/data/raw/orders.csv'
INTO TABLE raw_orders
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES;

LOAD DATA LOCAL INFILE 'C:/Users/91916/Desktop/Zomato-Customer-Retention-Analytics/data/raw/restaurants.csv'
INTO TABLE raw_restaurants
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES;

LOAD DATA LOCAL INFILE 'C:/Users/91916/Desktop/Zomato-Customer-Retention-Analytics/data/raw/delivery.csv'
INTO TABLE raw_delivery
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES;

LOAD DATA LOCAL INFILE 'C:/Users/91916/Desktop/Zomato-Customer-Retention-Analytics/data/raw/customer_experience.csv'
INTO TABLE raw_customer_experience
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES;


-- Check the load worked before going any further. If a row count is short, the
-- most likely cause is line endings: the files are written on Linux with \n,
-- and Windows tools sometimes save them back as \r\n. If that happens, change
-- LINES TERMINATED BY to '\r\n' and reload.

SELECT 'raw_customers'           AS table_name, COUNT(*) AS rows_loaded, 40080 AS rows_expected FROM raw_customers
UNION ALL
SELECT 'raw_orders',             COUNT(*), 58250 FROM raw_orders
UNION ALL
SELECT 'raw_restaurants',        COUNT(*), 1200  FROM raw_restaurants
UNION ALL
SELECT 'raw_delivery',           COUNT(*), 57790 FROM raw_delivery
UNION ALL
SELECT 'raw_customer_experience',COUNT(*), 16815 FROM raw_customer_experience;
