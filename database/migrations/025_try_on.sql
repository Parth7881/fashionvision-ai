BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path=fv,pg_catalog;

-- One provider account per installation. Only an owner can replenish it.
CREATE TABLE render_pool (
 singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
 enabled boolean NOT NULL DEFAULT false, remaining integer NOT NULL CHECK(remaining>=0),
 until_at timestamptz NOT NULL CHECK(isfinite(until_at))
);
CREATE FUNCTION reserve_pool() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 IF current_setting('fv.paired',true)='yes' THEN
   UPDATE fv.render_pool SET remaining=remaining-1
   WHERE enabled AND remaining>0 AND until_at>clock_timestamp();
   IF NOT FOUND THEN RAISE insufficient_privilege; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER preview_pool AFTER INSERT ON preview_attempt
 FOR EACH ROW EXECUTE FUNCTION reserve_pool();
CREATE FUNCTION render_enabled() RETURNS boolean LANGUAGE sql SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
 SELECT EXISTS(SELECT FROM fv.render_pool WHERE enabled AND until_at>clock_timestamp())
$$;

-- The publishing role is separate from the API. An edition's reviewed pixels
-- cannot silently change under an existing approval.
CREATE TABLE try_asset (
 store_id uuid NOT NULL,variant_id uuid NOT NULL,revision integer NOT NULL,
 colour text NOT NULL,digest bytea NOT NULL CHECK(octet_length(digest)=32),
 sealed bytea NOT NULL CHECK(octet_length(sealed) BETWEEN 29 AND 7000028),
 evidence uuid NOT NULL, valid_until timestamptz NOT NULL CHECK(isfinite(valid_until)),
 withdrawn_at timestamptz,
 PRIMARY KEY(store_id,variant_id,revision),
 FOREIGN KEY(store_id,variant_id,revision) REFERENCES edition
);
CREATE TABLE try_reviewer (
 store_id uuid NOT NULL, account_id uuid NOT NULL,
 PRIMARY KEY(store_id,account_id), FOREIGN KEY(store_id,account_id) REFERENCES membership
);
CREATE FUNCTION try_reviewer_here() RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
 SELECT fv.staff_role() IN ('owner','catalogue_editor') AND EXISTS (
 SELECT FROM fv.try_reviewer WHERE store_id=fv.store_id() AND account_id=fv.actor_id())
$$;
-- Volatile ciphertext only. Crash/recovery invalidates every visit. No media
-- in the durable job/ledger, visit history, URLs or persistent browser state.
CREATE UNLOGGED TABLE try_visit (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),store_id uuid NOT NULL DEFAULT fv.store_id(),
 device_id uuid NOT NULL DEFAULT fv.actor_id(),fitting_id uuid NOT NULL,
 revision int NOT NULL,display_version int NOT NULL CHECK(display_version>0),
 shared boolean NOT NULL,look_id uuid,code bytea UNIQUE CHECK(octet_length(code)=32),
 viewer bytea UNIQUE CHECK(octet_length(viewer)=32), match_code text,
 expires timestamptz NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 stage text NOT NULL DEFAULT 'issued' CHECK(stage IN ('issued','matched','connected','intake','approved','rendering','review','ready','rejected')),
 variant_id uuid,edition int,asset_digest bytea, consent_at timestamptz,
 person bytea CHECK(octet_length(person)<=7000028), rendered bytea CHECK(octet_length(rendered)<=4500028),
 person_digest bytea,output_digest bytea,input_reviewer uuid,output_reviewer uuid,
 UNIQUE(store_id,fitting_id), FOREIGN KEY(store_id,fitting_id) REFERENCES fitting ON DELETE CASCADE,
 CHECK(stage NOT IN ('approved','rendering','review','ready') OR
        (person IS NOT NULL AND input_reviewer IS NOT NULL AND consent_at IS NOT NULL)),
 CHECK(stage<>'ready' OR (output_reviewer IS NOT NULL AND rendered IS NOT NULL))
);
CREATE INDEX try_expiry ON try_visit(store_id,expires);
ALTER TABLE try_visit ENABLE ROW LEVEL SECURITY;
ALTER TABLE try_asset ENABLE ROW LEVEL SECURITY;
CREATE POLICY visit_access ON try_visit TO fv_backend USING
 (store_id=fv.store_id() AND ((device_id=fv.actor_id() AND fv.active_device() AND fv.fitting_api()=2)
 OR fv.try_reviewer_here()));
CREATE POLICY asset_access ON try_asset FOR SELECT TO fv_backend USING
 (store_id=fv.store_id() AND (fv.active_device() OR fv.try_reviewer_here()));
GRANT SELECT,INSERT,DELETE,UPDATE ON try_visit TO fv_backend;
GRANT SELECT ON try_asset TO fv_backend;

CREATE FUNCTION try_lookup(p_hash bytea,p_claim boolean)
 RETURNS TABLE(sid uuid,did uuid,visit uuid) LANGUAGE sql SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
 SELECT store_id,device_id,id FROM fv.try_visit
 WHERE (CASE WHEN p_claim THEN code ELSE viewer END)=p_hash AND expires>clock_timestamp()
$$;
GRANT EXECUTE ON FUNCTION try_lookup(bytea,boolean),try_reviewer_here(),render_enabled() TO fv_backend;
-- Only the viewer-scoped service transaction may drive private jobs.
CREATE POLICY paired_job ON preview_job TO fv_backend USING (
 current_setting('fv.paired',true)='yes' AND fv.active_device() AND fv.fitting_api()=2
 AND store_id=fv.store_id() AND device_id=fv.actor_id()
 AND EXISTS(SELECT FROM fv.try_visit t WHERE t.id=preview_job.request_key
 AND (t.store_id,t.fitting_id,t.revision,t.display_version,t.look_id)=
 (preview_job.store_id,preview_job.fitting_id,preview_job.revision,preview_job.display_version,preview_job.look_id)
 AND t.expires>statement_timestamp())
);
CREATE FUNCTION forget_try_visit() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 DELETE FROM fv.try_visit WHERE store_id=OLD.store_id AND fitting_id=OLD.id;
 RETURN NEW;
END $$;
CREATE TRIGGER forget_pair AFTER UPDATE OF revision,ended_at,display_version,show_on_device
 ON fitting FOR EACH ROW WHEN (OLD.api_version=2 AND
 (NEW.ended_at IS NOT NULL OR NEW.revision<>OLD.revision OR NEW.display_version<>OLD.display_version
 OR NEW.show_on_device<>OLD.show_on_device)) EXECUTE FUNCTION forget_try_visit();
CREATE FUNCTION drop_try_links() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 UPDATE fv.preview_job SET state='cancelled',binding=NULL,external_id=NULL,ticket=NULL,
 dispatch_until=NULL,fence=fence+1 WHERE store_id=OLD.store_id AND device_id=OLD.device_id
 AND request_key=OLD.id;
 RETURN OLD;
END $$;
CREATE TRIGGER unlink_visit AFTER DELETE ON try_visit FOR EACH ROW EXECUTE FUNCTION drop_try_links();
CREATE FUNCTION mark_reviewed() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 UPDATE fv.preview_job SET state=CASE WHEN NEW.stage='ready' THEN 'ready' ELSE 'blocked' END,
   binding=CASE WHEN NEW.stage='ready' THEN binding ELSE NULL END
   WHERE request_key=NEW.id AND store_id=NEW.store_id AND device_id=NEW.device_id
   AND state='poll' AND deadline>clock_timestamp();
 IF NEW.stage='ready' AND NOT FOUND THEN RAISE insufficient_privilege; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER review_outcome AFTER UPDATE OF stage ON try_visit
 FOR EACH ROW WHEN (OLD.stage='review' AND NEW.stage IN ('ready','rejected'))
 EXECUTE FUNCTION mark_reviewed();
CREATE FUNCTION expire_try_visits() RETURNS integer LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
DECLARE branch uuid; n int;
BEGIN
 SELECT store_id INTO branch FROM fv.expiry_assignment a JOIN pg_roles r ON r.oid=a.login_oid
 WHERE r.rolname=SESSION_USER AND r.rolcanlogin;
 IF branch IS NULL THEN RAISE insufficient_privilege; END IF;
 DELETE FROM fv.try_visit WHERE id IN (SELECT id FROM fv.try_visit WHERE store_id=branch
  AND expires<=statement_timestamp() ORDER BY expires LIMIT 100 FOR UPDATE SKIP LOCKED);
 GET DIAGNOSTICS n=ROW_COUNT;
 RETURN n;
END $$;
GRANT EXECUTE ON FUNCTION expire_try_visits() TO fv_expiry;
-- Evidence survives removal of the visit. Never infer upstream erasure
-- from a timeout, an HTTP error or the passage of time.
ALTER TABLE preview_attempt ADD COLUMN removal_proof bytea CHECK(octet_length(removal_proof)=32),
 ADD COLUMN removed_at timestamptz, ADD COLUMN decision text CHECK(decision IN ('approved','rejected')),
 ADD COLUMN decided_at timestamptz,
 ADD CHECK ((removal_proof IS NULL)=(removed_at IS NULL));
CREATE FUNCTION preview_outcome() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 UPDATE fv.preview_attempt SET decision=CASE WHEN NEW.state='ready' THEN 'approved' ELSE 'rejected' END,
   decided_at=clock_timestamp() WHERE ticket=NEW.ticket AND decision IS NULL;
 RETURN NEW;
END $$;
CREATE TRIGGER record_outcome AFTER UPDATE OF state ON preview_job FOR EACH ROW
 WHEN (NEW.ticket IS NOT NULL AND NEW.state IN ('ready','blocked'))
 EXECUTE FUNCTION preview_outcome();
CREATE VIEW try_health AS SELECT
 (SELECT count(*) FROM try_visit WHERE expires<=clock_timestamp()) AS overdue,
 (SELECT count(*) FROM try_visit WHERE stage IN ('review','intake')) AS waiting,
 (SELECT count(*) FROM preview_attempt WHERE settled_at IS NULL
    AND reserved_at<clock_timestamp()-interval '1 day') AS unsettled,
 (SELECT count(*) FROM preview_attempt WHERE removed_at IS NULL
    AND settlement IS DISTINCT FROM 'no_charge'
    AND reserved_at<clock_timestamp()-interval '65 minutes') AS unverified_removal,
 (SELECT count(*) FROM preview_attempt WHERE decision='approved'
    AND reserved_at>clock_timestamp()-interval '1 day') AS approved,
 (SELECT count(*) FROM preview_attempt WHERE decision='rejected'
    AND reserved_at>clock_timestamp()-interval '1 day') AS rejected,
 (SELECT percentile_cont(0.95) WITHIN GROUP (ORDER BY extract(epoch FROM decided_at-reserved_at))
   FROM preview_attempt WHERE reserved_at>clock_timestamp()-interval '1 day') AS decision_p95_seconds,
 (SELECT remaining FROM render_pool WHERE until_at>clock_timestamp() AND enabled) AS remaining;
COMMIT;
