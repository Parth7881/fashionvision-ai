-- Preserve the original decision. Check its dependencies each time it is shown.
BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- Element one is the selected review, followed by the other stocked sizes
-- whose reviewed ranges excluded them. Legacy rows have no attestation.
ALTER TABLE look_item ADD COLUMN chart_reviews uuid[]
    CHECK (chart_reviews IS NULL OR
        (fit_status='chart_match' AND cardinality(chart_reviews)>0
         AND array_ndims(chart_reviews)=1 AND array_lower(chart_reviews,1)=1
         AND array_position(chart_reviews,NULL) IS NULL));

-- Private common predicate for ranking, saved history and the active device.
CREATE VIEW current_chart AS
SELECT c.store_id,c.variant_id,c.revision,r.id AS review_id,
       c.min_cm,c.max_cm,c.source_unit,c.source_value,c.source_ref
FROM chart_candidate c JOIN chart_review r USING (store_id,variant_id,revision)
WHERE c.published_at IS NOT NULL AND r.revoked_at IS NULL
  AND (r.evidence,r.min_cm,r.max_cm)=(c.evidence,c.min_cm,c.max_cm);

CREATE OR REPLACE VIEW reviewed_body_chart WITH (security_barrier=true) AS
SELECT * FROM current_chart
WHERE store_id=(SELECT fv.store_id())
  AND ((SELECT fv.active_device()) OR (SELECT fv.staff_role()) IS NOT NULL);

-- Only the owner can use this view directly. Never infer a past approval
-- from today's chart, even if its bounds and label happen to be identical.
CREATE VIEW confirmed_item AS
SELECT o.store_id,o.shortlist_id,
       i.outfit_id::text || '/' || i.variant_id::text || '/' || i.edition_revision::text AS item_key
FROM outfit o JOIN look_item i ON (i.store_id,i.outfit_id)=(o.store_id,o.id)
JOIN current_chart c ON (c.store_id,c.variant_id,c.revision,c.review_id)
    =(i.store_id,i.variant_id,i.edition_revision,i.chart_reviews[1])
WHERE i.fit_status='chart_match' AND NOT EXISTS (
    SELECT FROM unnest(i.chart_reviews) AS required(id)
    WHERE NOT EXISTS (SELECT FROM current_chart other
                      WHERE other.store_id=i.store_id AND other.review_id=required.id)
);

CREATE VIEW device_confirmed_item WITH (security_barrier=true) AS
SELECT m.* FROM confirmed_item m JOIN shortlist s
  ON (s.store_id,s.id)=(m.store_id,m.shortlist_id)
JOIN fitting f ON (f.store_id,f.id,f.revision)=(s.store_id,s.fitting_id,s.revision)
WHERE f.store_id=(SELECT fv.store_id()) AND f.device_id=(SELECT fv.actor_id())
  AND (SELECT fv.active_device()) AND f.ended_at IS NULL
  AND f.api_version=(SELECT fv.fitting_api()) AND (f.api_version=1 OR f.show_on_device);
GRANT SELECT ON device_confirmed_item TO fv_backend;

-- Keep the original shopper ownership check and live stock calculation.
-- Changing the return type requires replacing the function in this transaction.
DROP FUNCTION saved_list(uuid);
CREATE FUNCTION saved_list(sid uuid)
RETURNS TABLE(presentation jsonb,stock_revision bigint,available uuid[],confirmed text[])
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
    SELECT s.presentation,st.stock_revision,ARRAY(
        SELECT i.variant_id FROM fv.look_item i
        JOIN fv.outfit o ON (o.store_id,o.id)=(i.store_id,i.outfit_id)
        WHERE o.store_id=h.store_id AND o.shortlist_id=s.id
          AND EXISTS(SELECT FROM fv.piece p WHERE p.store_id=i.store_id
            AND p.variant_id=i.variant_id AND p.sale_id IS NULL)
          AND EXISTS(SELECT FROM fv.edition e WHERE e.store_id=i.store_id
            AND e.variant_id=i.variant_id AND e.published_at IS NOT NULL AND e.retired_at IS NULL)),
        ARRAY(SELECT m.item_key FROM fv.confirmed_item m
              WHERE (m.store_id,m.shortlist_id)=(s.store_id,s.id))
    FROM fv.handoff h JOIN fv.shortlist s ON (h.store_id,h.shortlist_id)=(s.store_id,s.id)
    JOIN fv.store st ON st.id=h.store_id
    WHERE current_setting('fv.kind',true)='shopper' AND h.shopper_id=fv.actor_id()
      AND h.saved_at IS NOT NULL AND h.shortlist_id=sid
$$;
REVOKE ALL ON FUNCTION saved_list(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION saved_list(uuid) TO fv_backend;
COMMIT;
