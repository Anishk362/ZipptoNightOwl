-- Read everything as text so nothing is parsed silently
CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('data/orders.csv', all_varchar=true);
CREATE OR REPLACE TABLE stores AS SELECT store_id, city, night_enabled::BOOLEAN AS night_enabled
  FROM read_csv('data/stores.csv', all_varchar=true);
CREATE OR REPLACE TABLE experiment AS SELECT customer_id, experiment_group AS grp
  FROM read_csv('data/experiment_assignment.csv', all_varchar=true);
CREATE OR REPLACE TABLE rider_cost AS SELECT hour::INT AS hour, rider_cost_per_order::DOUBLE AS rider_cost
  FROM read_csv('data/cost_rider_by_hour.csv', all_varchar=true);
CREATE OR REPLACE TABLE cost AS SELECT * FROM read_json('data/cost_sheet.json');
CREATE OR REPLACE TABLE city_map AS SELECT * FROM (VALUES
  ('bengaluru','Bengaluru'),('bangalore','Bengaluru'),('blr','Bengaluru'),
  ('mumbai','Mumbai'),('bombay','Mumbai'),('gurugram','Gurugram'),('gurgaon','Gurugram'),
  ('hyderabad','Hyderabad'),('hyd','Hyderabad')) t(raw_city, city);

-- legacy_pos writes UTC (ISO-8601 with Z); app writes IST. A new format fails loudly.
CREATE OR REPLACE TABLE typed AS
SELECT order_id, regexp_replace(order_id,'-R$','') AS parent_id, customer_id, store_id, rider_id,
  m.city, source_system, status,
  CASE source_system
    WHEN 'legacy_pos' THEN strptime(created_at,'%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE
    ELSE strptime(created_at,'%Y-%m-%d %H:%M:%S') END AS ts,
  gmv::DOUBLE AS gmv, discount::DOUBLE AS discount, delivery_fee::DOUBLE AS delivery_fee, promo_code,
  promised_minutes::INT AS promised_minutes, delivered_minutes::DOUBLE AS delivered_minutes,
  is_test::BOOLEAN AS is_test
FROM raw r LEFT JOIN city_map m ON lower(trim(r.city)) = m.raw_city;

-- Same order logged by both systems, or twice by one. Status stays in the key.
CREATE OR REPLACE TABLE dedup AS SELECT * FROM typed
  QUALIFY row_number() OVER (PARTITION BY order_id, status ORDER BY source_system) = 1;

-- Refund ids carry a -R suffix: join on parent_id, one row per parent
CREATE OR REPLACE TABLE refunds AS SELECT parent_id AS order_id, sum(-gmv) AS refund
  FROM dedup WHERE status='REFUNDED' AND NOT is_test GROUP BY 1;

CREATE OR REPLACE TABLE orders AS
WITH x AS (
  SELECT d.order_id, d.customer_id, d.store_id, s.city, d.ts, hour(d.ts) AS hour,
    hour(d.ts) < 4 AS night, d.ts >= TIMESTAMP '2026-09-28' AS since_launch,
    date_diff('day', DATE '2026-08-03', d.ts::DATE)//7 + 1 AS week,
    e.grp, d.gmv, d.discount, d.delivery_fee, coalesce(r.refund,0) AS refund,
    d.delivered_minutes <= d.promised_minutes AS on_time, d.delivered_minutes, d.promised_minutes,
    k.gross_margin_on_goods*(d.gmv-d.discount) + d.delivery_fee
      - c.rider_cost - k.packaging_cost_per_order AS cm_variable,
    k.night_store_cost_per_store_per_night_inr AS night_cost
  FROM dedup d JOIN stores s USING (store_id)
    JOIN rider_cost c ON c.hour = hour(d.ts) CROSS JOIN cost k
    LEFT JOIN experiment e USING (customer_id) LEFT JOIN refunds r ON r.order_id = d.order_id
  WHERE d.status='DELIVERED' AND NOT d.is_test)
SELECT * EXCLUDE (night_cost),
  CASE WHEN night AND since_launch
    THEN night_cost / count(*) OVER (PARTITION BY store_id, ts::DATE, night) ELSE 0 END AS store_cost
FROM x;

-- Every night-enabled store x every night, including nights with zero orders
CREATE OR REPLACE TABLE store_nights AS
WITH days AS (SELECT unnest(generate_series(DATE '2026-09-28',
  (SELECT max(ts)::DATE FROM orders), INTERVAL 1 DAY))::DATE AS d)
SELECT s.store_id, s.city, days.d AS night_date, count(o.order_id) AS orders
FROM stores s CROSS JOIN days
LEFT JOIN orders o ON o.store_id=s.store_id AND o.night AND o.ts::DATE=days.d
WHERE s.night_enabled GROUP BY ALL;
