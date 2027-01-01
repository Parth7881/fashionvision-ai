-- Upgrade while dispatch is paused. No legacy grant survives the cutover.
BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path=fv,pg_catalog;

UPDATE render_pool SET enabled=false;
DELETE FROM try_visit;
CREATE TABLE try_release (
 approval uuid PRIMARY KEY, store_id uuid NOT NULL REFERENCES store,
 build bytea NOT NULL CHECK(octet_length(build)=32),
 proof bytea UNIQUE NOT NULL CHECK(octet_length(proof)=32),
 opened_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 until_at timestamptz NOT NULL CHECK(isfinite(until_at) AND until_at>opened_at),
 stopped_at timestamptz
);
CREATE UNIQUE INDEX try_branch ON try_release(store_id) WHERE stopped_at IS NULL;
CREATE TABLE try_tick (
 store_id uuid PRIMARY KEY REFERENCES store,
 last_ok timestamptz NOT NULL
);
REVOKE ALL ON try_release,try_tick FROM PUBLIC,fv_backend;

-- The heartbeat is committed with the sweep. A failed sweep cannot renew it.
ALTER FUNCTION expire_try_visits() RENAME TO sweep_try_visits;
REVOKE EXECUTE ON FUNCTION sweep_try_visits() FROM fv_expiry;
CREATE FUNCTION expire_try_visits() RETURNS integer LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
DECLARE affected integer;
BEGIN
 affected:=fv.sweep_try_visits();
 INSERT INTO fv.try_tick(store_id,last_ok)
 SELECT store_id,clock_timestamp() FROM fv.expiry_assignment a JOIN pg_roles r ON r.oid=a.login_oid
 WHERE r.rolname=SESSION_USER AND r.rolcanlogin
 ON CONFLICT(store_id) DO UPDATE SET last_ok=excluded.last_ok;
 IF NOT FOUND THEN RAISE insufficient_privilege; END IF;
 RETURN affected;
END $$;
GRANT EXECUTE ON FUNCTION expire_try_visits() TO fv_expiry;

CREATE OR REPLACE FUNCTION render_enabled() RETURNS boolean LANGUAGE sql SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
 SELECT EXISTS(SELECT FROM fv.render_pool p, fv.try_release r JOIN fv.try_tick t USING(store_id)
  WHERE r.store_id=fv.store_id() AND encode(r.build,'hex')=current_setting('fv.preview_build',true)
    AND r.stopped_at IS NULL AND r.until_at>clock_timestamp() AND p.enabled
    AND p.until_at>clock_timestamp() AND t.last_ok>clock_timestamp()-interval '90 seconds')
$$;

-- Serialize new visits with a stop. A visit cannot be inserted after its drain.
CREATE FUNCTION fence_pairing() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 PERFORM FROM fv.try_release WHERE store_id=NEW.store_id AND stopped_at IS NULL FOR SHARE;
 IF NOT FOUND OR NOT fv.render_enabled() THEN RAISE insufficient_privilege; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER fence_pairing BEFORE INSERT ON try_visit
 FOR EACH ROW EXECUTE FUNCTION fence_pairing();

-- A lease may have waited for another device. Recheck before debiting.
CREATE OR REPLACE FUNCTION reserve_pool() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 IF current_setting('fv.paired',true)='yes' THEN
   PERFORM FROM fv.try_release WHERE store_id=fv.store_id() AND stopped_at IS NULL FOR SHARE;
   IF NOT FOUND THEN RAISE insufficient_privilege; END IF;
   UPDATE fv.render_pool SET remaining=remaining-1
   WHERE enabled AND remaining>0 AND until_at>clock_timestamp();
   IF NOT FOUND OR NOT fv.render_enabled() THEN RAISE insufficient_privilege; END IF;
 END IF;
 RETURN NEW;
END $$;
COMMIT;
