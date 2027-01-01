-- A variant keeps its inventory identity across corrections. Only advertise
-- stock for the edition and product facts that the shopper actually sees.
BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- Shared by the device query and saved_list. No table access or privilege
-- elevation. Ignore independent presentation fields such as fit and role.
CREATE FUNCTION shows_product(items jsonb, product fv.edition)
RETURNS boolean LANGUAGE sql STABLE STRICT SECURITY INVOKER
SET search_path = pg_catalog, pg_temp AS $$
    SELECT items @> jsonb_build_array(jsonb_build_object(
        'variant_id', product.variant_id, 'revision', product.revision,
        'garment_type', product.garment_type, 'brand', product.brand,
        'colour', product.colour, 'display_code', product.display_code,
        'size_label', product.size_label, 'size_system', product.size_system
    ))
$$;
REVOKE ALL ON FUNCTION shows_product(jsonb,fv.edition) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION shows_product(jsonb,fv.edition) TO fv_backend;

CREATE OR REPLACE FUNCTION saved_list(sid uuid)
RETURNS TABLE(presentation jsonb,stock_revision bigint,available uuid[],confirmed text[])
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
    SELECT s.presentation,st.stock_revision,ARRAY(
        SELECT i.variant_id FROM fv.look_item i
        JOIN fv.outfit o ON (o.store_id,o.id)=(i.store_id,i.outfit_id)
        JOIN fv.edition e ON (e.store_id,e.variant_id,e.revision)
            =(i.store_id,i.variant_id,i.edition_revision)
        WHERE o.store_id=h.store_id AND o.shortlist_id=s.id
          AND e.published_at IS NOT NULL AND e.retired_at IS NULL
          AND fv.shows_product(s.presentation->'looks'->(o.rank-1)->'items', e)
          AND EXISTS(SELECT FROM fv.piece p WHERE p.store_id=i.store_id
            AND p.variant_id=i.variant_id AND p.sale_id IS NULL)),
        ARRAY(SELECT m.item_key FROM fv.confirmed_item m
              WHERE (m.store_id,m.shortlist_id)=(s.store_id,s.id))
    FROM fv.handoff h JOIN fv.shortlist s ON (h.store_id,h.shortlist_id)=(s.store_id,s.id)
    JOIN fv.store st ON st.id=h.store_id
    WHERE current_setting('fv.kind',true)='shopper' AND h.shopper_id=fv.actor_id()
      AND h.saved_at IS NOT NULL AND h.shortlist_id=sid
$$;
COMMIT;
