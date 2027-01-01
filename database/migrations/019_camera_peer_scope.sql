-- Camera ranking considers all published neighbours, even before receipt or after sale.
BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

CREATE OR REPLACE VIEW confirmed_item AS
SELECT o.store_id,o.shortlist_id,
       i.outfit_id::text || '/' || i.variant_id::text || '/' || i.edition_revision::text AS item_key
FROM outfit o JOIN look_item i ON (i.store_id,i.outfit_id)=(o.store_id,o.id)
JOIN shortlist ranked ON (ranked.store_id,ranked.id)=(o.store_id,o.shortlist_id)
JOIN current_chart c ON (c.store_id,c.variant_id,c.revision,c.review_id)
    =(i.store_id,i.variant_id,i.edition_revision,i.chart_reviews[1])
JOIN edition chosen ON (chosen.store_id,chosen.variant_id,chosen.revision)
    =(c.store_id,c.variant_id,c.revision)
WHERE i.fit_status='chart_match' AND NOT EXISTS (
    -- Preserve the withdrawal rule even for a previously excluded, now sold size.
    SELECT FROM unnest(i.chart_reviews) AS required(id)
    WHERE NOT EXISTS (SELECT FROM current_chart other
                      JOIN edition source ON (source.store_id,source.variant_id,source.revision)
                          =(other.store_id,other.variant_id,other.revision)
                      WHERE other.store_id=i.store_id AND other.review_id=required.id
                        AND (source.size_market,source.size_system)
                            =(chosen.size_market,chosen.size_system))
) AND NOT EXISTS (
    -- Mirror rank's selection and size_group. No access to shopper inputs is
    -- needed. An unexamined size requires fresh ranking, even if now reviewed.
    SELECT FROM edition peer
    WHERE (peer.store_id,peer.collection,peer.category,peer.garment_type,
           peer.brand,peer.style_id,peer.colour)
        = (chosen.store_id,chosen.collection,chosen.category,chosen.garment_type,
           chosen.brand,chosen.style_id,chosen.colour)
      AND peer.published_at IS NOT NULL AND peer.retired_at IS NULL
      AND peer.variant_id<>chosen.variant_id
      AND (ranked.rules_version='camera-chart-v1' OR EXISTS (SELECT FROM piece p WHERE (p.store_id,p.variant_id)
                  =(peer.store_id,peer.variant_id) AND p.sale_id IS NULL))
      AND NOT EXISTS (
          SELECT FROM current_chart covered
          WHERE (covered.store_id,covered.variant_id,covered.revision)
              =(peer.store_id,peer.variant_id,peer.revision)
            AND covered.review_id=ANY(i.chart_reviews)
      )
);
COMMIT;

