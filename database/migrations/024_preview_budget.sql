-- One attempt on the fixed one-output profile consumes one unit, even if
-- submission is ambiguous. Only the owner can allocate or retire a budget.
BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;
CREATE TABLE preview_budget (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    store_id uuid NOT NULL REFERENCES store,
    cap integer NOT NULL CHECK (cap > 0),
    used integer NOT NULL DEFAULT 0 CHECK (used BETWEEN 0 AND cap),
    valid_from timestamptz NOT NULL CHECK (isfinite(valid_from)),
    valid_until timestamptz NOT NULL CHECK (isfinite(valid_until) AND valid_until > valid_from),
    retired_at timestamptz
);
CREATE UNIQUE INDEX preview_one_budget ON preview_budget(store_id) WHERE retired_at IS NULL;
CREATE TABLE preview_attempt (
    ticket uuid PRIMARY KEY,
    budget_id uuid NOT NULL REFERENCES preview_budget,
    reserved_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    provider_digest bytea UNIQUE CHECK (octet_length(provider_digest)=32),
    acknowledged_at timestamptz,
    CHECK ((acknowledged_at IS NULL) = (provider_digest IS NULL)),
    settlement text CHECK (settlement IN ('charged','no_charge')),
    evidence_digest bytea CHECK (octet_length(evidence_digest)=32),
    settled_at timestamptz,
    CHECK ((settlement IS NULL) = (settled_at IS NULL) AND
           (settlement IS NULL) = (evidence_digest IS NULL))
);
CREATE INDEX preview_by_budget ON preview_attempt(budget_id);
-- No fitting, photo, request key, device ID or raw prediction ID in the ledger.
ALTER TABLE preview_job ADD COLUMN ticket uuid REFERENCES preview_attempt,
    ADD COLUMN dispatch_until timestamptz;
REVOKE ALL ON preview_budget,preview_attempt FROM PUBLIC,fv_backend;

CREATE FUNCTION charge_preview_attempt() RETURNS trigger LANGUAGE plpgsql
SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    budget uuid;
    cutoff timestamptz;
BEGIN
    IF OLD.ticket IS NOT NULL OR OLD.store_id IS DISTINCT FROM fv.store_id()
       OR OLD.device_id IS DISTINCT FROM fv.actor_id()
       OR fv.active_device() IS NOT TRUE OR fv.fitting_api() IS DISTINCT FROM 2 THEN
        RAISE insufficient_privilege;
    END IF;
    -- Lock before checking the clock. A different device can win the last slot.
    SELECT id,least(valid_until,NEW.due,NEW.deadline) INTO budget,cutoff
      FROM fv.preview_budget WHERE store_id=OLD.store_id AND retired_at IS NULL FOR UPDATE;
    UPDATE fv.preview_budget SET used=used+1 WHERE id=budget AND used<cap
      AND retired_at IS NULL AND valid_from<=clock_timestamp() AND clock_timestamp()<cutoff;
    IF NOT FOUND THEN
        -- Even an older worker that checks only UPDATE ... RETURNING must
        -- get no lease and make no network request.
        RETURN NULL;
    END IF;
    NEW.ticket:=gen_random_uuid();
    NEW.dispatch_until:=cutoff;
    INSERT INTO fv.preview_attempt(ticket,budget_id) VALUES (NEW.ticket,budget);
    RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION charge_preview_attempt() FROM PUBLIC;
CREATE TRIGGER charge_preview BEFORE UPDATE OF state ON preview_job
    FOR EACH ROW WHEN (OLD.state='queued' AND NEW.state='unknown')
    EXECUTE FUNCTION charge_preview_attempt();

-- A fresh, unpredictable ticket is returned only to the dispatching worker.
-- Late receipts remain recordable after the display and its job disappear.
CREATE FUNCTION acknowledge_preview(p_ticket uuid,p_digest bytea) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
    IF p_digest IS NULL OR octet_length(p_digest)<>32 THEN RETURN false; END IF;
    UPDATE fv.preview_attempt SET provider_digest=p_digest, acknowledged_at=clock_timestamp()
      WHERE ticket=p_ticket AND provider_digest IS NULL AND settled_at IS NULL;
    RETURN FOUND;
EXCEPTION WHEN unique_violation THEN RETURN false;
END $$;
REVOKE ALL ON FUNCTION acknowledge_preview(uuid,bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION acknowledge_preview(uuid,bytea) TO fv_backend;

-- Owner-only, single-use settlement. A non-charge never replenishes a grant.
CREATE FUNCTION settle_preview(p_ticket uuid,p_result text,p_evidence bytea)
RETURNS boolean LANGUAGE plpgsql SET search_path=pg_catalog,pg_temp AS $$
BEGIN
    UPDATE fv.preview_attempt SET settlement=p_result, evidence_digest=p_evidence,
        settled_at=clock_timestamp()
      WHERE ticket=p_ticket AND settled_at IS NULL;
    RETURN FOUND;
END $$;
REVOKE ALL ON FUNCTION settle_preview(uuid,text,bytea) FROM PUBLIC,fv_backend;
CREATE VIEW preview_accounting AS
SELECT b.store_id,b.id,b.valid_from,b.valid_until,b.retired_at,b.cap,b.used,b.cap-b.used AS unspent,
    count(a.ticket) FILTER (WHERE a.acknowledged_at IS NOT NULL) AS acknowledged,
    count(a.ticket) FILTER (WHERE a.acknowledged_at IS NULL AND a.settlement IS NULL) AS uncertain,
    count(a.ticket) FILTER (WHERE a.settlement='charged') AS charged,
    count(a.ticket) FILTER (WHERE a.settlement='no_charge') AS no_charge,
    count(a.ticket) FILTER (WHERE a.settlement IS NULL) AS outstanding,
    min(a.reserved_at) FILTER (WHERE a.settlement IS NULL) AS oldest_outstanding,
    percentile_cont(0.95) WITHIN GROUP (ORDER BY a.acknowledged_at-a.reserved_at)
        AS p95_ack_time
FROM preview_budget b LEFT JOIN preview_attempt a ON a.budget_id=b.id GROUP BY b.id;
REVOKE ALL ON preview_accounting FROM PUBLIC,fv_backend;

-- Strip expired bindings and provider references even on an active display.
-- Keep only the terminal job for idempotency until the fitting/display ends.
CREATE INDEX preview_expiring ON preview_job(store_id,deadline)
    WHERE binding IS NOT NULL OR external_id IS NOT NULL OR ticket IS NOT NULL;
CREATE FUNCTION scrub_expired_previews() RETURNS integer LANGUAGE plpgsql
SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    branch uuid;
    changed integer;
BEGIN
    SELECT a.store_id INTO branch FROM fv.expiry_assignment a
        JOIN pg_catalog.pg_roles r ON r.oid=a.login_oid
        WHERE r.rolname=SESSION_USER AND r.rolcanlogin;
    IF branch IS NULL THEN RAISE insufficient_privilege; END IF;
    WITH expired AS (
        SELECT store_id,device_id,request_key FROM fv.preview_job
        WHERE store_id=branch AND deadline<=statement_timestamp()
          AND (binding IS NOT NULL OR external_id IS NOT NULL OR ticket IS NOT NULL)
        ORDER BY deadline LIMIT 100 FOR UPDATE SKIP LOCKED
    )
    UPDATE fv.preview_job j SET binding=NULL,external_id=NULL,ticket=NULL,dispatch_until=NULL,
        state=CASE WHEN state='cancelled' THEN state ELSE 'blocked' END,fence=fence+1
        FROM expired e WHERE (j.store_id,j.device_id,j.request_key)
        =(e.store_id,e.device_id,e.request_key);
    GET DIAGNOSTICS changed=ROW_COUNT;
    RETURN changed;
END $$;
REVOKE ALL ON FUNCTION scrub_expired_previews() FROM PUBLIC,fv_backend;
GRANT EXECUTE ON FUNCTION scrub_expired_previews() TO fv_expiry;
COMMIT;
