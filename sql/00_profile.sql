SELECT count(*) AS row_count, count(DISTINCT order_id) AS ids, count(DISTINCT (order_id, status)) AS id_status
FROM read_csv('data/orders.csv', all_varchar=true);
SELECT source_system, count(*) AS row_count, min(created_at) AS first_ts, max(created_at) AS last_ts
FROM read_csv('data/orders.csv', all_varchar=true) GROUP BY 1;
SELECT substr(created_at, 12, 2) AS hour_as_written,
  count(*) FILTER (source_system='app') AS app_orders,
  count(*) FILTER (source_system='legacy_pos') AS legacy_orders
FROM read_csv('data/orders.csv', all_varchar=true) WHERE status='DELIVERED' GROUP BY 1 ORDER BY 1;
SELECT city, count(*) AS row_count FROM read_csv('data/orders.csv', all_varchar=true) GROUP BY 1 ORDER BY 1;
SELECT status, is_test, count(*) AS row_count, min(gmv::DOUBLE) AS min_gmv, max(gmv::DOUBLE) AS max_gmv
FROM read_csv('data/orders.csv', all_varchar=true) GROUP BY 1, 2 ORDER BY 1, 2;
SELECT order_id, status, gmv, created_at FROM read_csv('data/orders.csv', all_varchar=true)
WHERE status='REFUNDED' LIMIT 3;
SELECT order_id, source_system, created_at, city FROM read_csv('data/orders.csv', all_varchar=true)
WHERE order_id='O0000129';