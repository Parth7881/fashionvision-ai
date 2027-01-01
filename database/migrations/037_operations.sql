BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- One row per expiry login. No visitor, device, request or product dimensions.
CREATE TABLE expiry_heartbeat(
 login_oid oid PRIMARY KEY REFERENCES expiry_assignment ON DELETE CASCADE,
 checked_at timestamptz NOT NULL, oldest_seconds bigint NOT NULL CHECK(oldest_seconds >= 0)
);
CREATE FUNCTION expiry_healthy(age_seconds bigint) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
 INSERT INTO fv.expiry_heartbeat(login_oid,checked_at,oldest_seconds)
 SELECT login_oid,clock_timestamp(),age_seconds FROM fv.expiry_assignment
 WHERE login_oid = session_user::regrole
 ON CONFLICT(login_oid) DO UPDATE SET checked_at=excluded.checked_at,
 oldest_seconds=excluded.oldest_seconds
$$;

CREATE FUNCTION service_health()
RETURNS TABLE(stale bigint,oldest bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
 SELECT count(*) FILTER (WHERE h.checked_at IS NULL OR h.checked_at < now()-interval '90 seconds'),
 coalesce(max(h.oldest_seconds),0)
 FROM fv.store s LEFT JOIN fv.expiry_assignment a ON a.store_id=s.id
 LEFT JOIN fv.expiry_heartbeat h USING(login_oid)
$$;
REVOKE ALL ON FUNCTION expiry_healthy(bigint),service_health() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION expiry_healthy(bigint) TO fv_expiry;
GRANT EXECUTE ON FUNCTION service_health() TO fv_backend;
COMMIT;
