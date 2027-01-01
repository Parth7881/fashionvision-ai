BEGIN;
CREATE ROLE fv_expiry NOLOGIN NOSUPERUSER NOBYPASSRLS;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- One dedicated maintenance login per store. No grants on the mapping,
-- fitting tables or arbitrary-store maintenance function for the worker.
CREATE TABLE expiry_assignment (
    login_oid oid PRIMARY KEY,
    store_id uuid NOT NULL REFERENCES store
);
GRANT USAGE ON SCHEMA fv TO fv_expiry;

CREATE FUNCTION expiry_tick()
RETURNS TABLE (closed integer, overdue bigint, oldest_seconds bigint)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    branch uuid;
    checked_at timestamptz;
BEGIN
    SELECT a.store_id INTO branch
    FROM fv.expiry_assignment a JOIN pg_catalog.pg_roles r ON r.oid = a.login_oid
    WHERE r.rolname = SESSION_USER AND r.rolcanlogin;
    IF branch IS NULL THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;

    closed := fv.expire_manual_fittings(branch);
    checked_at := clock_timestamp();
    SELECT count(*), coalesce(floor(extract(epoch FROM checked_at - min(deadline)))::bigint, 0)
      INTO overdue, oldest_seconds
    FROM (
        SELECT least(last_activity_at + interval '2 minutes',
                     started_at + interval '15 minutes') AS deadline
        FROM fv.fitting
        WHERE store_id = branch AND api_version = 2 AND ended_at IS NULL
    ) pending WHERE deadline <= checked_at;
    RETURN NEXT;
END $$;
REVOKE ALL ON FUNCTION expiry_tick() FROM PUBLIC, fv_backend;
GRANT EXECUTE ON FUNCTION expiry_tick() TO fv_expiry;
COMMIT;
