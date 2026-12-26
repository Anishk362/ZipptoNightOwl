-- Queries behind the figures typed into report text. tests/test_checks.py asserts each value.

-- raw_rows
SELECT count(*) FROM raw;
-- test_rows_raw_and_dedup
SELECT (SELECT count(*) FROM typed WHERE is_test), (SELECT count(*) FROM dedup WHERE is_test);
-- refund_rows_raw_and_unique
SELECT (SELECT count(*) FROM typed WHERE status='REFUNDED'), (SELECT count(*) FROM dedup WHERE status='REFUNDED');
-- cancelled
SELECT count(*) FROM dedup WHERE status='CANCELLED' AND NOT is_test;
-- delivered_if_no_dedup_and_if_tests_kept
SELECT (SELECT count(*) FROM typed WHERE status='DELIVERED' AND NOT is_test), (SELECT count(*) FROM dedup WHERE status='DELIVERED');
-- duplicates_delivered_only_and_non_test
SELECT (SELECT count(*) FROM typed WHERE status='DELIVERED') - (SELECT count(*) FROM dedup WHERE status='DELIVERED'),
       (SELECT count(*) FROM typed WHERE NOT is_test) - (SELECT count(*) FROM dedup WHERE NOT is_test);
-- night_share_and_prelaunch_nights_without_timezone_fix
WITH w AS (SELECT ts - CASE WHEN source_system='legacy_pos' THEN INTERVAL 330 MINUTE ELSE INTERVAL 0 MINUTE END AS t
  FROM dedup WHERE status='DELIVERED' AND NOT is_test)
SELECT round(100*avg((hour(t)<4)::INT) FILTER (t >= '2026-09-28'),2), count(*) FILTER (t < '2026-09-28' AND hour(t)<4) FROM w;
-- refund_matches_on_exact_order_id
SELECT count(*) FROM dedup r JOIN orders o ON r.order_id=o.order_id WHERE r.status='REFUNDED';
-- night_refund_rate_if_dated_by_refund_row
SELECT round(100*(SELECT sum(-gmv) FROM dedup WHERE status='REFUNDED' AND ts>='2026-09-28' AND hour(ts)<4)
  / (SELECT sum(gmv) FROM orders WHERE since_launch AND night),2);
-- within_15_minutes_day_and_night
SELECT round(100*avg((delivered_minutes<=15)::INT) FILTER (NOT night),1),
       round(100*avg((delivered_minutes<=15)::INT) FILTER (night),1) FROM orders WHERE since_launch;
-- margin_net_of_refunds_night_and_day
SELECT round(sum(cm_variable-store_cost-refund) FILTER (night) / count(*) FILTER (night),2),
       round(sum(cm_variable-store_cost-refund) FILTER (NOT night) / count(*) FILTER (NOT night),2)
FROM orders WHERE since_launch;
-- store_nights_total_and_idle
SELECT count(*), count(*) FILTER (orders=0) FROM store_nights;
-- city_night_margin_net_of_refunds_hyderabad_gurugram
SELECT round((sum(cm_variable-store_cost-refund) FILTER (city='Hyderabad')) / count(*) FILTER (city='Hyderabad'),2),
       round((sum(cm_variable-store_cost-refund) FILTER (city='Gurugram')) / count(*) FILTER (city='Gurugram'),2)
FROM orders WHERE since_launch AND night;
-- repeat_pct_if_any_second_order
SELECT round(100.0*count(*) FILTER (n>=2)/count(*),2) FROM (SELECT customer_id, count(*) AS n FROM orders
  WHERE since_launch GROUP BY 1 HAVING count(*) FILTER (night) > 0);
-- variable_margin_per_night_order_control_free
SELECT round(avg(cm_variable) FILTER (grp='control')), round(avg(cm_variable) FILTER (grp='free_delivery'))
FROM orders WHERE since_launch AND night;
-- night_promo_use_pct_free_control
SELECT round(100*avg((promo_code IS NOT NULL)::INT) FILTER (e.grp='free_delivery'),1),
       round(100*avg((promo_code IS NOT NULL)::INT) FILTER (e.grp='control'),1)
FROM dedup d JOIN experiment e USING (customer_id)
WHERE status='DELIVERED' AND ts>='2026-09-28' AND hour(ts)<4;
-- night_delivery_fee_free_control
SELECT max(delivery_fee) FILTER (grp='free_delivery'), min(delivery_fee) FILTER (grp='control') FROM orders WHERE night;
-- clean_checks_all_zero
SELECT
  (SELECT count(*) FROM refunds r ANTI JOIN orders o USING (order_id)),
  (SELECT count(*) FROM orders WHERE night AND NOT since_launch),
  (SELECT count(*) FROM orders o JOIN stores s USING (store_id) WHERE o.night AND NOT s.night_enabled),
  (SELECT count(*) FROM dedup d JOIN read_csv('data/customers.csv') c USING (customer_id)
     WHERE NOT d.is_test AND (c.signup_date::DATE > d.ts::DATE OR c.city <> d.city)),
  (SELECT count(*) FROM dedup d JOIN stores s USING (store_id)
     JOIN read_csv('data/riders.csv') r USING (rider_id) WHERE NOT d.is_test AND (d.city <> s.city OR r.city <> s.city)),
  (SELECT count(*) FROM dedup WHERE NOT is_test AND status='DELIVERED'
     AND (CASE WHEN promo_code IS NULL THEN discount > 0 ELSE abs(discount - least(0.15*gmv, 75)) > 0.02 END));
