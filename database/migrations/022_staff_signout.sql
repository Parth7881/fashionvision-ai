BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- The caller never supplies an account or target branch. Session lookup and
-- access checks already ran in this transaction. Only this bearer can end.
CREATE FUNCTION end_staff_session(token_digest bytea) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
    UPDATE fv.api_session s SET revoked_at=clock_timestamp()
    WHERE s.digest=token_digest AND s.kind='staff'
      AND current_setting('fv.kind',true)='staff'
      AND s.actor_id=fv.actor_id() AND s.store_id=fv.store_id()
      AND s.revoked_at IS NULL
$$;
REVOKE ALL ON FUNCTION end_staff_session(bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION end_staff_session(bytea) TO fv_backend;
COMMIT;
