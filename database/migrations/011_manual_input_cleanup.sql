BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- Lifecycle routines already own the transition. Do not grant DELETE to
-- the service or expose a caller-supplied store, fitting or revision.
CREATE FUNCTION discard_manual_inputs() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    DELETE FROM fv.observation
    WHERE store_id = OLD.store_id AND fitting_id = OLD.id
      AND source IN ('manual', 'label')
      AND (NEW.ended_at IS NOT NULL OR revision < NEW.revision);
    RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION discard_manual_inputs() FROM PUBLIC, fv_backend;

CREATE TRIGGER fitting_discard_manual_inputs
AFTER UPDATE OF revision, ended_at ON fitting
FOR EACH ROW WHEN (
    OLD.api_version = 2 AND OLD.ended_at IS NULL
    AND (NEW.revision > OLD.revision OR NEW.ended_at IS NOT NULL)
)
EXECUTE FUNCTION discard_manual_inputs();

-- One maintenance transaction per store, including devices that never return.
-- The caller must be the owner. No phone access or automatic scheduling.
CREATE FUNCTION expire_manual_fittings(branch uuid) RETURNS integer
LANGUAGE plpgsql SECURITY INVOKER STRICT
SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    cutoff timestamptz := clock_timestamp();
    previous_protocol text := current_setting('fv.fitting_api', true);
    visit record;
    closed integer := 0;
BEGIN
    PERFORM set_config('fv.fitting_api', '2', true);
    FOR visit IN
        SELECT id, device_id FROM fv.fitting
        WHERE store_id = branch AND api_version = 2 AND ended_at IS NULL
          AND (last_activity_at <= cutoff - interval '2 minutes'
               OR started_at <= cutoff - interval '15 minutes')
        ORDER BY least(last_activity_at + interval '2 minutes',
                       started_at + interval '15 minutes'), id
        LIMIT 100 FOR UPDATE SKIP LOCKED
    LOOP
        -- Match API and revocation serialization. Never wait on a device
        -- while holding its fitting row. A later batch can retry busy visits.
        IF pg_try_advisory_xact_lock(hashtextextended(visit.device_id::text, 0)) THEN
            UPDATE fv.fitting SET ended_at = cutoff
            WHERE store_id = branch AND id = visit.id;
            closed := closed + 1;
        END IF;
    END LOOP;
    PERFORM set_config('fv.fitting_api', coalesce(previous_protocol, ''), true);
    RETURN closed;
END $$;
REVOKE ALL ON FUNCTION expire_manual_fittings(uuid) FROM PUBLIC, fv_backend;

COMMIT;
