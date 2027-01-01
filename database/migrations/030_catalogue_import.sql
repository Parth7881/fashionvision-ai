BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path=fv,pg_catalog;

CREATE TABLE supplier_batch(
 store_id uuid NOT NULL DEFAULT fv.store_id() REFERENCES store,
 id uuid NOT NULL DEFAULT gen_random_uuid(),
 name text NOT NULL, fingerprint text NOT NULL, source bytea NOT NULL,
 parent uuid, state text NOT NULL DEFAULT 'queued'
 CHECK(state IN ('queued','processing','review','failed','cancelled','published')),
 created timestamptz NOT NULL DEFAULT clock_timestamp(),
 submitted uuid NOT NULL DEFAULT fv.actor_id(),
 attempt int NOT NULL DEFAULT 0, ticket uuid, deadline timestamptz, issue text,
 parser text, PRIMARY KEY(store_id,id), UNIQUE(store_id,fingerprint),
 FOREIGN KEY(store_id,parent) REFERENCES supplier_batch(store_id,id),
 CHECK(octet_length(source) BETWEEN 1 AND 4194304)
);
CREATE INDEX supplier_queue ON supplier_batch(created) WHERE state IN ('queued','processing');
CREATE INDEX supplier_recent ON supplier_batch(store_id,created DESC,id);
CREATE TABLE supplier_row(
 store_id uuid NOT NULL DEFAULT fv.store_id(), batch uuid NOT NULL, line int NOT NULL,
 location text NOT NULL, original jsonb NOT NULL, fields jsonb NOT NULL,
 excerpt text NOT NULL, preview text, version integer NOT NULL DEFAULT 1,
 reviewer uuid, approved jsonb, variant uuid, edition_no integer,
 PRIMARY KEY(store_id,batch,line),
 FOREIGN KEY(store_id,batch) REFERENCES supplier_batch,
 FOREIGN KEY(store_id,variant,edition_no) REFERENCES edition
);
CREATE TABLE supplier_action(
 store_id uuid NOT NULL DEFAULT fv.store_id(), actor uuid NOT NULL DEFAULT fv.actor_id(),
 request_id uuid NOT NULL, payload jsonb NOT NULL, result jsonb NOT NULL,
 happened timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(store_id,actor,request_id)
);
ALTER TABLE supplier_batch ENABLE ROW LEVEL SECURITY;
ALTER TABLE supplier_row ENABLE ROW LEVEL SECURITY;
ALTER TABLE supplier_action ENABLE ROW LEVEL SECURITY;
CREATE FUNCTION catalog_staff() RETURNS boolean LANGUAGE sql STABLE SET search_path=pg_catalog,pg_temp AS $$
 SELECT fv.staff_role() IN ('owner','catalogue_editor')
$$;
CREATE FUNCTION catalog_publisher() RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
 SELECT fv.staff_role()='owner' OR (fv.staff_role()='catalogue_editor' AND EXISTS(
 SELECT FROM fv.membership WHERE store_id=fv.store_id() AND account_id=fv.actor_id()
 AND revoked_at IS NULL AND publish_grant))
$$;
CREATE POLICY staff_batch ON supplier_batch FOR ALL TO fv_backend
 USING(store_id=fv.store_id() AND fv.catalog_staff());
CREATE POLICY staff_row ON supplier_row FOR ALL TO fv_backend
 USING(store_id=fv.store_id() AND fv.catalog_staff());
CREATE POLICY staff_action ON supplier_action FOR ALL TO fv_backend
 USING(store_id=fv.store_id() AND actor=fv.actor_id() AND fv.catalog_staff());
GRANT SELECT, INSERT ON supplier_batch,supplier_action TO fv_backend;
GRANT UPDATE(state,ticket,deadline,issue) ON supplier_batch TO fv_backend;
GRANT SELECT, UPDATE(fields,version,reviewer,approved) ON supplier_row TO fv_backend;

-- Called by the authenticated service. The parser never receives database credentials.
CREATE FUNCTION import_claim(b uuid) RETURNS TABLE(token uuid, filename text, content bytea)
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
 UPDATE fv.supplier_batch SET state='processing', ticket=gen_random_uuid(),
 deadline=clock_timestamp()+interval '100 seconds', attempt=attempt+1,issue=NULL
 WHERE store_id=fv.store_id() AND id=b AND fv.catalog_staff() AND attempt<3
 AND (state IN ('queued','failed') OR (state='processing' AND deadline<clock_timestamp()))
 RETURNING ticket,name,source
$$;
CREATE FUNCTION import_finish(b uuid,claim uuid,engine text,entries jsonb,problem text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 UPDATE fv.supplier_batch SET state=CASE WHEN problem IS NULL THEN 'review' ELSE 'failed' END,
 ticket=NULL,deadline=NULL,parser=engine,issue=problem
 WHERE store_id=fv.store_id() AND id=b AND ticket=claim AND fv.catalog_staff()
 AND state='processing' AND deadline>=clock_timestamp();
 IF NOT FOUND THEN RETURN false; END IF;
 IF problem IS NULL THEN
   IF jsonb_array_length(entries) NOT BETWEEN 1 AND 200 THEN RAISE EXCEPTION 'invalid row count'; END IF;
   INSERT INTO fv.supplier_row(batch,line,location,original,fields,excerpt,preview)
   SELECT b,i,x->>'location',x->'fields',x->'fields',x->>'excerpt',x->>'preview'
   FROM jsonb_array_elements(entries) WITH ORDINALITY AS t(x,i);
 END IF;
 RETURN true;
END $$;

-- Bind the exact approval to one new physical identity. Re-imported keys
-- never overwrite existing stock, its edition, or an unrelated size.
CREATE FUNCTION publish_supplier(b uuid, n int, v int) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE shop uuid:=fv.store_id(); r fv.supplier_row; fields jsonb; item uuid; bounds jsonb;
BEGIN
 IF fv.catalog_publisher() IS NOT TRUE THEN RAISE insufficient_privilege; END IF;
 PERFORM FROM fv.supplier_batch WHERE store_id=shop AND id=b AND state='review' FOR UPDATE;
 IF NOT FOUND THEN RETURN NULL; END IF;
 SELECT * INTO r FROM fv.supplier_row WHERE store_id=shop AND batch=b AND line=n
   AND version=v AND reviewer IS NOT NULL AND variant IS NULL FOR UPDATE;
 IF NOT FOUND OR r.approved->'fields' IS DISTINCT FROM r.fields THEN RETURN NULL; END IF;
 fields:=r.fields; bounds:=r.approved->'bounds';
 PERFORM FROM fv.store WHERE id=shop FOR UPDATE;
 IF EXISTS(SELECT FROM fv.variant WHERE store_id=shop AND lower(supplier_key)=lower(fields->>'supplier_key'))
 THEN RETURN NULL; END IF;
 IF EXISTS(SELECT FROM fv.edition e WHERE e.store_id=shop AND e.retired_at IS NULL
   AND e.published_at IS NOT NULL AND (lower(e.display_code)=lower(fields->>'display_code')
   OR (e.collection,e.category,e.garment_type,e.brand,e.style_id,e.colour,e.size_market,e.size_system,e.size_label)
     =(fields->>'collection',fields->>'category',fields->>'garment_type',fields->>'brand',
       fields->>'style_id',fields->>'colour',fields->>'size_market',fields->>'size_system',fields->>'size_label')))
 THEN RETURN NULL; END IF;
 INSERT INTO fv.variant(store_id,supplier_key) VALUES(shop,fields->>'supplier_key')
 ON CONFLICT DO NOTHING RETURNING id INTO item;
 IF item IS NULL THEN RETURN NULL; END IF;
 INSERT INTO fv.edition(store_id,variant_id,revision,style_id,brand,collection,category,garment_type,
   colour,size_label,size_system,size_market,display_code,published_at)
 VALUES(shop,item,1,fields->>'style_id',fields->>'brand',fields->>'collection',fields->>'category',
  fields->>'garment_type',fields->>'colour',fields->>'size_label',fields->>'size_system',
  fields->>'size_market',fields->>'display_code',clock_timestamp());
 IF jsonb_typeof(bounds)='array' THEN
   INSERT INTO fv.chart_value(store_id,variant_id,revision,dimension,landmark,basis,source_unit,
      source_value,min_cm,max_cm,source_ref)
   VALUES(shop,item,1,fields->>'dimension',fields->>'landmark',fields->>'basis',fields->>'source_unit',
     fields->>'source_value',(bounds->>0)::numeric,(bounds->>1)::numeric,b::text||'/'||n::text||' '||r.location);
   IF fields->>'basis'='body' THEN
     INSERT INTO fv.chart_review(store_id,variant_id,revision,evidence,min_cm,max_cm,reviewed_by)
       SELECT shop,item,1,c.evidence,c.min_cm,c.max_cm,r.reviewer FROM fv.chart_candidate c
       WHERE c.store_id=shop AND c.variant_id=item AND c.revision=1;
     IF NOT FOUND THEN RAISE EXCEPTION 'unsupported chart'; END IF;
   END IF;
 END IF;
 UPDATE fv.supplier_row SET variant=item,edition_no=1,version=version+1
 WHERE store_id=shop AND batch=b AND line=n;
 IF NOT EXISTS(SELECT FROM fv.supplier_row WHERE store_id=shop AND batch=b AND variant IS NULL)
 THEN UPDATE fv.supplier_batch SET state='published' WHERE store_id=shop AND id=b; END IF;
 RETURN item;
END $$;
REVOKE ALL ON FUNCTION catalog_staff(),catalog_publisher(),import_claim(uuid),import_finish(uuid,uuid,text,jsonb,text),publish_supplier(uuid,int,int) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION catalog_staff(),catalog_publisher(),import_claim(uuid),import_finish(uuid,uuid,text,jsonb,text),publish_supplier(uuid,int,int) TO fv_backend;
COMMIT;
