BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path = fv, pg_catalog;

-- The phone's own bearer can never end its enrolment. The owner's verified
-- provider subject is resolved to a live owner exactly as a fresh enrolment
-- would, the staff context exists only for the revoke call, and nothing is
-- minted: the command's single effect is the existing revocation.
CREATE FUNCTION owner_logout(provider_issuer text, provider_subject uuid,
    branch uuid, target uuid, command_key uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    operator_id uuid;
    previous_store text := current_setting('fv.store_id',true);
    previous_actor text := current_setting('fv.actor_id',true);
    previous_kind text := current_setting('fv.kind',true);
BEGIN
    -- Reachable only from the trusted bootstrap path, never from a session.
    IF previous_kind IS DISTINCT FROM 'bootstrap' THEN
        RAISE EXCEPTION 'access_denied' USING ERRCODE='42501';
    END IF;

    -- Resolves and holds the live owner of this exact branch, or refuses.
    operator_id := fv.enrolment_owner(provider_issuer,provider_subject,branch);

    -- Borrow the owner's staff identity for one call and nothing more.
    PERFORM set_config('fv.store_id',branch::text,true);
    PERFORM set_config('fv.actor_id',operator_id::text,true);
    PERFORM set_config('fv.kind','staff',true);
    PERFORM fv.revoke_device(target,command_key);

    -- Any failure above aborts the transaction; a success leaves no identity.
    PERFORM set_config('fv.store_id',coalesce(previous_store,''),true);
    PERFORM set_config('fv.actor_id',coalesce(previous_actor,''),true);
    PERFORM set_config('fv.kind',coalesce(previous_kind,''),true);
END $$;
REVOKE ALL ON FUNCTION owner_logout(text,uuid,uuid,uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION owner_logout(text,uuid,uuid,uuid,uuid) TO fv_backend;
COMMIT;
