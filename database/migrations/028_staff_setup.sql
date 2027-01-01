BEGIN;
CREATE ROLE fv_setup NOLOGIN NOSUPERUSER NOBYPASSRLS;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path=fv,pg_catalog;
GRANT USAGE ON SCHEMA fv TO fv_setup;

-- Identity-bound inbox. Only a provisioning operator may authorize a new store.
CREATE TABLE staff_offer (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    issuer text NOT NULL CHECK (issuer LIKE 'https://%/auth/v1' AND issuer !~ '\s'),
    recipient uuid NOT NULL,
    branch uuid REFERENCES store,
    proposed_name text CHECK (length(proposed_name) BETWEEN 1 AND 128
        AND btrim(proposed_name)<>'' AND proposed_name !~ '[[:cntrl:]]' AND proposed_name !~ U&'[\202A-\202E\2066-\2069]'),
    role_name text NOT NULL CHECK(role_name IN ('owner','cashier','catalogue_editor')),
    author uuid,
    issued_by name NOT NULL DEFAULT session_user,
    withdrawn_by name,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    expires_at timestamptz NOT NULL DEFAULT clock_timestamp()+interval '24 hours',
    cancelled_at timestamptz,
    cancelled_by uuid,
    accepted_at timestamptz,
    accepted_store uuid REFERENCES store,
    accepted_account uuid,
    CHECK (expires_at<=created_at+interval '7 days'),
    CHECK ((role_name='owner' AND proposed_name IS NOT NULL AND branch IS NULL AND author IS NULL)
        OR (role_name<>'owner' AND proposed_name IS NULL AND branch IS NOT NULL AND author IS NOT NULL)),
    CHECK ((accepted_at IS NULL)=(accepted_store IS NULL) AND
           (accepted_at IS NULL)=(accepted_account IS NULL)),
    CHECK (accepted_at IS NULL OR cancelled_at IS NULL)
);
ALTER TABLE staff_offer ENABLE ROW LEVEL SECURITY;
CREATE INDEX offer_inbox ON staff_offer(issuer,recipient,expires_at)
    WHERE accepted_at IS NULL AND cancelled_at IS NULL;
CREATE UNIQUE INDEX offer_branch ON staff_offer(branch,issuer,recipient)
    WHERE branch IS NOT NULL AND accepted_at IS NULL AND cancelled_at IS NULL;
CREATE UNIQUE INDEX offer_setup ON staff_offer(issuer,recipient)
    WHERE branch IS NULL AND accepted_at IS NULL AND cancelled_at IS NULL;

-- The provisioning desk allocates a stable approval ID before the first call.
-- Replaying that ID after acceptance cannot create a second branch.
CREATE FUNCTION approve_branch(approval uuid, provider text, sub uuid, label text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE prior fv.staff_offer;
BEGIN
    PERFORM pg_advisory_xact_lock(hashtextextended(provider||sub::text,734));
    SELECT * INTO prior FROM fv.staff_offer WHERE id=approval FOR UPDATE;
    IF FOUND THEN
        IF prior.role_name<>'owner' OR prior.issuer IS DISTINCT FROM provider
            OR prior.recipient IS DISTINCT FROM sub OR prior.proposed_name IS DISTINCT FROM label
            OR prior.cancelled_at IS NOT NULL OR prior.accepted_at IS NOT NULL
            OR prior.expires_at<=clock_timestamp() THEN RAISE insufficient_privilege; END IF;
        RETURN approval;
    END IF;
    IF EXISTS(SELECT FROM fv.staff_link WHERE issuer=provider AND subject=sub AND revoked_at IS NOT NULL)
        THEN RAISE insufficient_privilege; END IF;
    UPDATE fv.staff_offer SET cancelled_at=clock_timestamp()
        WHERE branch IS NULL AND issuer=provider AND recipient=sub AND accepted_at IS NULL
            AND cancelled_at IS NULL AND expires_at<=clock_timestamp();
    INSERT INTO fv.staff_offer(id,issuer,recipient,role_name,proposed_name)
        VALUES(approval,provider,sub,'owner',label);
    RETURN approval;
END $$;
CREATE FUNCTION withdraw_branch(approval uuid)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
    UPDATE fv.staff_offer SET cancelled_at=clock_timestamp(),withdrawn_by=session_user
        WHERE id=approval AND branch IS NULL AND accepted_at IS NULL AND cancelled_at IS NULL;
    RETURN FOUND;
END $$;
REVOKE ALL ON FUNCTION approve_branch(uuid,text,uuid,text),withdraw_branch(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION approve_branch(uuid,text,uuid,text),withdraw_branch(uuid) TO fv_setup;

-- A later restoration of the owner's role must not restore old invitations.
CREATE FUNCTION close_old_offers() RETURNS trigger LANGUAGE plpgsql
SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
    IF TG_TABLE_NAME='membership' THEN
        UPDATE fv.staff_offer SET cancelled_at=clock_timestamp()
            WHERE branch=OLD.store_id AND author=OLD.account_id AND cancelled_at IS NULL
            AND accepted_at IS NULL;
    ELSE
        UPDATE fv.staff_offer SET cancelled_at=clock_timestamp()
            WHERE (author=OLD.account_id OR (issuer=OLD.issuer AND recipient=OLD.subject))
            AND cancelled_at IS NULL AND accepted_at IS NULL;
    END IF;
    RETURN NULL;
END $$;
CREATE TRIGGER close_member_offers AFTER DELETE ON membership
    FOR EACH ROW WHEN (OLD.staff_role='owner') EXECUTE FUNCTION close_old_offers();
CREATE TRIGGER change_member_offers AFTER UPDATE OF revoked_at,staff_role ON membership
    FOR EACH ROW WHEN (OLD.staff_role='owner' AND (NEW.staff_role<>'owner' OR NEW.revoked_at IS NOT NULL))
    EXECUTE FUNCTION close_old_offers();
CREATE TRIGGER close_link_offers AFTER DELETE ON staff_link
    FOR EACH ROW EXECUTE FUNCTION close_old_offers();
CREATE TRIGGER change_link_offers AFTER UPDATE OF revoked_at,account_id,subject,issuer ON staff_link
    FOR EACH ROW WHEN (OLD.* IS DISTINCT FROM NEW.*) EXECUTE FUNCTION close_old_offers();

CREATE TABLE staff_reset (
    issuer text NOT NULL, subject uuid NOT NULL, cutoff timestamptz NOT NULL,
    PRIMARY KEY(issuer,subject)
);
ALTER TABLE staff_reset ENABLE ROW LEVEL SECURITY;

-- Serialise new grants with recovery. Keep this check on when the UI is off.
CREATE FUNCTION check_staff_proof(provider text, sub uuid, issued timestamptz, ends timestamptz,
                                  reset_access boolean DEFAULT false)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE acct uuid;
BEGIN
    IF current_setting('fv.kind',true) IS DISTINCT FROM 'bootstrap' THEN
        RAISE insufficient_privilege;
    END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended(provider||sub::text,734));
    IF ends<=clock_timestamp() OR EXISTS(SELECT FROM fv.staff_reset
       WHERE issuer=provider AND subject=sub AND cutoff>=issued) THEN
        RAISE insufficient_privilege;
    END IF;
    IF reset_access THEN
        INSERT INTO fv.staff_reset VALUES(provider,sub,clock_timestamp())
            ON CONFLICT(issuer,subject) DO UPDATE SET cutoff=excluded.cutoff;
        SELECT account_id INTO acct FROM fv.staff_link
            WHERE issuer=provider AND subject=sub AND revoked_at IS NULL FOR SHARE;
        UPDATE fv.api_session SET revoked_at=clock_timestamp()
            WHERE kind='staff' AND actor_id=acct AND revoked_at IS NULL;
    END IF;
END $$;

CREATE FUNCTION staff_inbox(provider text, sub uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE linked boolean; offers jsonb;
BEGIN
    IF current_setting('fv.kind',true) IS DISTINCT FROM 'bootstrap' THEN
        RAISE insufficient_privilege;
    END IF;
    SELECT revoked_at IS NULL INTO linked FROM fv.staff_link
        WHERE issuer=provider AND subject=sub FOR SHARE;
    IF linked IS FALSE THEN RAISE insufficient_privilege; END IF;
    SELECT coalesce(jsonb_agg(jsonb_build_object('id',o.id,'name',coalesce(s.name,o.proposed_name),
        'branch',o.branch,'role',o.role_name,'expires_at',o.expires_at) ORDER BY o.created_at,o.id),'[]')
        INTO offers FROM fv.staff_offer o LEFT JOIN fv.store s ON s.id=o.branch
        WHERE o.issuer=provider AND o.recipient=sub AND o.accepted_at IS NULL
          AND o.cancelled_at IS NULL AND o.expires_at>clock_timestamp();
    RETURN jsonb_build_object('linked',coalesce(linked,false),'offers',offers);
END $$;

CREATE FUNCTION manage_offers(provider text, recipient_id uuid, requested_role text, cancel_id uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE shop uuid:=fv.store_id(); actor uuid:=fv.actor_id(); target uuid;
BEGIN
    IF current_setting('fv.kind',true) IS DISTINCT FROM 'staff' THEN
        RAISE insufficient_privilege;
    END IF;
    PERFORM 1 FROM fv.membership m JOIN fv.staff_link l USING(account_id)
        WHERE m.store_id=shop AND m.account_id=actor AND m.staff_role='owner'
          AND m.revoked_at IS NULL AND l.revoked_at IS NULL AND l.issuer=provider
        FOR SHARE OF m,l;
    IF NOT FOUND THEN RAISE insufficient_privilege; END IF;
    IF cancel_id IS NOT NULL THEN
        UPDATE fv.staff_offer SET cancelled_at=clock_timestamp(),cancelled_by=actor
            WHERE id=cancel_id AND branch=shop AND accepted_at IS NULL AND cancelled_at IS NULL;
        IF NOT FOUND THEN RETURN NULL; END IF;
    ELSIF recipient_id IS NOT NULL THEN
        IF requested_role IS NULL OR requested_role NOT IN ('cashier','catalogue_editor')
            THEN RAISE insufficient_privilege; END IF;
        SELECT account_id INTO target FROM fv.staff_link
            WHERE issuer=provider AND subject=recipient_id;
        IF EXISTS(SELECT FROM fv.membership WHERE account_id=target AND store_id=shop)
            THEN RETURN NULL; END IF;
        UPDATE fv.staff_offer SET cancelled_at=clock_timestamp() WHERE branch=shop
            AND recipient=recipient_id AND issuer=provider AND accepted_at IS NULL
            AND cancelled_at IS NULL AND expires_at<=clock_timestamp();
        INSERT INTO fv.staff_offer(issuer,recipient,branch,role_name,author)
            VALUES(provider,recipient_id,shop,requested_role,actor);
    END IF;
    RETURN (SELECT coalesce(jsonb_agg(jsonb_build_object('id',id,'recipient',recipient,
        'role',role_name,'expires_at',expires_at) ORDER BY created_at DESC,id),'[]')
        FROM fv.staff_offer WHERE branch=shop AND issuer=provider AND accepted_at IS NULL
            AND cancelled_at IS NULL AND expires_at>clock_timestamp());
END $$;

CREATE FUNCTION accept_offer(provider text, sub uuid, offer_id uuid, ends timestamptz)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE item fv.staff_offer; acct uuid; shop uuid;
BEGIN
    IF current_setting('fv.kind',true) IS DISTINCT FROM 'bootstrap' THEN
        RAISE insufficient_privilege;
    END IF;
    SELECT * INTO item FROM fv.staff_offer WHERE id=offer_id AND issuer=provider
        AND recipient=sub AND accepted_at IS NULL AND cancelled_at IS NULL;
    IF NOT FOUND THEN RETURN NULL; END IF;
    shop:=item.branch;
    IF shop IS NOT NULL THEN
        PERFORM 1 FROM fv.membership m JOIN fv.staff_link l USING(account_id)
            WHERE m.store_id=shop AND m.account_id=item.author AND m.staff_role='owner'
            AND m.revoked_at IS NULL AND l.revoked_at IS NULL AND l.issuer=provider
            FOR SHARE OF m,l;
        IF NOT FOUND THEN RETURN NULL; END IF;
    END IF;
    SELECT account_id INTO acct FROM fv.staff_link WHERE issuer=provider AND subject=sub
        AND revoked_at IS NULL FOR SHARE;
    -- Match the revocation triggers' lock order. Recheck the entire offer
    -- after waiting, including expiry, recipient, proposed store and role.
    PERFORM 1 FROM fv.staff_offer o WHERE o.id=offer_id AND o=item FOR UPDATE;
    IF NOT FOUND THEN RETURN NULL; END IF;
    IF acct IS NULL THEN
        INSERT INTO fv.staff_link(issuer,subject,account_id) VALUES(provider,sub,gen_random_uuid())
            ON CONFLICT DO NOTHING RETURNING account_id INTO acct;
        IF acct IS NULL THEN RAISE insufficient_privilege; END IF;
    END IF;
    IF shop IS NULL THEN
        INSERT INTO fv.store(name) VALUES(item.proposed_name) RETURNING id INTO shop;
    END IF;
    -- Never upgrade or restore a membership by invitation.
    INSERT INTO fv.membership(store_id,account_id,staff_role) VALUES(shop,acct,item.role_name);
    UPDATE fv.staff_offer SET accepted_store=shop,accepted_account=acct,accepted_at=clock_timestamp()
        WHERE id=item.id AND least(expires_at,ends)>clock_timestamp();
    IF NOT FOUND THEN RAISE insufficient_privilege; END IF;
    RETURN shop;
END $$;

REVOKE ALL ON FUNCTION check_staff_proof(text,uuid,timestamptz,timestamptz,boolean),
    staff_inbox(text,uuid),manage_offers(text,uuid,text,uuid),
    accept_offer(text,uuid,uuid,timestamptz) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION check_staff_proof(text,uuid,timestamptz,timestamptz,boolean),
    staff_inbox(text,uuid),manage_offers(text,uuid,text,uuid),
    accept_offer(text,uuid,uuid,timestamptz) TO fv_backend;
COMMIT;
