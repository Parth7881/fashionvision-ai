BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path=fv,pg_catalog;

-- The server holds the unfinished intent even if the terminal loses power.
CREATE TABLE intake (
 store_id uuid NOT NULL DEFAULT fv.store_id(), actor uuid NOT NULL DEFAULT fv.actor_id(),
 id uuid NOT NULL DEFAULT gen_random_uuid(), variant uuid NOT NULL, edition_no int NOT NULL,
 tag text NOT NULL, state text NOT NULL DEFAULT 'prepared'
 CHECK(state IN ('prepared','received','cancelled','closed')),
 piece uuid, stock_no bigint, created timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(store_id,id), FOREIGN KEY(store_id,variant,edition_no) REFERENCES edition,
 FOREIGN KEY(store_id,piece) REFERENCES piece,
 CHECK ((state IN ('received','closed'))=(piece IS NOT NULL)),
 CHECK ((piece IS NULL)=(stock_no IS NULL))
);
CREATE UNIQUE INDEX intake_actor ON intake(store_id,actor) WHERE state IN ('prepared','received');
CREATE UNIQUE INDEX intake_tag ON intake(store_id,tag) WHERE state<>'cancelled';
CREATE TABLE intake_log(
 store_id uuid NOT NULL DEFAULT fv.store_id(), actor uuid NOT NULL DEFAULT fv.actor_id(),
 request_id uuid NOT NULL, payload jsonb NOT NULL, result jsonb NOT NULL,
 happened timestamptz NOT NULL DEFAULT clock_timestamp(), PRIMARY KEY(store_id,actor,request_id)
);
CREATE INDEX intake_differences ON intake_log(store_id,happened DESC,request_id,actor)
 WHERE payload->>'action'='count' AND result->>'difference'<>'0';
ALTER TABLE intake ENABLE ROW LEVEL SECURITY;
ALTER TABLE intake_log ENABLE ROW LEVEL SECURITY;
CREATE POLICY staff_intake ON intake FOR ALL TO fv_backend
 USING(store_id=fv.store_id() AND actor=fv.actor_id() AND fv.catalog_staff());
CREATE POLICY staff_intake_log ON intake_log FOR ALL TO fv_backend
 USING(store_id=fv.store_id() AND actor=fv.actor_id() AND fv.catalog_staff());
CREATE POLICY owner_log ON intake_log FOR SELECT TO fv_backend
 USING(store_id=fv.store_id() AND fv.staff_role()='owner');
GRANT SELECT,INSERT ON intake,intake_log TO fv_backend;
GRANT UPDATE(state,piece,stock_no) ON intake TO fv_backend;

CREATE FUNCTION intake_lock() RETURNS void LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 IF fv.catalog_staff() IS NOT TRUE THEN RAISE insufficient_privilege; END IF;
 PERFORM FROM fv.store WHERE id=fv.store_id() FOR UPDATE;
END $$;

-- A correction reuses the archived source and starts unapproved in S04.
CREATE TABLE correction_target(
 store_id uuid NOT NULL, batch uuid NOT NULL, variant uuid NOT NULL, edition_no int NOT NULL,
 PRIMARY KEY(store_id,batch), FOREIGN KEY(store_id,batch) REFERENCES supplier_batch,
 FOREIGN KEY(store_id,variant,edition_no) REFERENCES edition
);
ALTER TABLE correction_target ENABLE ROW LEVEL SECURITY;
CREATE FUNCTION start_correction(item uuid,rev int) RETURNS uuid LANGUAGE plpgsql
 SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE shop uuid:=fv.store_id(); prior fv.supplier_row; draft uuid:=gen_random_uuid();
BEGIN
 PERFORM fv.intake_lock();
 IF NOT EXISTS(SELECT FROM fv.edition WHERE store_id=shop AND variant_id=item AND revision=rev
 AND published_at IS NOT NULL AND retired_at IS NULL) THEN RETURN NULL; END IF;
 SELECT t.batch INTO draft FROM fv.correction_target t JOIN fv.supplier_batch b
 ON (b.store_id,b.id)=(t.store_id,t.batch) WHERE t.store_id=shop AND t.variant=item
 AND t.edition_no=rev AND b.state='review';
 IF FOUND THEN RETURN draft; END IF;
 SELECT * INTO prior FROM fv.supplier_row WHERE store_id=shop AND variant=item AND edition_no=rev;
 IF NOT FOUND THEN RETURN NULL; END IF;
 draft:=gen_random_uuid();
 INSERT INTO fv.supplier_batch(id,name,fingerprint,source,parent,state,parser)
 SELECT draft,'Correction r'||rev||' · '||left(prior.fields->>'display_code',80),
 'review-'||draft::text,source,id,'review',parser FROM fv.supplier_batch
 WHERE store_id=shop AND id=prior.batch;
 INSERT INTO fv.supplier_row(batch,line,location,original,fields,excerpt,preview)
 VALUES(draft,1,prior.location,prior.original,prior.fields,prior.excerpt,prior.preview);
 INSERT INTO fv.correction_target VALUES(shop,draft,item,rev);
 RETURN draft;
END $$;
ALTER FUNCTION publish_supplier(uuid,int,int) RENAME TO publish_new_supplier;
REVOKE EXECUTE ON FUNCTION publish_new_supplier(uuid,int,int) FROM fv_backend;
CREATE FUNCTION publish_supplier(b uuid,n int,v int) RETURNS uuid LANGUAGE plpgsql
 SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE shop uuid:=fv.store_id(); t fv.correction_target; r fv.supplier_row; f jsonb;
 bounds jsonb; rev int; at_time timestamptz;
BEGIN
 IF fv.catalog_publisher() IS NOT TRUE THEN RAISE insufficient_privilege; END IF;
 SELECT * INTO t FROM fv.correction_target WHERE store_id=shop AND batch=b;
 IF NOT FOUND THEN RETURN fv.publish_new_supplier(b,n,v); END IF;
 PERFORM FROM fv.supplier_batch WHERE store_id=shop AND id=b AND state='review' FOR UPDATE;
 IF NOT FOUND THEN RETURN NULL; END IF;
 SELECT * INTO r FROM fv.supplier_row WHERE store_id=shop AND batch=b AND line=n
 AND version=v AND reviewer IS NOT NULL AND variant IS NULL FOR UPDATE;
 IF NOT FOUND OR r.approved->'fields' IS DISTINCT FROM r.fields THEN RETURN NULL; END IF;
 f:=r.fields; bounds:=r.approved->'bounds';
 PERFORM fv.intake_lock();
 -- Only display code and chart may change. A different physical SKU is a new variant.
 IF NOT EXISTS(SELECT FROM fv.edition e JOIN fv.variant i ON (i.store_id,i.id)=(e.store_id,e.variant_id)
 WHERE e.store_id=shop AND e.variant_id=t.variant AND e.revision=t.edition_no
 AND e.published_at IS NOT NULL AND e.retired_at IS NULL
 AND (i.supplier_key,e.collection,e.category,e.garment_type,e.brand,e.style_id,e.colour,e.size_market,e.size_system,e.size_label)
 =(f->>'supplier_key',f->>'collection',f->>'category',f->>'garment_type',f->>'brand',
 f->>'style_id',f->>'colour',f->>'size_market',f->>'size_system',f->>'size_label'))
 OR EXISTS(SELECT FROM fv.edition WHERE store_id=shop AND variant_id<>t.variant AND retired_at IS NULL
 AND published_at IS NOT NULL AND lower(display_code)=lower(f->>'display_code'))
 OR EXISTS(SELECT FROM fv.supplier_row WHERE store_id=shop AND variant=t.variant AND edition_no=t.edition_no AND fields=f)
 THEN RETURN NULL; END IF;
 SELECT max(revision)+1 INTO rev FROM fv.edition WHERE store_id=shop AND variant_id=t.variant;
 at_time:=clock_timestamp();
 UPDATE fv.edition SET retired_at=at_time WHERE store_id=shop AND variant_id=t.variant AND revision=t.edition_no;
 INSERT INTO fv.edition(store_id,variant_id,revision,style_id,brand,collection,category,garment_type,
 colour,size_label,size_system,size_market,display_code,published_at)
 SELECT shop,t.variant,rev,style_id,brand,collection,category,garment_type,colour,size_label,size_system,
 size_market,f->>'display_code',at_time FROM fv.edition WHERE store_id=shop AND variant_id=t.variant AND revision=t.edition_no;
 IF jsonb_typeof(bounds)='array' THEN
 INSERT INTO fv.chart_value(store_id,variant_id,revision,dimension,landmark,basis,source_unit,
 source_value,min_cm,max_cm,source_ref)
 VALUES(shop,t.variant,rev,f->>'dimension',f->>'landmark',f->>'basis',f->>'source_unit',
 f->>'source_value',(bounds->>0)::numeric,(bounds->>1)::numeric,b::text||'/1 '||r.location);
 IF f->>'basis'='body' THEN
 INSERT INTO fv.chart_review(store_id,variant_id,revision,evidence,min_cm,max_cm,reviewed_by)
 SELECT shop,t.variant,rev,c.evidence,c.min_cm,c.max_cm,r.reviewer FROM fv.chart_candidate c
 WHERE c.store_id=shop AND c.variant_id=t.variant AND c.revision=rev;
 IF NOT FOUND THEN RAISE EXCEPTION 'unsupported chart'; END IF;
 END IF;
 END IF;
 UPDATE fv.supplier_row SET variant=t.variant,edition_no=rev,version=version+1 WHERE store_id=shop AND batch=b AND line=n;
 UPDATE fv.supplier_batch SET state='published' WHERE store_id=shop AND id=b;
 RETURN t.variant;
END $$;
REVOKE ALL ON FUNCTION intake_lock(),start_correction(uuid,int),publish_supplier(uuid,int,int) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION intake_lock(),start_correction(uuid,int),publish_supplier(uuid,int,int) TO fv_backend;
COMMIT;
