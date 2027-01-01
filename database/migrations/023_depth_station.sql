-- A profile ID is a single installation revision. Only the owner provisions it.
BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;
CREATE TABLE station_profile (
    store_id uuid NOT NULL,
    device_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    station text NOT NULL CHECK (station ~ '^[1-9][0-9]{0,4}(,[1-9][0-9]{0,4}){4}$'),
    lens text NOT NULL CHECK (length(btrim(lens)) BETWEEN 1 AND 96),
    build text NOT NULL CHECK (length(btrim(build)) BETWEEN 1 AND 96),
    axis_error_mm integer NOT NULL CHECK (axis_error_mm BETWEEN 1 AND 300),
    valid_from timestamptz NOT NULL CHECK (isfinite(valid_from)),
    valid_until timestamptz NOT NULL CHECK (isfinite(valid_until) AND valid_until>valid_from),
    revoked_at timestamptz,
    PRIMARY KEY (store_id,id),
    FOREIGN KEY (store_id,device_id) REFERENCES device
);
CREATE UNIQUE INDEX single_profile ON station_profile(store_id,device_id) WHERE revoked_at IS NULL;
CREATE FUNCTION retire_station_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.revoked_at IS NOT NULL OR NEW.revoked_at IS NULL OR
       (to_jsonb(OLD)-'revoked_at') IS DISTINCT FROM (to_jsonb(NEW)-'revoked_at') THEN
        RAISE EXCEPTION 'retire and issue a new station profile';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER immutable_station BEFORE UPDATE ON station_profile
    FOR EACH ROW EXECUTE FUNCTION retire_station_only();
ALTER TABLE station_profile ENABLE ROW LEVEL SECURITY;
CREATE POLICY installed_here ON station_profile FOR SELECT TO fv_backend USING (
    store_id=(SELECT fv.store_id()) AND device_id=(SELECT fv.actor_id())
    AND (SELECT fv.active_device()) AND (SELECT fv.fitting_api())=2
);
GRANT SELECT ON station_profile TO fv_backend;
ALTER TABLE shortlist ADD COLUMN station_profile uuid,
    ADD FOREIGN KEY (store_id,station_profile) REFERENCES station_profile(store_id,id),
    ADD CHECK ((station_profile IS NOT NULL)=(rules_version='camera-depth-v2'));

-- Both active and saved advice must lose confirmation on expiry or retirement.
CREATE OR REPLACE VIEW confirmed_item AS
SELECT o.store_id,o.shortlist_id,
       i.outfit_id::text || '/' || i.variant_id::text || '/' || i.edition_revision::text AS item_key
FROM outfit o JOIN look_item i ON (i.store_id,i.outfit_id)=(o.store_id,o.id)
JOIN shortlist ranked ON (ranked.store_id,ranked.id)=(o.store_id,o.shortlist_id)
JOIN current_chart c ON (c.store_id,c.variant_id,c.revision,c.review_id)
    =(i.store_id,i.variant_id,i.edition_revision,i.chart_reviews[1])
JOIN edition chosen ON (chosen.store_id,chosen.variant_id,chosen.revision)
    =(c.store_id,c.variant_id,c.revision)
WHERE i.fit_status='chart_match'
AND (ranked.rules_version<>'camera-chart-v1' OR NOT EXISTS (
    SELECT FROM station_profile s JOIN fitting f
        ON (f.store_id,f.device_id)=(s.store_id,s.device_id)
    WHERE (f.store_id,f.id)=(ranked.store_id,ranked.fitting_id)
))
AND (ranked.station_profile IS NULL OR EXISTS (
    SELECT FROM station_profile s JOIN fitting f
        ON (f.store_id,f.device_id)=(s.store_id,s.device_id)
    WHERE (f.store_id,f.id)=(ranked.store_id,ranked.fitting_id)
        AND s.id=ranked.station_profile AND s.revoked_at IS NULL
        AND s.valid_from<=clock_timestamp() AND s.valid_until>clock_timestamp()
)) AND NOT EXISTS (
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
      AND (ranked.rules_version IN ('camera-chart-v1','camera-depth-v2') OR EXISTS (SELECT FROM piece p WHERE (p.store_id,p.variant_id)
                  =(peer.store_id,peer.variant_id) AND p.sale_id IS NULL))
      AND NOT EXISTS (
          SELECT FROM current_chart covered
          WHERE (covered.store_id,covered.variant_id,covered.revision)
              =(peer.store_id,peer.variant_id,peer.revision)
            AND covered.review_id=ANY(i.chart_reviews)
      )
);
COMMIT;

