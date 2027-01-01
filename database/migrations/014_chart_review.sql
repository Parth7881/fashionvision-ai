-- No legacy chart is implicitly trusted. Approvals are provisioned offline.
BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

ALTER TABLE edition ADD COLUMN size_market text
    CHECK (size_market ~ '^[A-Z][A-Z0-9_-]{1,15}$');

-- One supported body measurement per edition in the manual pilot.
-- Keep the supplier key and review identities private to provisioning.
CREATE VIEW chart_candidate AS
SELECT e.store_id, e.variant_id, e.revision, e.published_at,
       c.min_cm, c.max_cm, c.source_unit, c.source_value, c.source_ref,
       jsonb_build_object(
           'supplier_key', v.supplier_key, 'brand', e.brand, 'style_id', e.style_id,
           'collection', e.collection, 'category', e.category, 'colour', e.colour,
           'garment_type', e.garment_type, 'size_label', e.size_label,
           'size_system', e.size_system, 'size_market', e.size_market,
           'dimension', c.dimension, 'landmark', c.landmark, 'basis', c.basis,
           'source_unit', c.source_unit, 'source_value', c.source_value,
           'source_ref', c.source_ref
       ) AS evidence
FROM edition e JOIN variant v ON (v.store_id,v.id)=(e.store_id,e.variant_id)
JOIN chart_value c ON (c.store_id,c.variant_id,c.revision)=(e.store_id,e.variant_id,e.revision)
WHERE e.retired_at IS NULL AND e.size_market IS NOT NULL AND c.basis='body'
  AND (e.garment_type,c.dimension,c.landmark) IN
      (('shirt','chest','underarm'),('trousers','waist','waistline'));

CREATE TABLE chart_review (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    store_id uuid NOT NULL,
    variant_id uuid NOT NULL,
    revision integer NOT NULL,
    evidence jsonb NOT NULL CHECK (jsonb_typeof(evidence)='object'),
    min_cm numeric(9,3) NOT NULL,
    max_cm numeric(9,3) NOT NULL,
    reviewed_by uuid NOT NULL,
    reviewed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    revoked_by uuid,
    revoked_at timestamptz,
    FOREIGN KEY (store_id,variant_id,revision) REFERENCES edition,
    FOREIGN KEY (store_id,reviewed_by) REFERENCES membership,
    FOREIGN KEY (store_id,revoked_by) REFERENCES membership,
    CHECK ((revoked_by IS NULL) = (revoked_at IS NULL))
);
CREATE UNIQUE INDEX chart_one_review ON chart_review(store_id,variant_id,revision)
    WHERE revoked_at IS NULL;
ALTER TABLE chart_review ENABLE ROW LEVEL SECURITY;

-- Like available, this owner view must enforce its own scope.
CREATE VIEW reviewed_body_chart WITH (security_barrier=true) AS
SELECT c.store_id, c.variant_id, c.revision, r.id AS review_id,
       c.min_cm, c.max_cm, c.source_unit, c.source_value, c.source_ref
FROM chart_candidate c JOIN chart_review r USING (store_id,variant_id,revision)
WHERE c.store_id=(SELECT fv.store_id())
  AND ((SELECT fv.active_device()) OR (SELECT fv.staff_role()) IS NOT NULL)
  AND c.published_at IS NOT NULL AND r.revoked_at IS NULL
  AND (r.evidence,r.min_cm,r.max_cm)=(c.evidence,c.min_cm,c.max_cm);
GRANT SELECT ON reviewed_body_chart TO fv_backend;
COMMIT;
