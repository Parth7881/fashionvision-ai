BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- Set transaction-locally by the v2 router only. Existing sessions default to v1.
CREATE FUNCTION fitting_api() RETURNS smallint LANGUAGE sql STABLE AS $$
    SELECT coalesce(nullif(current_setting('fv.fitting_api', true), ''), '1')::smallint
$$;
GRANT EXECUTE ON FUNCTION fitting_api() TO fv_backend;
ALTER TABLE fitting
    ADD COLUMN api_version smallint NOT NULL DEFAULT 1 CHECK (api_version IN (1,2)),
    ADD COLUMN display_version integer NOT NULL DEFAULT 0 CHECK (display_version >= 0),
    ADD COLUMN show_on_device boolean NOT NULL DEFAULT false,
    ADD COLUMN last_activity_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    ADD CONSTRAINT explicit_display CHECK (NOT show_on_device OR display_version > 0);
ALTER TABLE fitting ALTER COLUMN api_version SET DEFAULT fv.fitting_api();
ALTER TABLE fitting_request ADD COLUMN api_version smallint NOT NULL DEFAULT 1;
ALTER TABLE fitting_request ALTER COLUMN api_version SET DEFAULT fv.fitting_api();

-- Add a restriction to the existing store, device and ownership checks.
-- A v1 request must never see a v2 shortlist through its parent or request receipt.
CREATE POLICY same_protocol ON fitting AS RESTRICTIVE TO fv_backend
    USING (api_version = (SELECT fv.fitting_api()));
CREATE POLICY same_protocol ON fitting_request AS RESTRICTIVE TO fv_backend
    USING (api_version = (SELECT fv.fitting_api()));
GRANT UPDATE(show_on_device, display_version, last_activity_at) ON fitting TO fv_backend;

-- Existing definer routines can update ended_at and revision outside row policies.
-- Enforce the version here too. Permission belongs to one revision only.
CREATE FUNCTION reset_fitting_display() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF OLD.api_version <> fv.fitting_api() THEN
        RAISE EXCEPTION 'fitting_unavailable';
    END IF;
    NEW.display_version := 0;
    NEW.show_on_device := false;
    IF NEW.revision <> OLD.revision THEN
        NEW.last_activity_at := clock_timestamp();
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER fitting_display_reset BEFORE UPDATE OF revision, ended_at ON fitting
    FOR EACH ROW EXECUTE FUNCTION reset_fitting_display();

-- The legacy issue routine is a definer too. A private v2 list must never
-- enter the old, reservation-only handoff flow, even on a direct SQL call.
CREATE FUNCTION legacy_handoff_only() RETURNS trigger LANGUAGE plpgsql
SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF NOT EXISTS (
        SELECT FROM fv.shortlist s JOIN fv.fitting f
        ON (s.store_id,s.fitting_id)=(f.store_id,f.id)
        WHERE (s.store_id,s.id)=(NEW.store_id,NEW.shortlist_id) AND f.api_version=1
    ) THEN RAISE EXCEPTION 'handoff_unavailable'; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER legacy_issue BEFORE INSERT ON handoff
    FOR EACH ROW EXECUTE FUNCTION legacy_handoff_only();

-- Receipts retain no request bodies, measurements, products or presentation.
CREATE TABLE fitting_command (
    store_id uuid NOT NULL DEFAULT fv.store_id(),
    device_id uuid NOT NULL DEFAULT fv.actor_id(),
    fitting_id uuid NOT NULL,
    operation text NOT NULL CHECK (operation IN ('revise','display','activity','rank','finish')),
    request_key uuid NOT NULL,
    fingerprint bytea NOT NULL CHECK (octet_length(fingerprint)=32),
    revision integer NOT NULL CHECK (revision>0),
    display_version integer NOT NULL CHECK (display_version>=0),
    PRIMARY KEY (store_id,device_id,operation,request_key),
    FOREIGN KEY (store_id,device_id) REFERENCES device,
    FOREIGN KEY (store_id,fitting_id) REFERENCES fitting
);
ALTER TABLE fitting_command ENABLE ROW LEVEL SECURITY;
CREATE POLICY owned_command ON fitting_command TO fv_backend
    USING ((SELECT fv.fitting_api())=2 AND store_id=(SELECT fv.store_id())
           AND device_id=(SELECT fv.actor_id()) AND (SELECT fv.active_device())
           AND EXISTS (SELECT FROM fv.fitting_request r WHERE
                (r.store_id,r.fitting_id)=(fitting_command.store_id,fitting_command.fitting_id)));
GRANT SELECT, INSERT ON fitting_command TO fv_backend;
COMMIT;
