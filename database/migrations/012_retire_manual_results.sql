BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- Only a retired rank receipt can lose its digest. Keep the unique request
-- key so a late retry cannot become a new command for the next visitor.
ALTER TABLE fitting_command ALTER COLUMN fingerprint DROP NOT NULL,
    ADD CONSTRAINT missing_only_for_rank CHECK (fingerprint IS NOT NULL OR operation = 'rank');
CREATE POLICY require_new_fingerprint ON fitting_command AS RESTRICTIVE
    FOR INSERT TO fv_backend WITH CHECK (fingerprint IS NOT NULL);
CREATE INDEX live_rank_receipts ON fitting_command(store_id, fitting_id, revision)
    WHERE operation = 'rank' AND fingerprint IS NOT NULL;

-- The v2 manual protocol has no saved-list or handoff path. Remove the
-- snapshot and its normalized copies in dependency order. Leave v1 alone.
CREATE FUNCTION discard_manual_results() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    result_id uuid;
BEGIN
    FOR result_id IN SELECT id FROM fv.shortlist
        WHERE store_id = OLD.store_id AND fitting_id = OLD.id
          AND (NEW.ended_at IS NOT NULL OR revision < NEW.revision)
    LOOP
        DELETE FROM fv.look_item i USING fv.outfit o
        WHERE (i.store_id,i.outfit_id) = (o.store_id,o.id)
          AND o.store_id = OLD.store_id AND o.shortlist_id = result_id;
        DELETE FROM fv.outfit WHERE store_id = OLD.store_id AND shortlist_id = result_id;
        DELETE FROM fv.shortlist WHERE store_id = OLD.store_id AND id = result_id;
    END LOOP;

    UPDATE fv.fitting_command SET fingerprint = NULL
    WHERE store_id = OLD.store_id AND fitting_id = OLD.id
      AND operation = 'rank' AND fingerprint IS NOT NULL
      AND (NEW.ended_at IS NOT NULL OR revision < NEW.revision);
    RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION discard_manual_results() FROM PUBLIC, fv_backend;
CREATE TRIGGER fitting_discard_manual_results
AFTER UPDATE OF revision, ended_at ON fitting
FOR EACH ROW WHEN (
    OLD.api_version = 2 AND OLD.ended_at IS NULL
    AND (NEW.revision > OLD.revision OR NEW.ended_at IS NOT NULL)
)
EXECUTE FUNCTION discard_manual_results();
COMMIT;
