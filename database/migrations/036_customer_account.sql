BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path=fv,pg_catalog;

-- Private owner tables. Only the definer functions below are callable by the API.
CREATE TABLE customer_identity(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), issuer text NOT NULL, subject uuid NOT NULL,
 UNIQUE(issuer,subject)
);
CREATE TABLE customer_session(
 token bytea PRIMARY KEY CHECK(octet_length(token)=32), owner_id uuid REFERENCES customer_identity,
 mask text NOT NULL, address_hash bytea, attempts int NOT NULL DEFAULT 0,
 expires timestamptz NOT NULL, auto_since timestamptz,
 CHECK((owner_id IS NULL)=(address_hash IS NOT NULL))
);
CREATE INDEX customer_expiry ON customer_session(expires);
CREATE TABLE customer_limit(
 bucket bytea PRIMARY KEY, until_at timestamptz NOT NULL, used integer NOT NULL
);
CREATE INDEX customer_limit_due ON customer_limit(until_at);
CREATE TABLE customer_visit(
 id uuid PRIMARY KEY, pos bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
 owner_id uuid NOT NULL REFERENCES customer_identity, branch uuid NOT NULL REFERENCES store,
 saved_at timestamptz NOT NULL DEFAULT clock_timestamp(), presentation jsonb NOT NULL,
 collection text NOT NULL, category text NOT NULL, pairing_epoch bigint NOT NULL,
 version integer NOT NULL DEFAULT 1, note text NOT NULL DEFAULT '' CHECK(length(note)<=400),
 favourite boolean NOT NULL DEFAULT false
);
CREATE INDEX customer_history ON customer_visit(owner_id,pos DESC);
CREATE TABLE customer_piece(
 visit uuid REFERENCES customer_visit ON DELETE CASCADE, look uuid, rank integer NOT NULL,
 variant uuid, edition_rev integer NOT NULL, reviews uuid[],
 PRIMARY KEY(visit,look,variant)
);
-- Recovery receipts contain no notes, product data, email or browser secrets.
CREATE TABLE customer_deletion(
 id uuid PRIMARY KEY, owner_id uuid NOT NULL, operation uuid NOT NULL,
 removed_at timestamptz NOT NULL DEFAULT clock_timestamp(), UNIQUE(owner_id,operation)
);
CREATE INDEX customer_deleted_at ON customer_deletion(removed_at);
CREATE TABLE customer_receipt(
 visit uuid PRIMARY KEY REFERENCES customer_visit ON DELETE CASCADE, issued_to bytea NOT NULL,
 binding bytea NOT NULL, operation uuid NOT NULL, mode text NOT NULL, deadline timestamptz NOT NULL,
 UNIQUE(issued_to,operation)
);
CREATE INDEX customer_receipt_due ON customer_receipt(deadline);

CREATE FUNCTION customer_throttle(b bytea, cap int, period int) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE n int; t timestamptz:=clock_timestamp();
BEGIN
 INSERT INTO fv.customer_limit AS l VALUES (b,t+make_interval(secs=>period),1)
 ON CONFLICT(bucket) DO UPDATE SET
 used=CASE WHEN l.until_at<=t THEN 1 ELSE least(l.used+1,cap+1) END,
 until_at=CASE WHEN l.until_at<=t THEN excluded.until_at ELSE l.until_at END
 RETURNING used INTO n;
 RETURN n<=cap;
END $$;

CREATE FUNCTION customer_start(old_token bytea, new_token bytea, address bytea, label text)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 IF EXISTS(SELECT FROM fv.customer_session WHERE token=old_token AND expires>clock_timestamp()
 AND owner_id IS NOT NULL FOR UPDATE) THEN RAISE EXCEPTION 'claim_unavailable'; END IF;
 DELETE FROM fv.customer_session WHERE token=old_token;
 INSERT INTO fv.customer_session(token,address_hash,mask,expires)
 VALUES(new_token,address,label,clock_timestamp()+interval '5 minutes');
END $$;

CREATE FUNCTION customer_attempt(t bytea, address bytea) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 UPDATE fv.customer_session SET attempts=attempts+1 WHERE token=t AND owner_id IS NULL
 AND expires>clock_timestamp() AND address_hash=address AND attempts<5;
 RETURN FOUND;
END $$;

CREATE FUNCTION customer_verify(t bytea, address bytea, new_token bytea, iss text, sub uuid, deadline timestamptz)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE u uuid; label text;
BEGIN
 PERFORM 1 FROM fv.customer_session WHERE token=t FOR UPDATE;
 DELETE FROM fv.customer_session WHERE token=t AND address_hash=address AND owner_id IS NULL
 AND attempts BETWEEN 1 AND 5 AND expires>clock_timestamp() AND deadline>clock_timestamp() RETURNING mask INTO label;
 IF NOT FOUND THEN RAISE EXCEPTION 'claim_unavailable'; END IF;
 INSERT INTO fv.customer_identity(issuer,subject) VALUES(iss,sub)
 ON CONFLICT(issuer,subject) DO UPDATE SET subject=excluded.subject RETURNING id INTO u;
 INSERT INTO fv.customer_session(token,owner_id,mask,expires)
 VALUES(new_token,u,label,least(deadline,clock_timestamp()+interval '15 minutes'));
END $$;

CREATE FUNCTION customer_state(t bytea) RETURNS TABLE(verified boolean, label text, expires timestamptz, automatic boolean)
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
 SELECT owner_id IS NOT NULL,mask,expires,auto_since IS NOT NULL FROM fv.customer_session
 WHERE token=t AND expires>clock_timestamp()
$$;

CREATE FUNCTION customer_auth(t bytea) RETURNS uuid LANGUAGE plpgsql SET search_path=pg_catalog,pg_temp AS $$
DECLARE s fv.customer_session;
BEGIN
 SELECT * INTO s FROM fv.customer_session WHERE token=t FOR UPDATE;
 IF s.owner_id IS NULL OR s.expires<=clock_timestamp() THEN RAISE insufficient_privilege; END IF;
 RETURN s.owner_id;
END $$;

CREATE FUNCTION customer_end(t bytea,b bytea,disable_only boolean)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 IF disable_only THEN
   PERFORM fv.customer_auth(t);
   UPDATE fv.customer_session SET auto_since=NULL WHERE token=t;
 ELSE
   DELETE FROM fv.customer_session WHERE token=t;
   UPDATE fv.guest_pass SET state='closed',binding=NULL,challenge=NULL WHERE binding=b;
 END IF;
END $$;

-- Serialize on the browser session, then fitting, then grant. Stock reads are
-- always current. Retain only ranked presentation and revision evidence.
CREATE FUNCTION customer_save(t bytea,b bytea,rid uuid,k uuid,mode text)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE u uuid; p fv.guest_pass; f fv.fitting; now_at timestamptz;
BEGIN
 u:=fv.customer_auth(t);
 IF EXISTS(SELECT FROM fv.customer_receipt WHERE (visit,issued_to,binding,operation,customer_receipt.mode)=(rid,t,b,k,$5)
 AND deadline>clock_timestamp() FOR SHARE) THEN RETURN; END IF;
 SELECT * INTO p FROM fv.guest_pass WHERE reservation=rid AND binding=b;
 IF NOT FOUND THEN RAISE EXCEPTION 'claim_unavailable'; END IF;
 SELECT * INTO f FROM fv.fitting WHERE (store_id,id)=(p.store_id,p.fitting_id) FOR UPDATE;
 SELECT * INTO p FROM fv.guest_pass WHERE reservation=rid FOR UPDATE;
 now_at:=clock_timestamp();
 IF NOT FOUND OR p.deadline<=now_at OR NOT EXISTS(SELECT FROM fv.customer_session WHERE token=t AND expires>now_at)
 THEN RAISE EXCEPTION 'claim_unavailable'; END IF;

 IF p.binding IS DISTINCT FROM b OR p.state<>'approved' OR p.rev<>f.revision
 OR mode NOT IN ('once','also_future','automatic')
 OR (mode='automatic' AND NOT EXISTS(SELECT FROM fv.customer_session WHERE token=t
 AND auto_since<p.deadline-interval '10 minutes'))
 OR NOT EXISTS(SELECT FROM fv.device d WHERE d.id=p.device_id AND d.revoked_at IS NULL AND d.expires_at>now_at)
 OR EXISTS(SELECT FROM fv.stock_quarantine WHERE store_id=p.store_id)
 THEN RAISE EXCEPTION 'claim_unavailable'; END IF;
 INSERT INTO fv.customer_visit(id,owner_id,branch,presentation,collection,category,pairing_epoch)
 SELECT rid,u,p.store_id,l.presentation,f.collection,f.category,l.pairing_epoch FROM fv.shortlist l
 WHERE (l.store_id,l.fitting_id,l.id,l.revision)=(p.store_id,p.fitting_id,p.list_id,p.rev)
 AND l.pairing_epoch=coalesce((SELECT max(version) FROM fv.pairing_review WHERE
 (store_id,collection,category)=(p.store_id,f.collection,f.category)),0);
 IF NOT FOUND THEN RAISE EXCEPTION 'claim_unavailable'; END IF;
 INSERT INTO fv.customer_piece
 SELECT rid,o.id,o.rank,i.variant_id,i.edition_revision,i.chart_reviews
 FROM fv.outfit o JOIN fv.look_item i ON (o.store_id,o.id)=(i.store_id,i.outfit_id)
 WHERE o.store_id=p.store_id AND o.shortlist_id=p.list_id;
 IF NOT FOUND THEN RAISE EXCEPTION 'claim_unavailable'; END IF;
 INSERT INTO fv.customer_receipt VALUES(rid,t,b,k,mode,p.deadline);
 UPDATE fv.guest_pass SET state='closed',binding=NULL WHERE reservation=rid;
 IF mode='also_future' THEN UPDATE fv.customer_session SET auto_since=now_at WHERE token=t; END IF;
END $$;

CREATE FUNCTION customer_page(t bytea,cursor_pos bigint)
RETURNS TABLE(id uuid,pos bigint,saved_at timestamptz,brand text,garment text,items int,favourite boolean,version int)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE u uuid;
BEGIN
 u:=fv.customer_auth(t);
 RETURN QUERY SELECT v.id,v.pos,v.saved_at,v.presentation#>>'{looks,0,items,0,brand}',
 v.presentation#>>'{looks,0,items,0,garment_type}',jsonb_array_length(v.presentation->'looks'),v.favourite,v.version
 FROM fv.customer_visit v WHERE v.owner_id=u AND (cursor_pos IS NULL OR v.pos<cursor_pos)
 ORDER BY v.pos DESC LIMIT 11;
END $$;

CREATE FUNCTION customer_detail(t bytea,rid uuid)
RETURNS TABLE(presentation jsonb,stock_revision bigint,available uuid[],confirmed text[],pairing_changed boolean,
 note text,favourite boolean,version int,saved_at timestamptz)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE u uuid;
BEGIN
 u:=fv.customer_auth(t);
 PERFORM 1 FROM fv.customer_visit WHERE owner_id=u AND id=rid FOR SHARE;
 RETURN QUERY SELECT v.presentation,s.stock_revision,
 ARRAY(SELECT i.variant FROM fv.customer_piece i JOIN fv.edition e ON
 (e.store_id,e.variant_id,e.revision)=(v.branch,i.variant,i.edition_rev)
 WHERE i.visit=v.id AND e.published_at IS NOT NULL AND e.retired_at IS NULL
 AND fv.shows_product(v.presentation->'looks'->(i.rank-1)->'items',e)
 AND EXISTS(SELECT FROM fv.piece pc WHERE (pc.store_id,pc.variant_id)=(v.branch,i.variant) AND pc.sale_id IS NULL)),
 ARRAY(SELECT i.look::text||'/'||i.variant::text||'/'||i.edition_rev::text FROM fv.customer_piece i
 WHERE i.visit=v.id AND cardinality(i.reviews)>0 AND NOT EXISTS(SELECT FROM unnest(i.reviews) r(review)
 WHERE NOT EXISTS(SELECT FROM fv.current_chart c WHERE c.store_id=v.branch AND c.review_id=r.review))),
 v.pairing_epoch<>coalesce((SELECT max(pr.version) FROM fv.pairing_review pr
 WHERE (pr.store_id,pr.collection,pr.category)=(v.branch,v.collection,v.category)),0),
 v.note,v.favourite,v.version,v.saved_at
 FROM fv.customer_visit v JOIN fv.store s ON s.id=v.branch
 WHERE v.id=rid AND v.owner_id=u AND NOT EXISTS(SELECT FROM fv.stock_quarantine q WHERE q.store_id=v.branch);
END $$;

CREATE FUNCTION customer_edit(t bytea,rid uuid,expected int,body text,star boolean) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE u uuid; n int;
BEGIN
 u:=fv.customer_auth(t);
 UPDATE fv.customer_visit SET note=body,favourite=star,version=version+1
 WHERE id=rid AND owner_id=u AND version=expected RETURNING version INTO n;
 IF NOT FOUND THEN RAISE EXCEPTION 'claim_unavailable'; END IF;
 RETURN n;
END $$;

CREATE FUNCTION customer_remove(t bytea,rid uuid,expected int,k uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE u uuid;
BEGIN
 u:=fv.customer_auth(t);
 DELETE FROM fv.customer_visit WHERE id=rid AND owner_id=u AND version=expected;
 IF FOUND THEN
   INSERT INTO fv.customer_deletion(id,owner_id,operation) VALUES(rid,u,k);
   RETURN true;
 END IF;
 RETURN EXISTS(SELECT FROM fv.customer_deletion WHERE (id,owner_id,operation)=(rid,u,k));
END $$;

CREATE FUNCTION customer_removed(t bytea,rid uuid,k uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE u uuid;
BEGIN
 u:=fv.customer_auth(t);
 RETURN EXISTS(SELECT FROM fv.customer_deletion WHERE (id,owner_id,operation)=(rid,u,k));
END $$;

CREATE FUNCTION customer_cleanup() RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE n int; total int:=0;
BEGIN
 IF NOT EXISTS(SELECT FROM fv.expiry_assignment a JOIN pg_catalog.pg_roles r ON r.oid=a.login_oid
 WHERE r.rolname=SESSION_USER AND r.rolcanlogin) THEN RAISE insufficient_privilege; END IF;
 DELETE FROM fv.customer_limit WHERE bucket IN (SELECT bucket FROM fv.customer_limit WHERE until_at<=now()
 ORDER BY until_at LIMIT 500 FOR UPDATE SKIP LOCKED);
 GET DIAGNOSTICS n=ROW_COUNT; total:=total+n;
 DELETE FROM fv.customer_session WHERE token IN (SELECT token FROM fv.customer_session WHERE expires<=now()
 ORDER BY expires LIMIT 500 FOR UPDATE SKIP LOCKED);
 GET DIAGNOSTICS n=ROW_COUNT; total:=total+n;
 DELETE FROM fv.customer_receipt WHERE visit IN (SELECT visit FROM fv.customer_receipt WHERE deadline<=now()
 ORDER BY deadline LIMIT 500 FOR UPDATE SKIP LOCKED);
 GET DIAGNOSTICS n=ROW_COUNT; total:=total+n;
 DELETE FROM fv.customer_deletion WHERE id IN (SELECT id FROM fv.customer_deletion
 WHERE removed_at<now()-interval '30 days' ORDER BY removed_at LIMIT 500 FOR UPDATE SKIP LOCKED);
 GET DIAGNOSTICS n=ROW_COUNT;
 RETURN total+n;
END $$;
GRANT EXECUTE ON FUNCTION customer_cleanup() TO fv_expiry;
GRANT EXECUTE ON FUNCTION customer_throttle(bytea,int,int),customer_start(bytea,bytea,bytea,text),
 customer_attempt(bytea,bytea),customer_verify(bytea,bytea,bytea,text,uuid,timestamptz),
 customer_state(bytea),customer_end(bytea,bytea,boolean),customer_save(bytea,bytea,uuid,uuid,text),
 customer_page(bytea,bigint),customer_detail(bytea,uuid),customer_edit(bytea,uuid,int,text,boolean),
 customer_remove(bytea,uuid,int,uuid),customer_removed(bytea,uuid,uuid) TO fv_backend;
COMMIT;
