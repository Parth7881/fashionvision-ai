BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;
-- Short-lived, per-display jobs. No images, signed URLs or provider credentials.
CREATE TABLE preview_job (
 store_id uuid NOT NULL DEFAULT fv.store_id(),
 device_id uuid NOT NULL DEFAULT fv.actor_id(),
 fitting_id uuid NOT NULL,
 revision int NOT NULL CHECK (revision>0),
 display_version int NOT NULL CHECK (display_version>0),
 look_id uuid NOT NULL,
 request_key uuid NOT NULL,
 binding bytea CHECK (octet_length(binding)=32),
 state text NOT NULL CHECK (state IN ('queued','unknown','poll','ready','blocked','cancelled')),
 external_id text CHECK (length(external_id) BETWEEN 1 AND 128),
 fence bigint NOT NULL DEFAULT 0,
 due timestamptz NOT NULL DEFAULT clock_timestamp(),
 deadline timestamptz NOT NULL DEFAULT clock_timestamp()+interval '60 seconds',
 PRIMARY KEY(store_id,fitting_id,revision,display_version,look_id),
 UNIQUE(store_id,device_id,request_key),
 FOREIGN KEY(store_id,fitting_id) REFERENCES fitting ON DELETE CASCADE,
 FOREIGN KEY(store_id,device_id) REFERENCES device,
 CHECK (state IN ('blocked','cancelled') OR binding IS NOT NULL),
 CHECK (state NOT IN ('poll','ready') OR external_id IS NOT NULL)
);
ALTER TABLE preview_job ENABLE ROW LEVEL SECURITY;
CREATE POLICY preview_owner ON preview_job TO fv_backend USING (
 (SELECT fv.fitting_api())=2 AND store_id=(SELECT fv.store_id())
 AND device_id=(SELECT fv.actor_id()) AND (SELECT fv.active_device())
 AND EXISTS (SELECT FROM fv.fitting f WHERE (f.store_id,f.id,f.revision,f.display_version)
 = (preview_job.store_id,preview_job.fitting_id,preview_job.revision,preview_job.display_version)
 AND f.show_on_device)
);
GRANT SELECT, INSERT, UPDATE(state,binding,external_id,fence,due) ON preview_job TO fv_backend;
CREATE FUNCTION clear_preview_jobs() RETURNS trigger LANGUAGE plpgsql
SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 DELETE FROM fv.preview_job WHERE store_id=OLD.store_id AND fitting_id=OLD.id;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION clear_preview_jobs() FROM PUBLIC;
CREATE TRIGGER clear_preview AFTER UPDATE OF revision,ended_at,display_version,show_on_device
 ON fitting FOR EACH ROW WHEN (OLD.api_version=2 AND
 (NEW.ended_at IS NOT NULL OR NEW.revision<>OLD.revision OR
 NEW.display_version<>OLD.display_version OR NOT NEW.show_on_device))
 EXECUTE FUNCTION clear_preview_jobs();
COMMIT;
