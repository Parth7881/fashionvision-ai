BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- The absolute, non-sliding deadline for one installation. It is stamped once
-- from the owner token that authorised the enrolment and never moved again. A
-- NULL predates this migration: no backfill may invent an authority nobody
-- verified, so those devices simply cannot be renewed.
ALTER TABLE device ADD COLUMN renew_until timestamptz;

-- One receipt per renewal attempt, keyed by the bearer it replaces. Both
-- bearers and the challenge are derived outside the database; only digests and
-- the bound parameters are stored.
CREATE TABLE device_renewal (
    old_digest bytea NOT NULL REFERENCES api_session(digest),
    request_key uuid NOT NULL,
    store_id uuid NOT NULL,
    device_id uuid NOT NULL,
    key_hash bytea NOT NULL REFERENCES device_key(key_hash),
    expires_at timestamptz NOT NULL,
    requested_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    new_digest bytea UNIQUE REFERENCES api_session(digest),
    renewed_at timestamptz,
    PRIMARY KEY (old_digest,request_key),
    FOREIGN KEY (store_id,device_id) REFERENCES device,
    CHECK ((new_digest IS NULL) = (renewed_at IS NULL))
);
-- Whatever the request key, one bearer is spent at most once.
CREATE UNIQUE INDEX renewal_spent ON device_renewal(old_digest)
    WHERE new_digest IS NOT NULL;
CREATE INDEX renewal_outstanding ON device_renewal(device_id)
    WHERE new_digest IS NULL;
ALTER TABLE device_renewal ENABLE ROW LEVEL SECURITY;

-- Trusted wrapper around the unchanged 008 redemption. The deadline comes from
-- the verified owner token, capped at eight hours, and is written only by the
-- call that actually issues the device.
CREATE FUNCTION enrol_device(provider_issuer text, provider_subject uuid,
    provider_session uuid, branch uuid, key_digest bytea, command_key uuid,
    token_digest bytea, device_until timestamptz, owner_until timestamptz)
RETURNS TABLE(enrolled_device uuid, device_expires timestamptz)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    first_issue boolean;
    issued uuid;
    granted timestamptz;
BEGIN
    IF current_setting('fv.kind',true) IS DISTINCT FROM 'bootstrap' THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    -- Both bounds are mandatory and the grant never outlives the deadline.
    IF owner_until IS NULL OR device_until IS NULL
       OR owner_until < device_until THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    -- Read before redeeming: afterwards every attempt looks redeemed.
    SELECT (e.device_id IS NULL) INTO first_issue FROM fv.device_enrolment e
        WHERE e.issuer=provider_issuer AND e.subject=provider_subject
          AND e.request_key=command_key;
    SELECT r.enrolled_device, r.device_expires INTO issued, granted
        FROM fv.redeem_device_enrolment(provider_issuer,provider_subject,
            provider_session,branch,key_digest,command_key,token_digest,
            device_until) r;
    IF issued IS NULL THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    -- A replay never restamps a deadline. Only a read that proved this exact
    -- attempt unissued may stamp; a NULL (no attempt row) stamps nothing.
    IF first_issue THEN
        UPDATE fv.device d
            SET renew_until=least(owner_until,
                clock_timestamp() + interval '8 hours')
            WHERE d.store_id=branch AND d.id=issued AND d.renew_until IS NULL;
    END IF;
    RETURN QUERY SELECT issued, granted;
END $$;

-- Renewal is the only path that resolves a device from its own bearer digest
-- outside fv.lookup_session, so it stays behind the bootstrap boundary and
-- never relaxes a single liveness condition. Every bound is the live clock,
-- because callers reach this after blocking on locks.
CREATE FUNCTION renewable_device(old_token_digest bytea)
RETURNS TABLE(renewal_store uuid, renewal_device uuid, renewal_key bytea,
    renewal_deadline timestamptz, renewal_expires timestamptz)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
    IF current_setting('fv.kind',true) IS DISTINCT FROM 'bootstrap' THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    RETURN QUERY
        SELECT d.store_id, d.id, k.key_hash, d.renew_until,
               least(s.expires_at, d.expires_at)
        FROM fv.api_session s
        JOIN fv.device d ON (d.store_id,d.id)=(s.store_id,s.actor_id)
        JOIN fv.device_key k ON (k.store_id,k.device_id)=(d.store_id,d.id)
        WHERE s.digest=old_token_digest AND s.kind='device'
          AND s.revoked_at IS NULL AND s.expires_at > clock_timestamp()
          AND d.revoked_at IS NULL AND d.expires_at > clock_timestamp()
          AND d.renew_until IS NOT NULL AND d.renew_until > clock_timestamp();
END $$;

CREATE FUNCTION open_device_renewal(old_token_digest bytea, key_digest bytea,
    command_key uuid, valid_until timestamptz)
RETURNS TABLE(attempt_expires timestamptz)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    live record;
    kept fv.device_renewal;
    window_end timestamptz;
BEGIN
    IF octet_length(old_token_digest) <> 32 OR octet_length(key_digest) <> 32
       OR valid_until <= clock_timestamp()
       OR valid_until > clock_timestamp() + interval '2 minutes' THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;

    SELECT * INTO live FROM fv.renewable_device(old_token_digest);
    IF NOT FOUND THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    -- Only the installation key already bound to this device may renew it.
    IF live.renewal_key <> key_digest THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;

    -- Same serialization boundary as revoke_device and every device request.
    PERFORM pg_advisory_xact_lock(hashtextextended(live.renewal_device::text,0));
    -- The lock may have blocked past a revocation, an expiry or the deadline.
    SELECT * INTO live FROM fv.renewable_device(old_token_digest);
    IF NOT FOUND THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    IF live.renewal_key <> key_digest OR valid_until <= clock_timestamp() THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    -- A challenge can never outlive the bearer or the absolute deadline.
    window_end := least(valid_until, live.renewal_expires,
        live.renewal_deadline);
    IF window_end <= clock_timestamp() THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;

    SELECT * INTO kept FROM fv.device_renewal r
        WHERE r.old_digest=old_token_digest AND r.request_key=command_key
        FOR UPDATE;
    IF FOUND THEN
        -- A retry repeats every bound parameter and never moves the clock.
        IF kept.key_hash <> key_digest OR kept.device_id <> live.renewal_device
           OR kept.expires_at <= clock_timestamp()
        THEN
            RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
        END IF;
        RETURN QUERY SELECT kept.expires_at;
        RETURN;
    END IF;

    IF (SELECT count(*) FROM fv.device_renewal r
        WHERE r.device_id=live.renewal_device AND r.new_digest IS NULL
          AND r.expires_at > clock_timestamp()) >= 5 THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;

    INSERT INTO fv.device_renewal(old_digest,request_key,store_id,device_id,
            key_hash,expires_at)
        VALUES (old_token_digest,command_key,live.renewal_store,
            live.renewal_device,key_digest,window_end);
    RETURN QUERY SELECT window_end;
END $$;

CREATE FUNCTION redeem_device_renewal(old_token_digest bytea, key_digest bytea,
    command_key uuid, token_digest bytea, device_until timestamptz)
RETURNS TABLE(renewed_device uuid, renewed_store uuid,
    device_expires timestamptz)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    target uuid;
    kept fv.device_renewal;
    live record;
    granted timestamptz;
    stamp timestamptz;
BEGIN
    IF current_setting('fv.kind',true) IS DISTINCT FROM 'bootstrap' THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    IF octet_length(old_token_digest) <> 32 OR octet_length(key_digest) <> 32
       OR octet_length(token_digest) <> 32
       OR device_until <= clock_timestamp()
       OR device_until > clock_timestamp() + interval '15 minutes' THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;

    -- The attempt's device never changes, so this unlocked read is only used
    -- to take the device lock first, matching the order used when opening.
    SELECT r.device_id INTO target FROM fv.device_renewal r
        WHERE r.old_digest=old_token_digest AND r.request_key=command_key;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended(target::text,0));

    SELECT * INTO kept FROM fv.device_renewal r
        WHERE r.old_digest=old_token_digest AND r.request_key=command_key
        FOR UPDATE;
    IF NOT FOUND OR kept.key_hash <> key_digest THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    -- Locks above may have blocked, so compare against the live clock.
    IF kept.expires_at <= clock_timestamp()
       OR device_until <= clock_timestamp() THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;

    IF kept.new_digest IS NOT NULL THEN
        -- A lost response is recoverable with the spent bearer only while that
        -- bearer's own lifetime, its immediate successor and the installation
        -- are all still live. Nothing here moves an expiry.
        IF kept.new_digest <> token_digest THEN
            RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
        END IF;
        SELECT least(s.expires_at,d.expires_at) INTO granted
            FROM fv.api_session s
            JOIN fv.device d ON (d.store_id,d.id)=(s.store_id,s.actor_id)
            JOIN fv.device_key k ON k.key_hash=kept.key_hash
            JOIN fv.api_session o ON o.digest=kept.old_digest
            WHERE s.digest=kept.new_digest AND s.kind='device'
              AND s.actor_id=kept.device_id AND s.revoked_at IS NULL
              AND s.expires_at > clock_timestamp()
              AND d.revoked_at IS NULL AND d.expires_at > clock_timestamp()
              AND (k.store_id,k.device_id)=(d.store_id,d.id)
              AND o.expires_at > clock_timestamp()
              AND d.renew_until IS NOT NULL
              AND d.renew_until > clock_timestamp();
        IF granted IS NULL THEN
            RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
        END IF;
        RETURN QUERY SELECT kept.device_id, kept.store_id, granted;
        RETURN;
    END IF;

    -- A first redemption needs the original bearer still live and renewable.
    -- Any other attempt on an already spent bearer stops here.
    SELECT * INTO live FROM fv.renewable_device(old_token_digest);
    IF NOT FOUND THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    IF live.renewal_device <> kept.device_id OR live.renewal_key <> key_digest
    THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;
    -- Rotation still happens when the remaining lifetime is capped, but the
    -- deadline recorded at enrolment is never crossed and never moved.
    granted := least(device_until, live.renewal_deadline);
    IF granted <= clock_timestamp() THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;

    stamp := clock_timestamp();
    UPDATE fv.api_session s SET revoked_at=stamp
        WHERE s.digest=old_token_digest AND s.revoked_at IS NULL;
    INSERT INTO fv.api_session(digest,kind,actor_id,store_id,expires_at)
        VALUES (token_digest,'device',kept.device_id,kept.store_id,granted);
    UPDATE fv.device d SET expires_at=granted
        WHERE d.store_id=kept.store_id AND d.id=kept.device_id;
    UPDATE fv.device_renewal r SET new_digest=token_digest, renewed_at=stamp
        WHERE r.old_digest=old_token_digest AND r.request_key=command_key;
    RETURN QUERY SELECT kept.device_id, kept.store_id, granted;
END $$;

REVOKE ALL ON FUNCTION renewable_device(bytea),
    enrol_device(text,uuid,uuid,uuid,bytea,uuid,bytea,timestamptz,timestamptz),
    open_device_renewal(bytea,bytea,uuid,timestamptz),
    redeem_device_renewal(bytea,bytea,uuid,bytea,timestamptz)
    FROM PUBLIC;
GRANT EXECUTE ON FUNCTION
    enrol_device(text,uuid,uuid,uuid,bytea,uuid,bytea,timestamptz,timestamptz),
    open_device_renewal(bytea,bytea,uuid,timestamptz),
    redeem_device_renewal(bytea,bytea,uuid,bytea,timestamptz)
    TO fv_backend;
-- The runtime role may no longer issue a device without stamping a deadline.
REVOKE EXECUTE ON FUNCTION
    redeem_device_enrolment(text,uuid,uuid,uuid,bytea,uuid,bytea,timestamptz)
    FROM fv_backend;
COMMIT;
