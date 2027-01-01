BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path=fv,pg_catalog;

-- Only the functions below can access the temporary grant. No raw QR or cookie.
CREATE TABLE guest_pass (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), store_id uuid NOT NULL, device_id uuid NOT NULL,
 fitting_id uuid NOT NULL, rev integer NOT NULL, display integer NOT NULL, list_id uuid NOT NULL,
 issue_key uuid NOT NULL, token_hash bytea UNIQUE NOT NULL CHECK(octet_length(token_hash)=32),
 state text NOT NULL DEFAULT 'issued' CHECK(state IN ('issued','pending','approved','closed')),
 deadline timestamptz NOT NULL, binding bytea UNIQUE, reservation uuid UNIQUE, challenge text,
 decided_at timestamptz, decision_key uuid, decision text,
 FOREIGN KEY(store_id,fitting_id) REFERENCES fitting, FOREIGN KEY(store_id,device_id) REFERENCES device,
 UNIQUE(device_id,issue_key), UNIQUE(device_id,decision_key)
);
CREATE UNIQUE INDEX guest_live ON guest_pass(store_id,fitting_id) WHERE state<>'closed';
CREATE INDEX guest_due ON guest_pass(store_id,deadline);
CREATE INDEX guest_device ON guest_pass(device_id) WHERE state<>'closed';

-- Device requests already hold the installation advisory lock. Serialize with
-- the existing revision, finish and expiry writers using the fitting row too.
CREATE FUNCTION guest_active(fid uuid, expected integer, shown integer) RETURNS fv.fitting
LANGUAGE plpgsql SET search_path=pg_catalog,pg_temp AS $$
DECLARE f fv.fitting;
BEGIN
 SELECT * INTO f FROM fv.fitting WHERE (store_id,device_id,id)=(fv.store_id(),fv.actor_id(),fid)
 AND api_version=2 AND ended_at IS NULL FOR UPDATE;
 IF NOT FOUND OR NOT fv.active_device() OR fv.fitting_api()<>2 OR f.revision<>expected
 OR f.display_version<>shown OR shown<1 OR least(f.started_at+interval '15 minutes',
 f.last_activity_at+interval '2 minutes')<=clock_timestamp() THEN RAISE EXCEPTION 'handoff_unavailable'; END IF;
 RETURN f;
END $$;

CREATE FUNCTION guest_issue(fid uuid,expected integer,shown integer,k uuid,th bytea)
RETURNS TABLE(pass_id uuid,expires timestamptz) LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE f fv.fitting; p fv.guest_pass; sid uuid; t timestamptz;
BEGIN
 f:=fv.guest_active(fid,expected,shown);
 SELECT id INTO sid FROM fv.shortlist WHERE store_id=f.store_id AND fitting_id=f.id
 AND revision=f.revision AND jsonb_array_length(presentation->'looks') BETWEEN 1 AND 10;
 IF NOT FOUND OR NOT fv.stock_clear() THEN RAISE EXCEPTION 'handoff_unavailable'; END IF;
 SELECT * INTO p FROM fv.guest_pass WHERE device_id=f.device_id AND issue_key=k FOR UPDATE;
 IF FOUND THEN
   IF (p.list_id,p.display,p.token_hash) IS DISTINCT FROM (sid,shown,th)
   OR p.state<>'issued' OR p.deadline<=clock_timestamp() THEN RAISE EXCEPTION 'handoff_unavailable'; END IF;
 ELSE
   t:=clock_timestamp();
   UPDATE fv.guest_pass SET state='closed',binding=NULL,challenge=NULL
   WHERE store_id=f.store_id AND fitting_id=fid AND state<>'closed' AND (state='issued' OR deadline<=t);
   IF EXISTS(SELECT FROM fv.guest_pass WHERE store_id=f.store_id AND fitting_id=fid AND state<>'closed')
    OR (SELECT count(*) FROM fv.guest_pass WHERE store_id=f.store_id AND fitting_id=fid)>=20
    THEN RAISE EXCEPTION 'handoff_unavailable'; END IF;
   INSERT INTO fv.guest_pass(store_id,device_id,fitting_id,rev,display,list_id,issue_key,token_hash,deadline)
   VALUES(f.store_id,f.device_id,fid,expected,shown,sid,k,th,t+interval '60 seconds') RETURNING * INTO p;
 END IF;
 RETURN QUERY SELECT p.id,p.deadline;
END $$;

CREATE FUNCTION guest_reserve(th bytea,bh bytea,code text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE p fv.guest_pass; f fv.fitting; t timestamptz;
BEGIN
 SELECT * INTO p FROM fv.guest_pass WHERE token_hash=th;
 IF NOT FOUND THEN RAISE EXCEPTION 'handoff_unavailable'; END IF;
 SELECT * INTO f FROM fv.fitting WHERE (store_id,id)=(p.store_id,p.fitting_id) FOR SHARE;
 SELECT * INTO p FROM fv.guest_pass WHERE token_hash=th FOR UPDATE;
 t:=clock_timestamp();
 IF NOT FOUND OR p.deadline<=t OR p.rev<>f.revision OR NOT EXISTS (
 SELECT FROM fv.device d WHERE d.id=p.device_id AND d.revoked_at IS NULL AND d.expires_at>t)
 THEN RAISE EXCEPTION 'handoff_unavailable'; END IF;
 IF p.state='issued' AND f.ended_at IS NULL AND f.display_version=p.display AND
 least(f.started_at+interval '15 minutes',f.last_activity_at+interval '2 minutes')>t THEN
   UPDATE fv.guest_pass SET state='pending',binding=bh,reservation=gen_random_uuid(),
    challenge=code,deadline=t+interval '10 minutes' WHERE id=p.id RETURNING * INTO p;
 ELSIF p.state NOT IN ('pending','approved') OR p.binding IS DISTINCT FROM bh THEN
   RAISE EXCEPTION 'handoff_unavailable';
 END IF;
 RETURN p.reservation;
END $$;

CREATE FUNCTION guest_device_status(fid uuid, expected integer, shown integer, pid uuid,
 rid uuid DEFAULT NULL, choice text DEFAULT NULL, k uuid DEFAULT NULL)
RETURNS TABLE(stage text,reservation_id uuid,match_code text,expires timestamptz)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE f fv.fitting; p fv.guest_pass;
BEGIN
 f:=fv.guest_active(fid,expected,shown);
 SELECT * INTO p FROM fv.guest_pass WHERE id=pid AND (store_id,device_id,fitting_id,rev,display)=
 (f.store_id,f.device_id,fid,expected,shown) FOR UPDATE;
 IF NOT FOUND OR p.deadline<=clock_timestamp() THEN RAISE EXCEPTION 'handoff_unavailable'; END IF;
 IF choice IS NOT NULL THEN
   IF rid IS NULL OR k IS NULL OR p.reservation IS DISTINCT FROM rid OR choice NOT IN ('approve','reject')
   THEN RAISE EXCEPTION 'handoff_unavailable'; END IF;
   IF p.decision_key=k THEN
     IF p.decision<>choice THEN RAISE EXCEPTION 'handoff_unavailable'; END IF;
   ELSIF p.state='pending' OR (p.state='approved' AND choice='reject') THEN
     UPDATE fv.guest_pass SET state=CASE WHEN choice='approve' THEN 'approved' ELSE 'closed' END,
      decided_at=clock_timestamp(),decision_key=k,decision=choice,challenge=NULL,
      binding=CASE WHEN choice='approve' THEN binding END WHERE id=pid RETURNING * INTO p;
   ELSE RAISE EXCEPTION 'handoff_unavailable'; END IF;
 END IF;
 RETURN QUERY SELECT p.state,p.reservation,p.challenge,p.deadline;
END $$;

CREATE FUNCTION guest_status(bh bytea)
RETURNS TABLE(stage text,reservation_id uuid,match_code text,expires timestamptz)
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
 SELECT p.state,p.reservation,p.challenge,p.deadline FROM fv.guest_pass p
 JOIN fv.fitting f ON (f.store_id,f.id,f.revision)=(p.store_id,p.fitting_id,p.rev)
 JOIN fv.device d ON d.id=p.device_id WHERE p.binding=bh AND p.deadline>clock_timestamp()
 AND d.revoked_at IS NULL AND d.expires_at>clock_timestamp()
 AND (p.state='approved' OR (p.state='pending' AND f.ended_at IS NULL AND
 least(f.started_at+interval '15 minutes',f.last_activity_at+interval '2 minutes')>clock_timestamp()))
$$;

CREATE FUNCTION guest_visit(bh bytea,rid uuid)
RETURNS TABLE(presentation jsonb,stock_revision bigint,available uuid[],confirmed text[],
 pairing_changed boolean,expires timestamptz) LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
 SELECT l.presentation,s.stock_revision,
 ARRAY(SELECT i.variant_id FROM fv.outfit o JOIN fv.look_item i ON (i.store_id,i.outfit_id)=(o.store_id,o.id)
 JOIN fv.edition e ON (e.store_id,e.variant_id,e.revision)=(i.store_id,i.variant_id,i.edition_revision)
 WHERE o.store_id=p.store_id AND o.shortlist_id=p.list_id AND e.published_at IS NOT NULL AND e.retired_at IS NULL
 AND fv.shows_product(l.presentation->'looks'->(o.rank-1)->'items',e)
 AND EXISTS(SELECT FROM fv.piece pc WHERE (pc.store_id,pc.variant_id)=(i.store_id,i.variant_id) AND pc.sale_id IS NULL)),
 ARRAY(SELECT item_key FROM fv.confirmed_item ci WHERE (ci.store_id,ci.shortlist_id)=(p.store_id,p.list_id)),
 l.pairing_epoch<>coalesce((SELECT max(pr.version) FROM fv.pairing_review pr
 WHERE (pr.store_id,pr.collection,pr.category)=(f.store_id,f.collection,f.category)),0),p.deadline
 FROM fv.guest_pass p JOIN fv.store s ON s.id=p.store_id
 JOIN fv.fitting f ON (f.store_id,f.id,f.revision)=(p.store_id,p.fitting_id,p.rev)
 JOIN fv.shortlist l ON (l.store_id,l.fitting_id,l.revision,l.id)=(p.store_id,p.fitting_id,p.rev,p.list_id)
 JOIN fv.device d ON d.id=p.device_id
 WHERE p.binding=bh AND p.reservation=rid AND p.state='approved' AND p.deadline>clock_timestamp()
 AND d.revoked_at IS NULL AND d.expires_at>clock_timestamp()
 AND NOT EXISTS (SELECT FROM fv.stock_quarantine q WHERE q.store_id=p.store_id)
$$;
GRANT EXECUTE ON FUNCTION guest_issue(uuid,integer,integer,uuid,bytea),guest_reserve(bytea,bytea,text),
 guest_device_status(uuid,integer,integer,uuid,uuid,text,uuid),guest_status(bytea),guest_visit(bytea,uuid) TO fv_backend;

CREATE FUNCTION end_guest() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 UPDATE fv.guest_pass SET state='closed',binding=NULL,challenge=NULL
 WHERE store_id=OLD.store_id AND fitting_id=OLD.id AND state<>'closed'
 AND (NEW.revision<>OLD.revision OR NEW.ended_at IS NULL OR state<>'approved' OR deadline<=clock_timestamp());
 RETURN NULL;
END $$;
CREATE TRIGGER expire_guest_on_change AFTER UPDATE OF revision,display_version,ended_at ON fitting
 FOR EACH ROW WHEN (OLD.api_version=2 AND (NEW.ended_at IS DISTINCT FROM OLD.ended_at
 OR NEW.revision<>OLD.revision OR NEW.display_version<>OLD.display_version)) EXECUTE FUNCTION end_guest();
CREATE FUNCTION revoke_guest_device() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 UPDATE fv.guest_pass SET state='closed',binding=NULL,challenge=NULL
 WHERE device_id=NEW.id AND state<>'closed';
 RETURN NULL;
END $$;
CREATE TRIGGER revoke_guest AFTER UPDATE OF revoked_at ON device FOR EACH ROW
 WHEN (NEW.revoked_at IS NOT NULL) EXECUTE FUNCTION revoke_guest_device();

CREATE FUNCTION drop_guest_list(branch uuid,sid uuid) RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 DELETE FROM fv.look_item i USING fv.outfit o WHERE (i.store_id,i.outfit_id)=(o.store_id,o.id)
 AND o.store_id=branch AND o.shortlist_id=sid;
 DELETE FROM fv.outfit WHERE store_id=branch AND shortlist_id=sid;
 DELETE FROM fv.shortlist WHERE store_id=branch AND id=sid;
END $$;

-- Preserve 012 cleanup for every list except an explicitly approved temporary grant.
CREATE OR REPLACE FUNCTION discard_manual_results() RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER
 SET search_path=pg_catalog,pg_temp AS $$
DECLARE sid uuid;
BEGIN
 FOR sid IN SELECT l.id FROM fv.shortlist l WHERE l.store_id=OLD.store_id AND l.fitting_id=OLD.id
 AND (NEW.ended_at IS NOT NULL OR l.revision<NEW.revision)
 AND NOT EXISTS(SELECT FROM fv.guest_pass p WHERE p.store_id=l.store_id AND p.list_id=l.id
 AND p.state='approved' AND p.deadline>clock_timestamp() AND p.rev=NEW.revision)
 LOOP PERFORM fv.drop_guest_list(OLD.store_id,sid); END LOOP;
 UPDATE fv.fitting_command SET fingerprint=NULL WHERE store_id=OLD.store_id AND fitting_id=OLD.id
 AND operation='rank' AND fingerprint IS NOT NULL AND (NEW.ended_at IS NOT NULL OR revision<NEW.revision);
 RETURN NULL;
END $$;

CREATE FUNCTION purge_guests() RETURNS integer LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE branch uuid; rec record; n integer:=0;
BEGIN
 SELECT a.store_id INTO branch FROM fv.expiry_assignment a JOIN pg_catalog.pg_roles r ON r.oid=a.login_oid
 WHERE r.rolname=SESSION_USER AND r.rolcanlogin;
 IF branch IS NULL THEN RAISE insufficient_privilege; END IF;
 FOR rec IN SELECT f.id FROM fv.fitting f WHERE f.store_id=branch AND f.api_version=2 AND f.ended_at IS NOT NULL
 AND EXISTS(SELECT FROM fv.guest_pass p WHERE p.store_id=branch AND p.fitting_id=f.id)
 AND NOT EXISTS(SELECT FROM fv.guest_pass p WHERE p.store_id=branch AND p.fitting_id=f.id
 AND p.state='approved' AND p.deadline>clock_timestamp())
 ORDER BY f.ended_at LIMIT 100 FOR UPDATE SKIP LOCKED LOOP
   PERFORM fv.drop_guest_list(branch,l.id) FROM fv.shortlist l WHERE l.store_id=branch AND l.fitting_id=rec.id;
   DELETE FROM fv.guest_pass WHERE store_id=branch AND fitting_id=rec.id;
   n:=n+1;
 END LOOP;
 RETURN n;
END $$;
GRANT EXECUTE ON FUNCTION purge_guests() TO fv_expiry;
COMMIT;
