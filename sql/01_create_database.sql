-- Creates the database and the raw tables.
-- MySQL 8. Run this first.

CREATE DATABASE IF NOT EXISTS zomato_retention;
USE zomato_retention;

-- Everything in the raw layer is text.
--
-- That looks wrong at first. The reason is that the raw layer has one job: get
-- the files in without losing anything. If order_value were DECIMAL, the 1,297
-- blank prices and the negative ones would either fail the load or get quietly
-- turned into zero, and a zero is a lie. As text, they arrive exactly as they
-- are in the file, and the quality checks in 03 can count them.
--
-- Types get applied in the staging layer, once the bad values have been dealt
-- with on purpose rather than by accident.

DROP TABLE IF EXISTS raw_customers;
CREATE TABLE raw_customers (
    customer_id         VARCHAR(50),
    signup_date         VARCHAR(50),
    city                VARCHAR(100),
    acquisition_channel VARCHAR(50)
);

DROP TABLE IF EXISTS raw_orders;
CREATE TABLE raw_orders (
    order_id        VARCHAR(50),
    customer_id     VARCHAR(50),
    restaurant_id   VARCHAR(50),
    order_datetime  VARCHAR(50),
    order_value     VARCHAR(50),
    discount_amount VARCHAR(50),
    delivery_fee    VARCHAR(50),
    order_status    VARCHAR(50),
    payment_method  VARCHAR(50)
);

DROP TABLE IF EXISTS raw_restaurants;
CREATE TABLE raw_restaurants (
    restaurant_id   VARCHAR(50),
    restaurant_name VARCHAR(200),
    cuisine         VARCHAR(100),
    city            VARCHAR(100),
    price_category  VARCHAR(50),
    rating          VARCHAR(50)
);

DROP TABLE IF EXISTS raw_delivery;
CREATE TABLE raw_delivery (
    order_id                  VARCHAR(50),
    promised_delivery_minutes VARCHAR(50),
    actual_delivery_minutes   VARCHAR(50),
    delivery_distance_km      VARCHAR(50),
    delivery_status           VARCHAR(50)
);

DROP TABLE IF EXISTS raw_customer_experience;
CREATE TABLE raw_customer_experience (
    order_id       VARCHAR(50),
    rating         VARCHAR(50),
    complaint_flag VARCHAR(50)
);

-- No primary keys and no foreign keys here on purpose. The data has duplicate
-- IDs and orders pointing at restaurants that do not exist. A primary key would
-- reject those rows on load, and then they could never be counted or explained.
-- The keys go on in staging, after the problems have been handled.
