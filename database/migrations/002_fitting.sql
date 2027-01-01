BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

CREATE TABLE chart_value (
    store_id uuid NOT NULL,
    variant_id uuid NOT NULL,
    revision integer NOT NULL,
    dimension text NOT NULL CHECK (dimension <> ''),
    landmark text NOT NULL CHECK (landmark <> ''),
    basis text NOT NULL CHECK (basis IN ('body','garment','garment_flat')),
    source_unit text NOT NULL CHECK (source_unit <> ''),
    source_value text NOT NULL CHECK (source_value <> ''),
    min_cm numeric(9,3) NOT NULL,
    max_cm numeric(9,3) NOT NULL,
    source_ref text NOT NULL CHECK (source_ref <> ''),
    PRIMARY KEY (store_id,variant_id,revision,dimension,landmark,basis),
    FOREIGN KEY (store_id,variant_id,revision) REFERENCES edition,
    CHECK (min_cm > 0 AND max_cm >= min_cm AND max_cm <> 'NaN'::numeric)
);
ALTER TABLE chart_value ENABLE ROW LEVEL SECURITY;
CREATE POLICY visible_edition ON chart_value FOR SELECT TO fv_backend
    USING (EXISTS (SELECT FROM fv.edition e WHERE
        (e.store_id,e.variant_id,e.revision) =
        (chart_value.store_id,chart_value.variant_id,chart_value.revision)));
GRANT SELECT ON chart_value TO fv_backend;

CREATE TABLE fitting (
    store_id uuid NOT NULL DEFAULT fv.store_id(),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    device_id uuid NOT NULL DEFAULT fv.actor_id(),
    revision integer NOT NULL DEFAULT 1 CHECK (revision > 0),
    collection text NOT NULL CHECK (btrim(collection) <> ''),
    category text NOT NULL CHECK (btrim(category) <> ''),
    requested_type text NOT NULL CHECK (btrim(requested_type) <> ''),
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    ended_at timestamptz,
    PRIMARY KEY (store_id,id),
    FOREIGN KEY (store_id,device_id) REFERENCES device
);
CREATE UNIQUE INDEX one_active_per_device ON fitting(store_id,device_id) WHERE ended_at IS NULL;
CREATE INDEX device_history ON fitting(store_id,device_id,started_at);
ALTER TABLE fitting ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_active ON fitting TO fv_backend
    USING (store_id = (SELECT fv.store_id()) AND device_id = (SELECT fv.actor_id())
           AND (SELECT fv.active_device()) AND ended_at IS NULL);
GRANT SELECT, INSERT (collection,category,requested_type) ON fitting TO fv_backend;

CREATE FUNCTION revise_fitting(f_id uuid, expected integer, new_collection text,
                               new_category text, new_type text)
RETURNS integer LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE new_revision integer;
BEGIN
    UPDATE fv.fitting SET revision = revision + 1, collection = new_collection,
        category = new_category, requested_type = new_type
    WHERE store_id = fv.store_id() AND device_id = fv.actor_id() AND fv.active_device()
        AND id = f_id AND revision = expected AND ended_at IS NULL
    RETURNING revision INTO new_revision;
    IF NOT FOUND THEN RAISE EXCEPTION 'fitting_unavailable'; END IF;
    RETURN new_revision;
END $$;
CREATE FUNCTION finish_fitting(f_id uuid, expected integer)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    UPDATE fv.fitting SET ended_at = coalesce(ended_at,clock_timestamp())
    WHERE store_id = fv.store_id() AND device_id = fv.actor_id() AND fv.active_device()
        AND id = f_id AND revision = expected;
    IF NOT FOUND THEN RAISE EXCEPTION 'fitting_unavailable'; END IF;
END $$;
GRANT EXECUTE ON FUNCTION revise_fitting(uuid,integer,text,text,text), finish_fitting(uuid,integer)
    TO fv_backend;

CREATE TABLE observation (
    store_id uuid NOT NULL DEFAULT fv.store_id(),
    fitting_id uuid NOT NULL,
    revision integer NOT NULL CHECK (revision > 0),
    dimension text NOT NULL CHECK (btrim(dimension) <> ''),
    source text NOT NULL CHECK (source IN ('label','manual','photo')),
    size_label text,
    size_system text,
    amount numeric(9,3),
    unit text,
    evidence jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(evidence)='object'),
    PRIMARY KEY (store_id,fitting_id,revision,dimension,source),
    FOREIGN KEY (store_id,fitting_id) REFERENCES fitting,
    CHECK (CASE WHEN source = 'label' THEN
        size_label IS NOT NULL AND btrim(size_label) <> '' AND size_system IS NOT NULL
        AND btrim(size_system) <> '' AND amount IS NULL AND unit IS NULL
    ELSE
        size_label IS NULL AND size_system IS NULL AND amount IS NOT NULL
        AND amount > 0 AND amount <> 'NaN'::numeric AND unit IS NOT NULL AND unit IN ('cm','in')
    END)
);

CREATE TABLE shortlist (
    store_id uuid NOT NULL DEFAULT fv.store_id(),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    fitting_id uuid NOT NULL,
    revision integer NOT NULL CHECK (revision > 0),
    rules_version text NOT NULL CHECK (rules_version <> ''),
    stock_revision bigint NOT NULL CHECK (stock_revision >= 0),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (store_id,id),
    UNIQUE (store_id,fitting_id,revision),
    FOREIGN KEY (store_id,fitting_id) REFERENCES fitting
);
CREATE TABLE outfit (
    store_id uuid NOT NULL DEFAULT fv.store_id(),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    shortlist_id uuid NOT NULL,
    rank smallint NOT NULL CHECK (rank BETWEEN 1 AND 10),
    PRIMARY KEY (store_id,id),
    UNIQUE (store_id,shortlist_id,rank),
    FOREIGN KEY (store_id,shortlist_id) REFERENCES shortlist
);
CREATE TABLE look_item (
    store_id uuid NOT NULL DEFAULT fv.store_id(),
    outfit_id uuid NOT NULL,
    variant_id uuid NOT NULL,
    edition_revision integer NOT NULL,
    item_role text NOT NULL CHECK (item_role IN ('requested','suggested','set')),
    fit_status text NOT NULL CHECK (fit_status IN ('chart_match','label_match','estimated','fit_unconfirmed')),
    evidence jsonb NOT NULL CHECK (jsonb_typeof(evidence)='object'),
    available_at_ranking boolean NOT NULL,
    PRIMARY KEY (store_id,outfit_id,variant_id),
    FOREIGN KEY (store_id,outfit_id) REFERENCES outfit,
    FOREIGN KEY (store_id,variant_id,edition_revision) REFERENCES edition
);
CREATE INDEX look_variant ON look_item(store_id,variant_id,edition_revision);

-- Parent visibility propagates down the graph under the caller's role.
-- Closing or revising the fitting hides prior measurements and all linked looks.
ALTER TABLE observation ENABLE ROW LEVEL SECURITY;
ALTER TABLE shortlist ENABLE ROW LEVEL SECURITY;
ALTER TABLE outfit ENABLE ROW LEVEL SECURITY;
ALTER TABLE look_item ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_observation ON observation TO fv_backend
    USING (EXISTS (SELECT FROM fv.fitting f WHERE (f.store_id,f.id,f.revision)
        = (observation.store_id,observation.fitting_id,observation.revision)));
CREATE POLICY own_shortlist ON shortlist TO fv_backend
    USING (EXISTS (SELECT FROM fv.fitting f WHERE (f.store_id,f.id,f.revision)
        = (shortlist.store_id,shortlist.fitting_id,shortlist.revision)));
CREATE POLICY own_outfit ON outfit TO fv_backend
    USING (EXISTS (SELECT FROM fv.shortlist s WHERE (s.store_id,s.id)
        = (outfit.store_id,outfit.shortlist_id)));
CREATE POLICY own_items ON look_item FOR SELECT TO fv_backend
    USING (EXISTS (SELECT FROM fv.outfit o WHERE (o.store_id,o.id)
        = (look_item.store_id,look_item.outfit_id)));
-- Availability gates new recommendations. Later sales do not erase history.
CREATE POLICY live_item ON look_item FOR INSERT TO fv_backend
    WITH CHECK (available_at_ranking
        AND EXISTS (SELECT FROM fv.outfit o WHERE (o.store_id,o.id)
            = (look_item.store_id,look_item.outfit_id))
        AND EXISTS (SELECT FROM fv.available a WHERE (a.store_id,a.variant_id,a.revision)
            = (look_item.store_id,look_item.variant_id,look_item.edition_revision)));
GRANT SELECT, INSERT ON observation, shortlist, outfit, look_item TO fv_backend;
COMMIT;
