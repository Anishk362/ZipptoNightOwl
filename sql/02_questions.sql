-- Q1
SELECT count(*) AS delivered_orders FROM orders;
-- Q2
SELECT city, round(sum(gmv-refund),2) AS net_gmv, rank() OVER (ORDER BY sum(gmv-refund) DESC) AS rnk
FROM orders WHERE since_launch GROUP BY city ORDER BY rnk;
-- Q3
SELECT round(100*avg(night::INT),2) AS night_share_pct FROM orders WHERE since_launch;
-- Q4
SELECT CASE WHEN night THEN 'night' ELSE 'day' END AS period, round(avg(gmv),2) AS aov
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q5
SELECT CASE WHEN night THEN 'night' ELSE 'day' END AS period, round(100*avg(on_time::INT),2) AS on_time_pct
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q6
SELECT 'night' AS period, round((sum(cm_variable)
  - (SELECT count(*) FROM store_nights)*(SELECT night_store_cost_per_store_per_night_inr FROM cost))/count(*),2) AS cm_per_order
FROM orders WHERE since_launch AND night
UNION ALL SELECT 'day', round(avg(cm_variable),2) FROM orders WHERE since_launch AND NOT night;
-- Q7
SELECT o.city, round((sum(cm_variable) - any_value(n.nights)*any_value(k.night_store_cost_per_store_per_night_inr))/count(*),2) AS night_cm_per_order
FROM orders o JOIN (SELECT city, count(*) AS nights FROM store_nights GROUP BY city) n USING (city) CROSS JOIN cost k
WHERE since_launch AND night GROUP BY o.city ORDER BY 2;
-- Q8
SELECT count(*) AS night_customers, count(*) FILTER (n>=2) AS repeaters,
  round(100.0*count(*) FILTER (n>=2)/count(*),2) AS repeat_pct
FROM (SELECT customer_id, count(*) AS n FROM orders WHERE since_launch AND night GROUP BY 1);
-- Q9
SELECT CASE WHEN night THEN 'night' ELSE 'day' END AS period, round(100*sum(refund)/sum(gmv),3) AS refund_rate_pct
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q10
SELECT (SELECT count(*) FROM typed) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed;
-- Q11
SELECT count(*) AS utc_raw_rows FROM raw WHERE created_at LIKE '%Z';
-- Q12
WITH n AS (SELECT customer_id, count(*) AS orders FROM orders WHERE since_launch AND night GROUP BY 1),
g AS (SELECT grp, sum(coalesce(orders,0))*1.0/count(*) AS per_user FROM experiment LEFT JOIN n USING (customer_id) GROUP BY grp)
SELECT round(f.per_user,4) AS free_delivery, round(c.per_user,4) AS control,
  round(100*(f.per_user/c.per_user-1),2) AS lift_pct
FROM g f, g c WHERE f.grp='free_delivery' AND c.grp='control';
