BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- No direct device/session grants for the runtime role. The only command
-- payload is a target UUID, so retain that exact value for replay comparison.
CREATE TABLE device_revocation (
    store_id uuid NOT NULL,
    owner_id uuid NOT NULL,
    request_key uuid NOT NULL,
    device_id uuid NOT NULL,
    requested_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (store_id,owner_id,request_key),
    FOREIGN KEY (store_id,owner_id) REFERENCES membership,
    FOREIGN KEY (store_id,device_id) REFERENCES device
);
ALTER TABLE device_revocation ENABLE ROW LEVEL SECURITY;

CREATE FUNCTION list_devices()
RETURNS TABLE(device_id uuid, state text, expires_at timestamptz, revoked_at timestamptz)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
    IF fv.staff_role() IS DISTINCT FROM 'owner' THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    RETURN QUERY
        SELECT d.id, CASE WHEN d.revoked_at IS NOT NULL THEN 'revoked'
                     WHEN d.expires_at<=statement_timestamp() THEN 'expired'
                     ELSE 'active' END, d.expires_at, d.revoked_at
        FROM fv.device d WHERE d.store_id=fv.store_id() ORDER BY d.id;
END $$;

CREATE FUNCTION revoke_device(target uuid, command_key uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    branch uuid := fv.store_id();
    operator_id uuid := fv.actor_id();
    protocol smallint;
    previous_protocol text := current_setting('fv.fitting_api',true);
    stamp timestamptz;
BEGIN
    -- Hold the verified owner's membership until the operation commits.
    PERFORM 1 FROM fv.membership WHERE store_id=branch AND account_id=operator_id
        AND current_setting('fv.kind',true)='staff' AND staff_role='owner'
        AND revoked_at IS NULL FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION 'access_denied' USING ERRCODE='42501'; END IF;
    IF NOT EXISTS (SELECT FROM fv.device WHERE store_id=branch AND id=target) THEN
        RAISE EXCEPTION 'resource_unavailable' USING ERRCODE='23503';
    END IF;

    -- Same serialization boundary as device API transactions.
    PERFORM pg_advisory_xact_lock(hashtextextended(target::text,0));
    INSERT INTO fv.device_revocation(store_id,owner_id,request_key,device_id)
        VALUES (branch,operator_id,command_key,target) ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN
        IF NOT EXISTS (SELECT FROM fv.device_revocation WHERE store_id=branch
            AND owner_id=operator_id AND request_key=command_key AND device_id=target)
        THEN RAISE EXCEPTION 'request_key_reused' USING ERRCODE='22023'; END IF;
        RETURN;
    END IF;

    stamp := clock_timestamp();
    UPDATE fv.device SET revoked_at=stamp
        WHERE store_id=branch AND id=target AND revoked_at IS NULL;
    UPDATE fv.api_session SET revoked_at=stamp WHERE store_id=branch
        AND actor_id=target AND kind='device' AND revoked_at IS NULL;

    -- Use the fitting's own protocol so the normal display reset still runs.
    SELECT api_version INTO protocol FROM fv.fitting
        WHERE store_id=branch AND device_id=target AND ended_at IS NULL FOR UPDATE;
    IF FOUND THEN
        PERFORM set_config('fv.fitting_api',protocol::text,true);
        UPDATE fv.fitting SET ended_at=stamp
            WHERE store_id=branch AND device_id=target AND ended_at IS NULL;
        PERFORM set_config('fv.fitting_api',coalesce(previous_protocol,''),true);
    END IF;

    -- Even an already finished visit can have an outstanding reservation.
    UPDATE fv.handoff h SET cancelled_at=stamp
        FROM fv.shortlist s JOIN fv.fitting f
          ON (f.store_id,f.id)=(s.store_id,s.fitting_id)
        WHERE f.store_id=branch AND f.device_id=target
          AND (h.store_id,h.shortlist_id)=(s.store_id,s.id)
          AND h.cancelled_at IS NULL AND h.shopper_id IS NULL;
END $$;
REVOKE ALL ON FUNCTION list_devices(), revoke_device(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION list_devices(), revoke_device(uuid,uuid) TO fv_backend;
COMMIT;
