BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- Append-only provisioning history. No HTTP client can publish a policy.
CREATE TABLE pairing_review (
    store_id uuid NOT NULL REFERENCES store,
    version bigint GENERATED ALWAYS AS IDENTITY,
    collection text NOT NULL,
    category text NOT NULL,
    shirt uuid NOT NULL,
    shirt_revision integer NOT NULL,
    trousers uuid NOT NULL,
    trousers_revision integer NOT NULL,
    decision text NOT NULL CHECK (decision IN ('approved','excluded','neutral')),
    reviewer uuid NOT NULL,
    decided_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (store_id,version),
    FOREIGN KEY (store_id,shirt,shirt_revision) REFERENCES edition,
    FOREIGN KEY (store_id,trousers,trousers_revision) REFERENCES edition,
    FOREIGN KEY (store_id,reviewer) REFERENCES membership,
    CHECK (shirt <> trousers)
);
CREATE INDEX pairing_scope ON pairing_review
    (store_id,collection,category,shirt,shirt_revision,trousers,trousers_revision,version DESC);
CREATE INDEX pairing_history ON pairing_review
    (store_id,shirt,shirt_revision,trousers,trousers_revision,version DESC);
ALTER TABLE pairing_review ENABLE ROW LEVEL SECURITY;
CREATE POLICY device_pairs ON pairing_review FOR SELECT TO fv_backend
    USING (store_id=(SELECT fv.store_id()) AND (SELECT fv.active_device()));
GRANT SELECT(store_id,version,collection,category,shirt,shirt_revision,
             trousers,trousers_revision,decision) ON pairing_review TO fv_backend;

-- Existing fit-rule identifiers must stay unchanged for live chart checks.
ALTER TABLE shortlist ADD COLUMN pairing_epoch bigint NOT NULL DEFAULT 0 CHECK(pairing_epoch >= 0),
                      ADD COLUMN outfit_version text;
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
      -- An old history entry cannot re-display an outfit excluded since it was saved.
      -- Keep unrelated saved looks accessible across merchandising changes.
      AND NOT EXISTS (
          SELECT FROM fv.outfit o
          JOIN fv.look_item a ON (a.store_id,a.outfit_id)=(o.store_id,o.id)
          JOIN fv.look_item b ON (b.store_id,b.outfit_id)=(o.store_id,o.id)
          WHERE (o.store_id,o.shortlist_id)=(s.store_id,s.id) AND a.variant_id<>b.variant_id
            AND (SELECT pr.decision FROM fv.pairing_review pr
                 WHERE (pr.store_id,pr.shirt,pr.shirt_revision,pr.trousers,pr.trousers_revision)
                    =(s.store_id,a.variant_id,a.edition_revision,b.variant_id,b.edition_revision)
                 ORDER BY pr.version DESC LIMIT 1)='excluded'
      )
$$;
COMMIT;
