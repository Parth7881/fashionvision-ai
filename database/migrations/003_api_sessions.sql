BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- Only a trusted issuer may register an opaque token after verifying identity.
CREATE TABLE api_session (
    digest bytea PRIMARY KEY CHECK (octet_length(digest) = 32),
    kind text NOT NULL CHECK (kind IN ('device','staff','shopper')),
    actor_id uuid NOT NULL,
    store_id uuid REFERENCES store,
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    CHECK ((store_id IS NULL) = (kind = 'shopper'))
);
CREATE INDEX sessions_by_actor ON api_session(store_id,kind,actor_id);
ALTER TABLE api_session ENABLE ROW LEVEL SECURITY;
CREATE FUNCTION lookup_session(token_digest bytea)
RETURNS TABLE(kind text, actor_id uuid, store_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
    SELECT s.kind,s.actor_id,s.store_id FROM fv.api_session s
    WHERE s.digest = token_digest AND s.revoked_at IS NULL AND s.expires_at > statement_timestamp()
$$;
GRANT EXECUTE ON FUNCTION lookup_session(bytea) TO fv_backend;

-- Retain a minimal request record even after the device loses fitting access.
CREATE TABLE fitting_request (
    store_id uuid NOT NULL DEFAULT fv.store_id(),
    device_id uuid NOT NULL DEFAULT fv.actor_id(),
    request_key uuid NOT NULL,
    fitting_id uuid NOT NULL,
    request_digest bytea NOT NULL,
    PRIMARY KEY (store_id,device_id,request_key),
    FOREIGN KEY (store_id,device_id) REFERENCES device,
    FOREIGN KEY (store_id,fitting_id) REFERENCES fitting
);
CREATE INDEX request_by_fitting ON fitting_request(store_id,fitting_id);
ALTER TABLE fitting_request ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_request ON fitting_request TO fv_backend
    USING (store_id = (SELECT fv.store_id()) AND device_id = (SELECT fv.actor_id())
           AND (SELECT fv.active_device()));
GRANT SELECT,INSERT ON fitting_request TO fv_backend;

ALTER TABLE shortlist ADD COLUMN request_digest bytea,
    ADD COLUMN catalogue_revision text,
    ADD COLUMN presentation jsonb CHECK(jsonb_typeof(presentation)='object');

CREATE TABLE sale_link (
    store_id uuid NOT NULL DEFAULT fv.store_id(),
    sale_id uuid NOT NULL,
    fitting_id uuid,
    PRIMARY KEY(store_id,sale_id),
    FOREIGN KEY (store_id,sale_id) REFERENCES stock_operation,
    FOREIGN KEY (store_id,fitting_id) REFERENCES fitting
);
CREATE INDEX sales_by_fitting ON sale_link(store_id,fitting_id);
ALTER TABLE sale_link ENABLE ROW LEVEL SECURITY;
CREATE POLICY sales_for_staff ON sale_link TO fv_backend USING (
    store_id = (SELECT fv.store_id()) AND (SELECT fv.staff_role()) IN ('owner','cashier'));
GRANT SELECT,INSERT ON sale_link TO fv_backend;
COMMIT;
