BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path=fv,pg_catalog;
CREATE INDEX fitting_branch_period ON fitting(store_id,started_at) INCLUDE(id);

-- Return only calendar-day counts to the branch owner. No fitting identifiers
-- or device/visitor fields escape the aggregation. Date filters use the branch
-- timezone at query time and never rely on the Windows host clock.
CREATE FUNCTION owner_days(days integer)
RETURNS TABLE(day date, fittings bigint, linked_fittings bigint, sales bigint,
              linked_sales bigint, sold bigint, returned bigint, held bigint,
              released bigint, written_off bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
 WITH scope AS MATERIALIZED (
   SELECT id,reporting_zone AS zone,statement_timestamp() AS cutoff,
          (statement_timestamp() AT TIME ZONE reporting_zone)::date AS today
   FROM fv.store WHERE id=fv.store_id() AND fv.staff_role()='owner'
   AND days IN (1,7,30,90)
 ), bounds AS (
   SELECT *,((today-(days-1))::timestamp AT TIME ZONE zone) AS start_at FROM scope
 ), ops AS MATERIALIZED (
   SELECT (o.occurred_at AT TIME ZONE b.zone)::date AS d, o.id, o.operation,
          l.fitting_id, o.occurred_at, count(*) AS units
   FROM bounds b JOIN fv.stock_operation o ON o.store_id=b.id
      AND o.occurred_at>=b.start_at AND o.occurred_at<=b.cutoff
      AND o.operation IN ('sale','return','hold','release','write_off')
   JOIN fv.stock_event e ON (e.store_id,e.operation_id)=(o.store_id,o.id)
   LEFT JOIN fv.sale_link l ON (l.store_id,l.sale_id)=(o.store_id,o.id) AND o.operation='sale'
   GROUP BY o.store_id,o.id,l.fitting_id,b.zone
 ), daily AS (
   SELECT d,count(*) FILTER(WHERE operation='sale') AS receipts,
          count(fitting_id) AS linked,
          sum(units) FILTER(WHERE operation='sale') AS out_units,
          sum(units) FILTER(WHERE operation IN ('return','hold')) AS in_units,
          sum(units) FILTER(WHERE operation='hold') AS placed,
          sum(units) FILTER(WHERE operation='release') AS resolved,
          sum(units) FILTER(WHERE operation='write_off') AS discarded
   FROM ops GROUP BY d
 ), conversions AS (
   SELECT fitting_id,max(occurred_at) AS latest FROM ops
   WHERE fitting_id IS NOT NULL GROUP BY fitting_id
 ), visits AS (
   SELECT (f.started_at AT TIME ZONE b.zone)::date AS d,
          count(*) AS started, count(*) FILTER(WHERE c.latest>=f.started_at) AS matched
   FROM bounds b JOIN fv.fitting f ON f.store_id=b.id
      AND f.started_at>=b.start_at AND f.started_at<=b.cutoff
   LEFT JOIN conversions c ON c.fitting_id=f.id GROUP BY 1
 )
 SELECT b.today-i,coalesce(v.started,0),coalesce(v.matched,0),
        coalesce(r.receipts,0),coalesce(r.linked,0),
        coalesce(r.out_units,0)::bigint,coalesce(r.in_units,0)::bigint,
        coalesce(r.placed,0)::bigint,coalesce(r.resolved,0)::bigint,coalesce(r.discarded,0)::bigint
 FROM bounds b CROSS JOIN generate_series(0,days-1) i
 LEFT JOIN daily r ON r.d=b.today-i LEFT JOIN visits v ON v.d=b.today-i ORDER BY i
$$;
REVOKE ALL ON FUNCTION owner_days(integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION owner_days(integer) TO fv_backend;
COMMIT;
