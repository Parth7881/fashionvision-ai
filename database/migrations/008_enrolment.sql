BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- An installation key binds to one device for ever. Revocation never frees it,
-- so a reinstalled or replaced phone must generate a new keystore key.
CREATE TABLE device_key (
    key_hash bytea PRIMARY KEY CHECK (octet_length(key_hash) = 32),
    store_id uuid NOT NULL,
    device_id uuid NOT NULL UNIQUE,
    enrolled_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (store_id,device_id) REFERENCES device
);
ALTER TABLE device_key ENABLE ROW LEVEL SECURITY;

-- One receipt per enrolment attempt. The challenge and the bearer are derived
-- outside the database; only the bound parameters and digests are stored.
CREATE TABLE device_enrolment (
    issuer text NOT NULL,
    subject uuid NOT NULL,
    request_key uuid NOT NULL,
    store_id uuid NOT NULL REFERENCES store,
    provider_session uuid NOT NULL,
    key_hash bytea NOT NULL CHECK (octet_length(key_hash) = 32),
    expires_at timestamptz NOT NULL,
    requested_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    device_id uuid,
    digest bytea REFERENCES api_session(digest),
    PRIMARY KEY (issuer,subject,request_key),
    FOREIGN KEY (store_id,device_id) REFERENCES device,
    CHECK ((device_id IS NULL) = (digest IS NULL))
);
CREATE INDEX enrolment_outstanding ON device_enrolment(issuer,subject)
    WHERE device_id IS NULL;
ALTER TABLE device_enrolment ENABLE ROW LEVEL SECURITY;

-- Resolve and hold the live owner behind the verified provider subject. The
-- API never supplies a role, and no membership is ever created here.
CREATE FUNCTION enrolment_owner(provider_issuer text, provider_subject uuid,
    branch uuid) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    acct uuid;
BEGIN
    IF current_setting('fv.kind',true) IS DISTINCT FROM 'bootstrap' THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    SELECT l.account_id INTO acct FROM fv.staff_link l
        WHERE l.issuer=provider_issuer AND l.subject=provider_subject
          AND l.revoked_at IS NULL FOR SHARE;
    IF acct IS NULL THEN RAISE EXCEPTION 'access_denied' USING ERRCODE='42501'; END IF;
    -- Serialize this account's attempts, then confirm the role under the lock.
    PERFORM pg_advisory_xact_lock(hashtextextended(acct::text,0));
    PERFORM 1 FROM fv.membership m WHERE m.store_id=branch AND m.account_id=acct
        AND m.staff_role='owner' AND m.revoked_at IS NULL FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION 'access_denied' USING ERRCODE='42501'; END IF;
    RETURN acct;
END $$;

CREATE FUNCTION open_device_enrolment(provider_issuer text, provider_subject uuid,
    provider_session uuid, branch uuid, key_digest bytea, command_key uuid,
    valid_until timestamptz)
RETURNS TABLE(attempt_expires timestamptz)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    acct uuid;
    kept fv.device_enrolment;
BEGIN
    IF octet_length(key_digest) <> 32 OR valid_until <= statement_timestamp()
       OR valid_until > statement_timestamp() + interval '2 minutes' THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    acct := fv.enrolment_owner(provider_issuer, provider_subject, branch);

    SELECT * INTO kept FROM fv.device_enrolment e
        WHERE e.issuer=provider_issuer AND e.subject=provider_subject
          AND e.request_key=command_key FOR UPDATE;
    IF FOUND THEN
        -- A retry repeats every bound parameter and never moves the clock.
        IF kept.store_id <> branch OR kept.provider_session <> provider_session
           OR kept.key_hash <> key_digest THEN
            RAISE EXCEPTION 'request_key_reused' USING ERRCODE='22023';
        END IF;
        RETURN QUERY SELECT kept.expires_at;
        RETURN;
    END IF;

    IF EXISTS (SELECT FROM fv.device_key k WHERE k.key_hash=key_digest) THEN
        RAISE EXCEPTION 'already_exists' USING ERRCODE='23505';
    END IF;
    IF (SELECT count(*) FROM fv.device_enrolment e
        WHERE e.issuer=provider_issuer AND e.subject=provider_subject
          AND e.device_id IS NULL AND e.expires_at > clock_timestamp()) >= 5 THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;

    INSERT INTO fv.device_enrolment(issuer,subject,request_key,store_id,
            provider_session,key_hash,expires_at)
        VALUES (provider_issuer,provider_subject,command_key,branch,
            provider_session,key_digest,valid_until);
    RETURN QUERY SELECT valid_until;
END $$;

CREATE FUNCTION redeem_device_enrolment(provider_issuer text, provider_subject uuid,
    provider_session uuid, branch uuid, key_digest bytea, command_key uuid,
    token_digest bytea, device_until timestamptz)
RETURNS TABLE(enrolled_device uuid, device_expires timestamptz)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    acct uuid;
    kept fv.device_enrolment;
    live_until timestamptz;
    fresh uuid;
BEGIN
    IF octet_length(key_digest) <> 32 OR octet_length(token_digest) <> 32
       OR device_until <= statement_timestamp()
       OR device_until > statement_timestamp() + interval '15 minutes' THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    acct := fv.enrolment_owner(provider_issuer, provider_subject, branch);

    SELECT * INTO kept FROM fv.device_enrolment e
        WHERE e.issuer=provider_issuer AND e.subject=provider_subject
          AND e.request_key=command_key FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'resource_unavailable' USING ERRCODE='23503';
    END IF;
    IF kept.store_id <> branch OR kept.provider_session <> provider_session
       OR kept.key_hash <> key_digest THEN
        RAISE EXCEPTION 'request_key_reused' USING ERRCODE='22023';
    END IF;
    -- Locks above may have blocked, so compare against the live clock.
    IF kept.expires_at <= clock_timestamp() THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;

    IF kept.device_id IS NOT NULL THEN
        -- A lost response is recoverable only while device and bearer live.
        IF kept.digest <> token_digest THEN
            RAISE EXCEPTION 'request_key_reused' USING ERRCODE='22023';
        END IF;
        -- Same serialization boundary as revoke_device; the live checks below
        -- run only after any concurrent revocation has committed.
        PERFORM pg_advisory_xact_lock(hashtextextended(kept.device_id::text,0));
        -- The device lock may have blocked past either replay bound; recheck
        -- the challenge and the JWT-derived device lifetime under the lock.
        IF kept.expires_at <= clock_timestamp()
           OR device_until <= clock_timestamp() THEN
            RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
        END IF;
        SELECT s.expires_at INTO live_until FROM fv.api_session s
            JOIN fv.device d ON (d.store_id,d.id)=(s.store_id,s.actor_id)
            WHERE s.digest=kept.digest AND s.kind='device' AND s.revoked_at IS NULL
              AND s.expires_at > clock_timestamp() AND d.revoked_at IS NULL
              AND d.expires_at > clock_timestamp();
        IF live_until IS NULL THEN
            RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
        END IF;
        RETURN QUERY SELECT kept.device_id, live_until;
        RETURN;
    END IF;

    -- The owner lock may have blocked past the requested lifetime.
    IF device_until <= clock_timestamp() THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    INSERT INTO fv.device(store_id,expires_at) VALUES (branch,device_until)
        RETURNING id INTO fresh;
    INSERT INTO fv.device_key(key_hash,store_id,device_id)
        VALUES (key_digest,branch,fresh);
    INSERT INTO fv.api_session(digest,kind,actor_id,store_id,expires_at)
        VALUES (token_digest,'device',fresh,branch,device_until);
    UPDATE fv.device_enrolment e SET device_id=fresh, digest=token_digest
        WHERE e.issuer=provider_issuer AND e.subject=provider_subject
          AND e.request_key=command_key;
    RETURN QUERY SELECT fresh, device_until;
END $$;

REVOKE ALL ON FUNCTION enrolment_owner(text,uuid,uuid),
    open_device_enrolment(text,uuid,uuid,uuid,bytea,uuid,timestamptz),
    redeem_device_enrolment(text,uuid,uuid,uuid,bytea,uuid,bytea,timestamptz)
    FROM PUBLIC;
GRANT EXECUTE ON FUNCTION
    open_device_enrolment(text,uuid,uuid,uuid,bytea,uuid,timestamptz),
    redeem_device_enrolment(text,uuid,uuid,uuid,bytea,uuid,bytea,timestamptz)
    TO fv_backend;
COMMIT;
