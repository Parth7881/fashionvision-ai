-- Two login memberships, no grant to read the underlying records.
BEGIN;
CREATE ROLE fv_preview_watch NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE ROLE fv_stock_watch NOLOGIN NOSUPERUSER NOBYPASSRLS;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path=fv,pg_catalog;
GRANT USAGE ON SCHEMA fv TO fv_preview_watch,fv_stock_watch;

CREATE TABLE preview_watch_state(
 singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
 checked_at timestamptz NOT NULL,
 branches bigint NOT NULL, unhealthy bigint NOT NULL,
 overdue bigint NOT NULL, unsettled bigint NOT NULL, unverified bigint NOT NULL,
 slow boolean NOT NULL
);
CREATE TABLE stock_watch_state(
 singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
 polled_at timestamptz NOT NULL, audited_at timestamptz NOT NULL,
 slot date NOT NULL, checked bigint NOT NULL, held bigint NOT NULL
);
REVOKE ALL ON preview_watch_state,stock_watch_state FROM PUBLIC,fv_backend,fv_preview_watch,fv_stock_watch;

-- Locks are transaction scoped. A lost connection cannot leave a lease behind.
CREATE FUNCTION run_preview_watch() RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 IF NOT pg_try_advisory_xact_lock(172590,3801) THEN RETURN false; END IF;
 IF EXISTS(SELECT FROM fv.preview_watch_state WHERE checked_at BETWEEN
   clock_timestamp()-interval '20 seconds' AND clock_timestamp()) THEN RETURN false; END IF;
 -- Only open grants require capacity. Old unpaid or unremoved work always matters.
 WITH branches AS (
   SELECT count(*) AS total,count(*) FILTER(WHERE
    g.until_at<=statement_timestamp()
    OR NOT EXISTS(SELECT FROM fv.try_tick WHERE store_id=g.store_id
      AND last_ok>statement_timestamp()-interval '90 seconds' AND last_ok<=clock_timestamp())
    OR NOT EXISTS(SELECT FROM fv.try_reviewer r JOIN fv.membership m USING(store_id,account_id)
      WHERE r.store_id=g.store_id AND m.revoked_at IS NULL AND m.staff_role IN ('owner','catalogue_editor'))
    OR NOT EXISTS(SELECT FROM fv.try_asset a JOIN fv.edition e USING(store_id,variant_id,revision)
      WHERE a.store_id=g.store_id AND a.withdrawn_at IS NULL AND a.valid_until>statement_timestamp()
        AND e.retired_at IS NULL AND e.published_at IS NOT NULL)
    OR NOT EXISTS(SELECT FROM fv.preview_budget WHERE store_id=g.store_id AND retired_at IS NULL
      AND used<cap AND valid_from<=statement_timestamp() AND valid_until>statement_timestamp())
    OR EXISTS(SELECT FROM fv.try_visit WHERE store_id=g.store_id AND expires<=statement_timestamp())
   ) AS bad FROM fv.try_release g WHERE g.stopped_at IS NULL
 )
 INSERT INTO fv.preview_watch_state(checked_at,branches,unhealthy,overdue,unsettled,unverified,slow)
 SELECT clock_timestamp(),b.total,CASE WHEN coalesce(h.remaining,0)<=0 THEN b.total ELSE b.bad END,
    h.overdue,h.unsettled,h.unverified_removal,coalesce(h.decision_p95_seconds,0)>50
 FROM branches b CROSS JOIN fv.try_health h
 ON CONFLICT(singleton) DO UPDATE SET
   checked_at=excluded.checked_at,branches=excluded.branches,unhealthy=excluded.unhealthy,
   overdue=excluded.overdue,unsettled=excluded.unsettled,unverified=excluded.unverified,slow=excluded.slow;
 RETURN true;
END $$;

CREATE FUNCTION run_stock_watch() RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
 today date := (statement_timestamp() AT TIME ZONE 'UTC')::date;
 result record;
BEGIN
 IF NOT pg_try_advisory_xact_lock(172590,3802) THEN RETURN false; END IF;
 UPDATE fv.stock_watch_state SET polled_at=clock_timestamp()
 WHERE slot=today AND audited_at<=clock_timestamp();
 IF FOUND THEN RETURN false; END IF;
 SELECT * INTO STRICT result FROM fv.audit_stock();
 -- Quarantine and progress commit together, including when the count held is nonzero.
 INSERT INTO fv.stock_watch_state(polled_at,audited_at,slot,checked,held)
 VALUES(clock_timestamp(),clock_timestamp(),today,result.checked,result.held)
 ON CONFLICT(singleton) DO UPDATE SET polled_at=excluded.polled_at,
   audited_at=excluded.audited_at,slot=excluded.slot,checked=excluded.checked,held=excluded.held;
 RETURN true;
END $$;

CREATE FUNCTION scheduled_health(expected_build bytea)
RETURNS TABLE(preview_watch_stale int,preview_branches bigint,preview_unhealthy bigint,
 preview_wrong_build int,preview_overdue bigint,preview_unsettled bigint,
 preview_unverified_removal bigint,preview_slow int,stock_watch_stale int,
 stock_audit_overdue int,stock_checked bigint,stock_held bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
 SELECT (p.checked_at IS NULL OR p.checked_at NOT BETWEEN now()-interval '90 seconds' AND now())::int,
   coalesce(p.branches,0),coalesce(p.unhealthy,0),
   EXISTS(SELECT FROM fv.try_release WHERE stopped_at IS NULL AND build IS DISTINCT FROM expected_build)::int,
   coalesce(p.overdue,0),coalesce(p.unsettled,0),coalesce(p.unverified,0),coalesce(p.slow,false)::int,
   (s.polled_at IS NULL OR s.polled_at NOT BETWEEN now()-interval '390 seconds' AND now())::int,
   (s.slot IS NULL OR s.slot < ((now()-interval '10 minutes') AT TIME ZONE 'UTC')::date
      OR s.slot > (now() AT TIME ZONE 'UTC')::date OR s.audited_at>now())::int,
   coalesce(s.checked,0),(SELECT count(*) FROM fv.stock_quarantine)
 FROM (VALUES(true)) AS one(singleton)
 LEFT JOIN fv.preview_watch_state p USING(singleton)
 LEFT JOIN fv.stock_watch_state s USING(singleton)
$$;
REVOKE ALL ON FUNCTION run_preview_watch(),run_stock_watch(),scheduled_health(bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION run_preview_watch() TO fv_preview_watch;
GRANT EXECUTE ON FUNCTION run_stock_watch() TO fv_stock_watch;
GRANT EXECUTE ON FUNCTION scheduled_health(bytea) TO fv_backend;
COMMIT;
