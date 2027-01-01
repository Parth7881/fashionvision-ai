-- Apply once to a new application database using a migration administrator.
BEGIN;
CREATE ROLE fv_owner NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE ROLE fv_backend NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE SCHEMA fv AUTHORIZATION fv_owner;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;
REVOKE ALL ON SCHEMA fv FROM PUBLIC;
ALTER DEFAULT PRIVILEGES REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
GRANT USAGE ON SCHEMA fv TO fv_backend;

CREATE TABLE store (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL CHECK (btrim(name) <> ''),
    stock_revision bigint NOT NULL DEFAULT 0 CHECK (stock_revision >= 0)
);
CREATE TABLE membership (
    store_id uuid NOT NULL REFERENCES store,
    account_id uuid NOT NULL,
    staff_role text NOT NULL CHECK (staff_role IN ('owner','catalogue_editor','cashier')),
    revoked_at timestamptz,
    PRIMARY KEY (store_id,account_id)
);
CREATE INDEX membership_by_user ON membership(account_id,store_id);
CREATE TABLE device (
    store_id uuid NOT NULL REFERENCES store,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    PRIMARY KEY (store_id,id),
    UNIQUE (id)
);

-- Context belongs to a trusted backend transaction. Never hand this role to clients.
CREATE FUNCTION store_id() RETURNS uuid LANGUAGE sql STABLE AS $$
    SELECT nullif(current_setting('fv.store_id', true),'')::uuid
$$;
CREATE FUNCTION actor_id() RETURNS uuid LANGUAGE sql STABLE AS $$
    SELECT nullif(current_setting('fv.actor_id', true),'')::uuid
$$;
CREATE FUNCTION staff_role() RETURNS text LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, pg_temp AS $$
    SELECT m.staff_role FROM fv.membership m
    WHERE m.store_id = fv.store_id() AND m.account_id = fv.actor_id()
      AND current_setting('fv.kind',true) = 'staff' AND m.revoked_at IS NULL
$$;
CREATE FUNCTION active_device() RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, pg_temp AS $$
    SELECT EXISTS (
        SELECT FROM fv.device d WHERE d.store_id = fv.store_id() AND d.id = fv.actor_id()
          AND current_setting('fv.kind',true) = 'device'
          AND d.revoked_at IS NULL AND d.expires_at > statement_timestamp()
    )
$$;
GRANT EXECUTE ON FUNCTION store_id(), actor_id(), staff_role(), active_device() TO fv_backend;

-- Keep the inventory identity stable as supplier information changes.
CREATE TABLE variant (
    store_id uuid NOT NULL REFERENCES store,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    supplier_key text NOT NULL CHECK (btrim(supplier_key) <> ''),
    PRIMARY KEY (store_id,id),
    UNIQUE (store_id,supplier_key)
);
CREATE TABLE edition (
    store_id uuid NOT NULL,
    variant_id uuid NOT NULL,
    revision integer NOT NULL CHECK (revision > 0),
    style_id text NOT NULL,
    brand text NOT NULL,
    collection text NOT NULL,
    category text NOT NULL,
    garment_type text NOT NULL,
    colour text NOT NULL,
    size_label text NOT NULL,
    size_system text NOT NULL,
    display_code text,
    published_at timestamptz,
    retired_at timestamptz,
    PRIMARY KEY (store_id,variant_id,revision),
    FOREIGN KEY (store_id,variant_id) REFERENCES variant,
    CHECK (retired_at IS NULL OR (published_at IS NOT NULL AND retired_at >= published_at))
);
CREATE UNIQUE INDEX edition_one_live ON edition(store_id,variant_id)
    WHERE published_at IS NOT NULL AND retired_at IS NULL;
CREATE INDEX edition_search ON edition(store_id,collection,category,garment_type)
    WHERE published_at IS NOT NULL AND retired_at IS NULL;

-- Only apply_stock may write the operational ledger under the backend role.
CREATE TABLE stock_operation (
    store_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    actor_id uuid NOT NULL,
    operation text NOT NULL CHECK (operation IN ('receive','sale','return')),
    request_key uuid NOT NULL,
    payload jsonb NOT NULL,
    stock_revision bigint NOT NULL,
    occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (store_id,id),
    FOREIGN KEY (store_id,actor_id) REFERENCES membership,
    UNIQUE (store_id,actor_id,operation,request_key),
    UNIQUE (store_id,stock_revision)
);
CREATE TABLE piece (
    store_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    tag text NOT NULL CHECK (tag <> '' AND tag = btrim(tag)),
    variant_id uuid NOT NULL,
    sale_id uuid,
    PRIMARY KEY (store_id,id),
    UNIQUE (store_id,tag),
    FOREIGN KEY (store_id,variant_id) REFERENCES variant,
    FOREIGN KEY (store_id,sale_id) REFERENCES stock_operation
);
CREATE INDEX piece_variant ON piece(store_id,variant_id);
CREATE INDEX piece_available ON piece(store_id,variant_id) WHERE sale_id IS NULL;
CREATE INDEX piece_sale ON piece(store_id,sale_id) WHERE sale_id IS NOT NULL;
CREATE TABLE stock_event (
    store_id uuid NOT NULL,
    operation_id uuid NOT NULL,
    piece_id uuid NOT NULL,
    PRIMARY KEY (store_id,operation_id,piece_id),
    FOREIGN KEY (store_id,operation_id) REFERENCES stock_operation,
    FOREIGN KEY (store_id,piece_id) REFERENCES piece
);
CREATE INDEX event_history ON stock_event(store_id,piece_id);

ALTER TABLE membership ENABLE ROW LEVEL SECURITY;
ALTER TABLE device ENABLE ROW LEVEL SECURITY;
ALTER TABLE store ENABLE ROW LEVEL SECURITY;
CREATE POLICY current_store ON store FOR SELECT TO fv_backend
    USING (id = (SELECT fv.store_id()) AND
        ((SELECT fv.staff_role()) IS NOT NULL OR (SELECT fv.active_device())));
GRANT SELECT ON store TO fv_backend;

DO $block$
DECLARE rel text;
BEGIN
    FOREACH rel IN ARRAY ARRAY['variant','edition','piece','stock_event','stock_operation'] LOOP
        EXECUTE format('ALTER TABLE fv.%I ENABLE ROW LEVEL SECURITY', rel);
        EXECUTE format('CREATE POLICY staff_read ON fv.%I FOR SELECT TO fv_backend
            USING (store_id = (SELECT fv.store_id()) AND (SELECT fv.staff_role()) IS NOT NULL)', rel);
        EXECUTE format('GRANT SELECT ON fv.%I TO fv_backend', rel);
    END LOOP;
END $block$;
CREATE POLICY phone_edition ON edition FOR SELECT TO fv_backend
    USING (store_id = (SELECT fv.store_id()) AND (SELECT fv.active_device())
           AND published_at IS NOT NULL AND retired_at IS NULL);

-- This owner view explicitly scopes both sides of the join, disclosing no piece tags.
CREATE VIEW available WITH (security_barrier=true) AS
    SELECT e.store_id, e.variant_id, e.revision, count(*) AS quantity
    FROM fv.edition e JOIN fv.piece p USING (store_id,variant_id)
    WHERE e.store_id = (SELECT fv.store_id())
      AND ((SELECT fv.staff_role()) IS NOT NULL OR (SELECT fv.active_device()))
      AND e.published_at IS NOT NULL AND e.retired_at IS NULL AND p.sale_id IS NULL
    GROUP BY e.store_id,e.variant_id,e.revision;
GRANT SELECT ON available TO fv_backend;

-- A short store-row lock serializes that store's stock revision and idempotency check.
-- A multi-piece checkout either commits all its events or rolls back the statement.
CREATE FUNCTION apply_stock(request_key_in uuid, action text, tags text[],
                            received_variant uuid DEFAULT NULL, original_sale uuid DEFAULT NULL)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    shop uuid := fv.store_id();
    actor uuid := fv.actor_id();
    staff text := fv.staff_role();
    ordered_tags text[];
    body jsonb;
    prior fv.stock_operation%ROWTYPE;
    op uuid;
    next_revision bigint;
    tag_value text;
    affected_piece uuid;
BEGIN
    IF staff IS NULL OR NOT (staff = 'owner'
        OR (staff = 'catalogue_editor' AND action = 'receive')
        OR (staff = 'cashier' AND action IN ('sale','return'))) THEN
        RAISE insufficient_privilege USING MESSAGE = 'stock_permission_denied';
    END IF;
    SELECT array_agg(DISTINCT x ORDER BY x) INTO ordered_tags FROM unnest(tags) x;
    IF request_key_in IS NULL OR action IS NULL OR action NOT IN ('receive','sale','return')
       OR tags IS NULL OR cardinality(tags) = 0 OR array_ndims(tags) <> 1
       OR cardinality(tags) <> cardinality(ordered_tags)
       OR EXISTS (SELECT FROM unnest(tags) x WHERE x IS NULL OR x = '' OR x <> btrim(x))
       OR (action = 'receive') <> (received_variant IS NOT NULL)
       OR (action = 'receive' AND cardinality(tags) <> 1)
       OR (action = 'return') <> (original_sale IS NOT NULL) THEN
        RAISE invalid_parameter_value USING MESSAGE = 'invalid_stock_request';
    END IF;
    body := jsonb_build_object('tags',ordered_tags,'variant',received_variant,'sale',original_sale);
    PERFORM 1 FROM fv.store WHERE id = shop FOR UPDATE;
    SELECT * INTO prior FROM fv.stock_operation o
    WHERE o.store_id = shop AND o.actor_id = actor AND o.operation = action
      AND o.request_key = request_key_in;
    IF FOUND THEN
        IF prior.payload IS DISTINCT FROM body THEN
            RAISE invalid_parameter_value USING MESSAGE = 'request_key_reused';
        END IF;
        RETURN prior.id;
    END IF;

    UPDATE fv.store SET stock_revision = stock_revision + 1 WHERE id = shop
      RETURNING stock_revision INTO next_revision;
    INSERT INTO fv.stock_operation(store_id,actor_id,operation,request_key,payload,stock_revision)
      VALUES (shop,actor,action,request_key_in,body,next_revision) RETURNING id INTO op;
    FOREACH tag_value IN ARRAY ordered_tags LOOP
        IF action = 'receive' THEN
            INSERT INTO fv.piece(store_id,tag,variant_id) VALUES (shop,tag_value,received_variant)
              RETURNING id INTO affected_piece;
        ELSIF action = 'sale' THEN
            UPDATE fv.piece SET sale_id = op
            WHERE store_id = shop AND tag = tag_value AND sale_id IS NULL
            RETURNING id INTO affected_piece;
        ELSE
            -- Only an inspected return qualifies for this restocking operation.
            UPDATE fv.piece SET sale_id = NULL
            WHERE store_id = shop AND tag = tag_value AND sale_id = original_sale
            RETURNING id INTO affected_piece;
        END IF;
        IF affected_piece IS NULL THEN
            RAISE EXCEPTION 'piece_unavailable';
        END IF;
        INSERT INTO fv.stock_event(store_id,operation_id,piece_id) VALUES (shop,op,affected_piece);
    END LOOP;
    RETURN op;
END $$;
GRANT EXECUTE ON FUNCTION apply_stock(uuid,text,text[],uuid,uuid) TO fv_backend;
COMMIT;
