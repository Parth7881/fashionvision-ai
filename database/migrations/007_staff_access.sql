BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- An administrator pre-provisions every (issuer,subject) link. The API never
-- creates one, so an unknown verified subject gets no access at all.
CREATE TABLE staff_link (
    issuer text NOT NULL CHECK (issuer LIKE 'https://%/auth/v1' AND issuer !~ '\s'),
    subject uuid NOT NULL,
    account_id uuid NOT NULL,
    linked_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    revoked_at timestamptz,
    PRIMARY KEY (issuer,subject)
);
CREATE UNIQUE INDEX staff_link_account ON staff_link(account_id) WHERE revoked_at IS NULL;
ALTER TABLE staff_link ENABLE ROW LEVEL SECURITY;

-- One branch session per request key. Only the digest of the bearer is kept.
CREATE TABLE staff_grant (
    account_id uuid NOT NULL,
    request_key uuid NOT NULL,
    store_id uuid NOT NULL REFERENCES store,
    digest bytea NOT NULL UNIQUE REFERENCES api_session(digest),
    issued_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (account_id,request_key)
);
ALTER TABLE staff_grant ENABLE ROW LEVEL SECURITY;

-- A link revoked after issuance must end the sessions it produced, and only
-- those: directly seeded or device sessions are left untouched.
CREATE FUNCTION staff_link_revoked() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
    UPDATE fv.api_session s SET revoked_at=clock_timestamp()
        WHERE s.kind='staff' AND s.actor_id=OLD.account_id AND s.revoked_at IS NULL
          AND EXISTS (SELECT FROM fv.staff_grant g WHERE g.digest=s.digest);
    RETURN NULL;
END $$;

CREATE TRIGGER staff_link_revocation
    AFTER UPDATE OF revoked_at, account_id, issuer, subject ON staff_link
    FOR EACH ROW WHEN (OLD.revoked_at IS NULL AND (NEW.revoked_at IS NOT NULL
        OR NEW.account_id IS DISTINCT FROM OLD.account_id
        OR NEW.issuer IS DISTINCT FROM OLD.issuer
        OR NEW.subject IS DISTINCT FROM OLD.subject))
    EXECUTE FUNCTION staff_link_revoked();

CREATE TRIGGER staff_link_removal AFTER DELETE ON staff_link
    FOR EACH ROW WHEN (OLD.revoked_at IS NULL)
    EXECUTE FUNCTION staff_link_revoked();

-- Revoking a membership ends the branch sessions it backed; restoring it later
-- must not bring them back. Seeded and device sessions carry no grant row.
CREATE FUNCTION staff_membership_revoked() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
    UPDATE fv.api_session s SET revoked_at=clock_timestamp()
        WHERE s.kind='staff' AND s.actor_id=OLD.account_id AND s.revoked_at IS NULL
          AND EXISTS (SELECT FROM fv.staff_grant g
                      WHERE g.digest=s.digest AND g.store_id=OLD.store_id);
    RETURN NULL;
END $$;

CREATE TRIGGER staff_membership_revocation AFTER UPDATE OF revoked_at ON membership
    FOR EACH ROW WHEN (OLD.revoked_at IS NULL AND NEW.revoked_at IS NOT NULL)
    EXECUTE FUNCTION staff_membership_revoked();

CREATE TRIGGER staff_membership_removal AFTER DELETE ON membership
    FOR EACH ROW EXECUTE FUNCTION staff_membership_revoked();

CREATE FUNCTION staff_memberships(provider_issuer text, provider_subject uuid)
RETURNS TABLE(store_id uuid, name text, staff_role text)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    acct uuid;
BEGIN
    IF current_setting('fv.kind',true) IS DISTINCT FROM 'bootstrap' THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    SELECT l.account_id INTO acct FROM fv.staff_link l
        WHERE l.issuer=provider_issuer AND l.subject=provider_subject
          AND l.revoked_at IS NULL;
    IF acct IS NULL THEN RAISE EXCEPTION 'access_denied' USING ERRCODE='42501'; END IF;
    RETURN QUERY
        SELECT s.id, s.name, m.staff_role FROM fv.membership m
        JOIN fv.store s ON s.id=m.store_id
        WHERE m.account_id=acct AND m.revoked_at IS NULL ORDER BY s.name, s.id;
END $$;

CREATE FUNCTION start_staff_session(provider_issuer text, provider_subject uuid,
    branch uuid, token_digest bytea, valid_until timestamptz, command_key uuid)
RETURNS TABLE(store_id uuid, staff_role text, expires_at timestamptz)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    acct uuid;
    granted_role text;
    kept_store uuid;
    kept_digest bytea;
    kept_until timestamptz;
BEGIN
    IF current_setting('fv.kind',true) IS DISTINCT FROM 'bootstrap'
       OR octet_length(token_digest) <> 32
       OR valid_until <= statement_timestamp()
       OR valid_until > statement_timestamp() + interval '15 minutes' THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;

    -- Hold the link so a concurrent revocation cannot commit underneath us.
    SELECT l.account_id INTO acct FROM fv.staff_link l
        WHERE l.issuer=provider_issuer AND l.subject=provider_subject
          AND l.revoked_at IS NULL FOR SHARE;
    IF acct IS NULL THEN RAISE EXCEPTION 'access_denied' USING ERRCODE='42501'; END IF;

    -- Serialize retries and concurrent selections for this staff account.
    PERFORM pg_advisory_xact_lock(hashtextextended(acct::text,0));

    SELECT g.store_id, g.digest INTO kept_store, kept_digest FROM fv.staff_grant g
        WHERE g.account_id=acct AND g.request_key=command_key;
    IF kept_digest IS NOT NULL
       AND (kept_store <> branch OR kept_digest <> token_digest) THEN
        RAISE EXCEPTION 'request_key_reused' USING ERRCODE='22023';
    END IF;

    SELECT m.staff_role INTO granted_role FROM fv.membership m
        WHERE m.store_id=branch AND m.account_id=acct
          AND m.revoked_at IS NULL FOR SHARE;
    IF granted_role IS NULL THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;

    -- Every lock above may have blocked; statement_timestamp() has not moved.
    IF valid_until <= clock_timestamp() THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;

    IF kept_digest IS NOT NULL THEN
        -- A lost response may be replayed, never extended or resurrected.
        SELECT s.expires_at INTO kept_until FROM fv.api_session s
            WHERE s.digest=kept_digest AND s.revoked_at IS NULL
              AND s.expires_at > clock_timestamp();
        IF kept_until IS NULL THEN
            RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
        END IF;
        RETURN QUERY SELECT branch, granted_role, kept_until;
        RETURN;
    END IF;

    INSERT INTO fv.api_session(digest,kind,actor_id,store_id,expires_at)
        VALUES (token_digest,'staff',acct,branch,valid_until);
    INSERT INTO fv.staff_grant(account_id,request_key,store_id,digest)
        VALUES (acct,command_key,branch,token_digest);
    RETURN QUERY SELECT branch, granted_role, valid_until;
END $$;

REVOKE ALL ON FUNCTION staff_memberships(text,uuid),
    start_staff_session(text,uuid,uuid,bytea,timestamptz,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION staff_memberships(text,uuid),
    start_staff_session(text,uuid,uuid,bytea,timestamptz,uuid) TO fv_backend;
COMMIT;
