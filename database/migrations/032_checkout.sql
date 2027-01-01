BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path=fv,pg_catalog;

ALTER TABLE stock_operation DROP CONSTRAINT stock_operation_operation_check;
ALTER TABLE stock_operation ADD CONSTRAINT stock_operation_operation_check
 CHECK (operation IN ('receive','sale','return','hold','release','write_off'));
CREATE INDEX sale_recent ON stock_operation(store_id,stock_revision DESC) WHERE operation='sale';

CREATE INDEX sale_by_tag ON stock_operation USING gin ((payload->'tags')) WHERE operation='sale';
CREATE INDEX returns_by_sale ON stock_operation(store_id,(payload->>'sale'),stock_revision)
 WHERE operation IN ('return','hold','release','write_off');

CREATE TABLE counter_job(
 store_id uuid NOT NULL DEFAULT fv.store_id(), actor uuid NOT NULL DEFAULT fv.actor_id(),
 id uuid NOT NULL DEFAULT gen_random_uuid(), created timestamptz NOT NULL DEFAULT clock_timestamp(),
 state text NOT NULL DEFAULT 'prepared' CHECK(state IN ('prepared','committed','closed','cancelled')),
 kind text NOT NULL CHECK(kind IN ('sale','return','hold','release','write_off')),
 original_sale uuid, items jsonb NOT NULL CHECK(jsonb_array_length(items) BETWEEN 1 AND 100),
 reason text, operation_id uuid, PRIMARY KEY(store_id,id),
 FOREIGN KEY(store_id,actor) REFERENCES membership,
 FOREIGN KEY(store_id,original_sale) REFERENCES stock_operation,
 FOREIGN KEY(store_id,operation_id) REFERENCES stock_operation,
 CHECK((kind='sale')=(original_sale IS NULL)),
 CHECK((state IN ('committed','closed'))=(operation_id IS NOT NULL)),
 UNIQUE(store_id,operation_id)
);
CREATE UNIQUE INDEX counter_open ON counter_job(store_id,actor) WHERE state IN ('prepared','committed');
CREATE TABLE counter_request(
 store_id uuid NOT NULL DEFAULT fv.store_id(), actor uuid NOT NULL DEFAULT fv.actor_id(),
 request_id uuid NOT NULL, payload jsonb NOT NULL,result jsonb NOT NULL,
 happened timestamptz NOT NULL DEFAULT clock_timestamp(),PRIMARY KEY(store_id,actor,request_id)
);
CREATE TABLE inspection(
 store_id uuid NOT NULL, piece_id uuid NOT NULL,sale uuid NOT NULL,
 hold_id uuid NOT NULL, decision uuid, state text NOT NULL CHECK(state IN ('hold','release','write_off')),
 PRIMARY KEY(store_id,piece_id,sale),
 CHECK((state='hold')=(decision IS NULL)),
 FOREIGN KEY(store_id,sale,piece_id) REFERENCES stock_event,
 FOREIGN KEY(store_id,hold_id,piece_id) REFERENCES stock_event,
 FOREIGN KEY(store_id,decision,piece_id) REFERENCES stock_event
);
CREATE INDEX open_inspections ON inspection(store_id,sale) WHERE state='hold';
ALTER TABLE counter_job ENABLE ROW LEVEL SECURITY;
ALTER TABLE counter_request ENABLE ROW LEVEL SECURITY;
ALTER TABLE inspection ENABLE ROW LEVEL SECURITY;
CREATE POLICY counter_own ON counter_job TO fv_backend
 USING(store_id=fv.store_id() AND actor=fv.actor_id() AND fv.staff_role() IN ('owner','cashier'));
CREATE POLICY counter_replay ON counter_request TO fv_backend
 USING(store_id=fv.store_id() AND actor=fv.actor_id() AND fv.staff_role() IN ('owner','cashier'));
CREATE POLICY inspection_read ON inspection FOR SELECT TO fv_backend
 USING(store_id=fv.store_id() AND fv.staff_role() IN ('owner','cashier'));
GRANT SELECT,INSERT ON counter_job,counter_request TO fv_backend;
GRANT UPDATE(state,operation_id) ON counter_job TO fv_backend;
GRANT SELECT ON inspection TO fv_backend;

CREATE FUNCTION counter_lock(read_only boolean DEFAULT false) RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 IF coalesce(fv.staff_role(),'') NOT IN ('owner','cashier') THEN RAISE insufficient_privilege; END IF;
 IF read_only THEN
   PERFORM FROM fv.store WHERE id=fv.store_id() FOR SHARE;
 ELSE
   PERFORM FROM fv.store WHERE id=fv.store_id() FOR UPDATE;
 END IF;
END $$;

-- A held or discarded piece retains its sale pointer, excluding it from every
-- existing availability query. Even legacy return writers must respect this.
CREATE FUNCTION protect_inspection() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 IF OLD.sale_id IS NOT NULL AND NEW.sale_id IS DISTINCT FROM OLD.sale_id AND EXISTS(
 SELECT FROM fv.inspection WHERE (store_id,piece_id,sale)=(OLD.store_id,OLD.id,OLD.sale_id)
 AND state IN ('hold','write_off')) THEN RAISE EXCEPTION 'piece_unavailable'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER inspection_guard BEFORE UPDATE OF sale_id ON piece
 FOR EACH ROW EXECUTE FUNCTION protect_inspection();

CREATE FUNCTION inspect_pieces(job_id uuid) RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE shop uuid:=fv.store_id(); j fv.counter_job; op uuid; rev bigint; p uuid; line jsonb;
BEGIN
 PERFORM fv.counter_lock();
 SELECT * INTO j FROM fv.counter_job WHERE store_id=shop AND id=job_id AND actor=fv.actor_id()
 AND state='prepared' AND kind IN ('hold','release','write_off') FOR UPDATE;
 IF NOT FOUND OR (j.kind<>'hold' AND fv.staff_role()<>'owner') THEN RAISE insufficient_privilege; END IF;
 IF j.reason IS NULL OR length(btrim(j.reason)) NOT BETWEEN 1 AND 160 THEN RAISE invalid_parameter_value; END IF;
 UPDATE fv.store SET stock_revision=stock_revision+1 WHERE id=shop RETURNING stock_revision INTO rev;
 INSERT INTO fv.stock_operation(store_id,actor_id,operation,request_key,payload,stock_revision)
 VALUES(shop,j.actor,j.kind,j.id,jsonb_build_object('sale',j.original_sale,'reason',j.reason,
 'tags',(SELECT jsonb_agg(x->>'tag') FROM jsonb_array_elements(j.items) x)),rev) RETURNING id INTO op;
 FOR line IN SELECT * FROM jsonb_array_elements(j.items) LOOP
   SELECT id INTO p FROM fv.piece WHERE store_id=shop AND sale_id=j.original_sale AND tag=line->>'tag' FOR UPDATE;
   IF NOT FOUND THEN RAISE EXCEPTION 'piece_unavailable'; END IF;
   INSERT INTO fv.stock_event VALUES(shop,op,p);
   IF j.kind='hold' THEN
     INSERT INTO fv.inspection(store_id,piece_id,sale,hold_id,state) VALUES(shop,p,j.original_sale,op,'hold');
   ELSE
     UPDATE fv.inspection SET decision=op,state=j.kind WHERE store_id=shop AND piece_id=p AND sale=j.original_sale AND state='hold';
     IF NOT FOUND THEN RAISE EXCEPTION 'piece_unavailable'; END IF;
     IF j.kind='release' THEN UPDATE fv.piece SET sale_id=NULL WHERE store_id=shop AND id=p; END IF;
   END IF;
 END LOOP;
 RETURN op;
END $$;
REVOKE ALL ON FUNCTION counter_lock(boolean),protect_inspection(),inspect_pieces(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION counter_lock(boolean),inspect_pieces(uuid) TO fv_backend;
COMMIT;
