-- Apply with the migration administrator. Audit access is separate from API access.
BEGIN;
CREATE ROLE fv_stock_audit NOLOGIN NOSUPERUSER NOBYPASSRLS;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path=fv,pg_catalog;
GRANT USAGE ON SCHEMA fv TO fv_stock_audit;

CREATE TABLE stock_quarantine(
 store_id uuid PRIMARY KEY REFERENCES store ON DELETE CASCADE,
 observed_at timestamptz NOT NULL DEFAULT statement_timestamp(),
 revision bigint NOT NULL
);

-- Latest event determines availability. Also check the transitions that led to
-- it, the entire receipt (not just one line), and every operation in sequence.
CREATE FUNCTION stock_matches(shop uuid, head bigint) RETURNS boolean
LANGUAGE sql STABLE SET search_path=pg_catalog,pg_temp AS $$
WITH ops AS MATERIALIZED (
 SELECT id,actor_id,request_key,operation,stock_revision,payload FROM fv.stock_operation WHERE store_id=shop
), events AS MATERIALIZED (
 SELECT e.piece_id,o.*,p.tag,p.variant_id,
 lag(o.operation) OVER w AS prior, lag(o.id) OVER w AS previous_id,
 lag(o.payload->>'sale') OVER w AS previous_sale
 FROM ops o JOIN fv.stock_event e ON e.operation_id=o.id AND e.store_id=shop
 JOIN fv.piece p ON p.store_id=e.store_id AND p.id=e.piece_id
 WINDOW w AS (PARTITION BY e.piece_id ORDER BY o.stock_revision)
), latest AS (
 SELECT DISTINCT ON (piece_id) piece_id,
 CASE WHEN operation='sale' THEN id::text
 WHEN operation IN ('hold','write_off') THEN payload->>'sale' END AS expected
 FROM events ORDER BY piece_id, stock_revision DESC
), counts AS (
 SELECT id,count(*) AS n,array_agg(tag ORDER BY tag) AS tags FROM events GROUP BY id
)
SELECT
 (SELECT count(*)=head AND coalesce(min(stock_revision),1)=1
 AND coalesce(max(stock_revision),0)=head FROM ops)
 AND NOT EXISTS(SELECT FROM ops o LEFT JOIN counts c USING(id)
 WHERE c.n IS NULL OR CASE WHEN jsonb_typeof(o.payload->'tags')='array' THEN jsonb_array_length(o.payload->'tags') END IS DISTINCT FROM c.n)
 AND NOT EXISTS(SELECT FROM events e WHERE ((e.payload->'tags') ? e.tag) IS NOT TRUE
 OR (CASE operation
    WHEN 'receive' THEN prior IS NULL
    WHEN 'sale' THEN prior IN ('receive','return','release')
    WHEN 'return' THEN prior='sale' AND previous_id::text=payload->>'sale'
    WHEN 'hold' THEN prior='sale' AND previous_id::text=payload->>'sale'
    ELSE prior='hold' AND previous_sale=payload->>'sale'
 END) IS NOT TRUE
 OR (operation='receive' AND payload->>'variant' IS DISTINCT FROM variant_id::text))
 AND NOT EXISTS(SELECT FROM fv.piece p LEFT JOIN latest l ON l.piece_id=p.id
 WHERE p.store_id=shop AND (l.piece_id IS NULL OR l.expected IS DISTINCT FROM p.sale_id::text))

 AND NOT EXISTS (
 SELECT FROM fv.counter_job j LEFT JOIN ops o ON o.id=j.operation_id LEFT JOIN counts c ON c.id=o.id
 WHERE j.store_id=shop AND j.state IN ('committed','closed')
 AND (o.id IS NULL OR o.operation<>j.kind OR j.actor<>o.actor_id OR j.id<>o.request_key
 OR j.original_sale::text IS DISTINCT FROM o.payload->>'sale'
 OR ARRAY(SELECT line->>'tag' FROM jsonb_array_elements(j.items) line ORDER BY 1)
 IS DISTINCT FROM c.tags))
$$;

CREATE FUNCTION stock_clear() RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
 SELECT NOT EXISTS(SELECT FROM fv.stock_quarantine WHERE store_id=fv.store_id())
$$;
CREATE FUNCTION current_stock_matches() RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
 SELECT CASE WHEN fv.staff_role() IS NOT NULL AND fv.stock_clear()
 THEN fv.stock_matches(id,stock_revision) ELSE false END FROM fv.store WHERE id=fv.store_id()
$$;
GRANT EXECUTE ON FUNCTION stock_clear(),current_stock_matches() TO fv_backend;

-- The scheduled job can only place holds, never approve a correction or release one.
CREATE FUNCTION audit_stock() RETURNS TABLE(checked bigint, held bigint)
 LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
 WITH inspected AS MATERIALIZED (
 SELECT id,stock_revision,fv.stock_matches(id,stock_revision) AS ok FROM fv.store
 ), flagged AS (
 INSERT INTO fv.stock_quarantine(store_id,revision)
 SELECT id,stock_revision FROM inspected WHERE ok IS NOT TRUE
 ON CONFLICT DO NOTHING RETURNING store_id
 )
 SELECT count(*),count(*) FILTER(WHERE ok IS NOT TRUE OR q.store_id IS NOT NULL)
 FROM inspected i LEFT JOIN fv.stock_quarantine q ON q.store_id=i.id
$$;
GRANT EXECUTE ON FUNCTION audit_stock() TO fv_stock_audit;

CREATE FUNCTION prevent_held_stock() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,pg_temp AS $$
BEGIN
 IF EXISTS (SELECT FROM fv.stock_quarantine WHERE store_id=OLD.id) THEN
   RAISE EXCEPTION 'stock_inconsistent';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER stock_guard BEFORE UPDATE OF stock_revision ON store
 FOR EACH ROW EXECUTE FUNCTION prevent_held_stock();

-- Same projection and permissions as 001, except quarantined stock is hidden.
CREATE OR REPLACE VIEW available WITH (security_barrier=true) AS
 SELECT e.store_id,e.variant_id,e.revision,count(*) AS quantity
 FROM fv.edition e JOIN fv.piece p USING (store_id,variant_id)
 WHERE e.store_id=(SELECT fv.store_id()) AND (SELECT fv.stock_clear())
 AND ((SELECT fv.staff_role()) IS NOT NULL OR (SELECT fv.active_device()))
 AND e.published_at IS NOT NULL AND e.retired_at IS NULL AND p.sale_id IS NULL
 GROUP BY e.store_id,e.variant_id,e.revision;
COMMIT;
