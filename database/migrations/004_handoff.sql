BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- Issued token and browser secret are independent. Only digests are stored.
CREATE TABLE handoff (
    digest bytea PRIMARY KEY CHECK (octet_length(digest)=32),
    store_id uuid NOT NULL,
    shortlist_id uuid NOT NULL,
    expires_at timestamptz NOT NULL,
    cancelled_at timestamptz,
    browser_digest bytea UNIQUE CHECK (octet_length(browser_digest)=32),
    reserved_until timestamptz,
    shopper_id uuid,
    saved_at timestamptz,
    CHECK ((browser_digest IS NULL)=(reserved_until IS NULL)),
    CHECK ((shopper_id IS NULL)=(saved_at IS NULL)),
    CHECK (shopper_id IS NULL OR (browser_digest IS NOT NULL AND cancelled_at IS NULL)),
    FOREIGN KEY(store_id,shortlist_id) REFERENCES shortlist
);
ALTER TABLE handoff ENABLE ROW LEVEL SECURITY;
CREATE INDEX handoff_by_list ON handoff(store_id,shortlist_id);
CREATE UNIQUE INDEX one_handoff ON handoff(store_id,shortlist_id) WHERE cancelled_at IS NULL;
CREATE INDEX shopper_history ON handoff(shopper_id,saved_at DESC) WHERE shopper_id IS NOT NULL;

CREATE FUNCTION issue_handoff(sid uuid, token_hash bytea) RETURNS timestamptz
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE deadline timestamptz;
BEGIN
    -- Caller serializes requests from this device in the same DB transaction.
    IF NOT EXISTS (
        SELECT FROM fv.shortlist s JOIN fv.fitting f ON (s.store_id,s.fitting_id)=(f.store_id,f.id)
        WHERE s.store_id=fv.store_id() AND s.id=sid AND f.device_id=fv.actor_id()
          AND fv.active_device() AND f.revision=s.revision AND f.ended_at IS NULL
          AND jsonb_array_length(s.presentation->'looks')>0
    ) THEN RAISE EXCEPTION 'handoff_unavailable'; END IF;

    SELECT expires_at INTO deadline FROM fv.handoff
      WHERE digest=token_hash AND store_id=fv.store_id() AND shortlist_id=sid;
    IF FOUND THEN
        IF NOT EXISTS (SELECT FROM fv.handoff WHERE digest=token_hash AND cancelled_at IS NULL
                       AND browser_digest IS NULL AND expires_at>clock_timestamp())
          THEN RAISE EXCEPTION 'handoff_unavailable'; END IF;
        RETURN deadline;
    END IF;
    UPDATE fv.handoff SET cancelled_at=clock_timestamp()
      WHERE store_id=fv.store_id() AND shortlist_id=sid AND cancelled_at IS NULL
        AND shopper_id IS NULL AND (browser_digest IS NULL OR reserved_until<=clock_timestamp());
    IF EXISTS (SELECT FROM fv.handoff WHERE store_id=fv.store_id() AND shortlist_id=sid
                 AND cancelled_at IS NULL) THEN RAISE EXCEPTION 'handoff_unavailable'; END IF;
    deadline := clock_timestamp()+interval '60 seconds';
    INSERT INTO fv.handoff(digest,store_id,shortlist_id,expires_at)
        VALUES (token_hash,fv.store_id(),sid,deadline);
    RETURN deadline;
END $$;

CREATE FUNCTION cancel_unused() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
    UPDATE fv.handoff h SET cancelled_at=clock_timestamp() FROM fv.shortlist s
    WHERE (h.store_id,h.shortlist_id)=(s.store_id,s.id) AND s.store_id=OLD.store_id
        AND s.fitting_id=OLD.id AND s.revision=OLD.revision
        AND h.cancelled_at IS NULL AND h.browser_digest IS NULL;
    RETURN NEW;
END $$;
CREATE TRIGGER fitting_exit AFTER UPDATE OF ended_at,revision ON fitting
FOR EACH ROW EXECUTE FUNCTION cancel_unused();

CREATE FUNCTION reserve_claim(token_hash bytea, browser_hash bytea) RETURNS boolean
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
    UPDATE fv.handoff SET browser_digest=browser_hash,
        reserved_until=coalesce(reserved_until,clock_timestamp()+interval '10 minutes')
      WHERE digest=token_hash AND cancelled_at IS NULL AND shopper_id IS NULL
        AND ((browser_digest IS NULL AND expires_at>clock_timestamp())
          OR (browser_digest=browser_hash AND reserved_until>clock_timestamp()))
      RETURNING true
$$;
CREATE FUNCTION complete_claim(browser_hash bytea) RETURNS uuid
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
    UPDATE fv.handoff SET shopper_id=fv.actor_id(),saved_at=coalesce(saved_at,clock_timestamp())
      WHERE current_setting('fv.kind',true)='shopper' AND fv.actor_id() IS NOT NULL
        AND browser_digest=browser_hash AND cancelled_at IS NULL AND reserved_until>clock_timestamp()
        AND (shopper_id IS NULL OR shopper_id=fv.actor_id())
      RETURNING shortlist_id
$$;
CREATE FUNCTION saved_ids() RETURNS SETOF uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
    SELECT shortlist_id FROM fv.handoff WHERE current_setting('fv.kind',true)='shopper'
      AND shopper_id=fv.actor_id() AND saved_at IS NOT NULL ORDER BY saved_at DESC,shortlist_id
$$;
-- Resolve the store from the original list. No caller-supplied store or arbitrary media path.
CREATE FUNCTION saved_list(sid uuid)
RETURNS TABLE(presentation jsonb,stock_revision bigint,available uuid[])
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
    SELECT s.presentation,st.stock_revision,ARRAY(
        SELECT i.variant_id FROM fv.look_item i
        JOIN fv.outfit o ON (o.store_id,o.id)=(i.store_id,i.outfit_id)
        WHERE o.store_id=h.store_id AND o.shortlist_id=s.id
          AND EXISTS(SELECT FROM fv.piece p WHERE p.store_id=i.store_id
            AND p.variant_id=i.variant_id AND p.sale_id IS NULL)
          AND EXISTS(SELECT FROM fv.edition e WHERE e.store_id=i.store_id
            AND e.variant_id=i.variant_id AND e.published_at IS NOT NULL AND e.retired_at IS NULL))
    FROM fv.handoff h JOIN fv.shortlist s ON (h.store_id,h.shortlist_id)=(s.store_id,s.id)
    JOIN fv.store st ON st.id=h.store_id
    WHERE current_setting('fv.kind',true)='shopper' AND h.shopper_id=fv.actor_id()
      AND h.saved_at IS NOT NULL AND h.shortlist_id=sid
$$;
GRANT EXECUTE ON FUNCTION issue_handoff(uuid,bytea),reserve_claim(bytea,bytea),complete_claim(bytea),
    saved_ids(),saved_list(uuid) TO fv_backend;
COMMIT;
