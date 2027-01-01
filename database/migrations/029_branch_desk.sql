BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path=fv,pg_catalog;

ALTER TABLE store ADD COLUMN reporting_zone text NOT NULL DEFAULT 'UTC',
    ADD COLUMN settings_version uuid NOT NULL DEFAULT gen_random_uuid();
ALTER TABLE membership ADD COLUMN access_version uuid NOT NULL DEFAULT gen_random_uuid(),
    ADD COLUMN publish_grant boolean NOT NULL DEFAULT false;
ALTER TABLE device ADD COLUMN owner_limit timestamptz;
CREATE INDEX branch_operations_today ON stock_operation(store_id,occurred_at) INCLUDE(id,operation);

-- Detached history. No staff login may write to this table directly.
CREATE TABLE desk_event(
    event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    branch uuid NOT NULL REFERENCES store,
    actor uuid NOT NULL,
    request_id uuid NOT NULL,
    payload jsonb NOT NULL,
    previous text,
    result text NOT NULL CHECK(result IN ('saved','conflict','denied')),
    happened_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE(branch,actor,request_id)
);
ALTER TABLE desk_event ENABLE ROW LEVEL SECURITY;
CREATE INDEX desk_event_page ON desk_event(branch,event_id DESC);

-- Even a change back to the same role invalidates an outstanding form.
CREATE FUNCTION rotate_access() RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,pg_temp AS $$
BEGIN
    NEW.access_version:=gen_random_uuid();
    IF NEW.staff_role<>'catalogue_editor' OR NEW.revoked_at IS NOT NULL THEN
        NEW.publish_grant:=false;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER rotate_access BEFORE UPDATE OF staff_role,revoked_at,publish_grant
    ON membership FOR EACH ROW EXECUTE FUNCTION rotate_access();

-- Keep the original installation deadline. Apply the stricter local bound
-- both when opening a renewal and when redeeming an outstanding challenge.
CREATE OR REPLACE FUNCTION renewable_device(old_token_digest bytea)
RETURNS TABLE(renewal_store uuid, renewal_device uuid, renewal_key bytea,
    renewal_deadline timestamptz, renewal_expires timestamptz)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
    IF current_setting('fv.kind',true) IS DISTINCT FROM 'bootstrap' THEN
        RAISE insufficient_privilege;
    END IF;
    RETURN QUERY
        SELECT d.store_id,d.id,k.key_hash,least(d.renew_until,d.owner_limit),
               least(s.expires_at,d.expires_at,d.owner_limit)
        FROM fv.api_session s
        JOIN fv.device d ON (d.store_id,d.id)=(s.store_id,s.actor_id)
        JOIN fv.device_key k ON (k.store_id,k.device_id)=(d.store_id,d.id)
        WHERE s.digest=old_token_digest AND s.kind='device'
          AND s.revoked_at IS NULL AND s.expires_at>clock_timestamp()
          AND d.revoked_at IS NULL AND d.expires_at>clock_timestamp()
          AND d.renew_until IS NOT NULL AND least(d.renew_until,d.owner_limit)>clock_timestamp();
END $$;

CREATE FUNCTION desk_roster() RETURNS jsonb LANGUAGE plpgsql STABLE
SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE shop uuid:=fv.store_id();
BEGIN
    IF fv.staff_role() IS DISTINCT FROM 'owner' THEN RETURN NULL; END IF;
    RETURN jsonb_build_object(
        'members',coalesce((SELECT jsonb_agg(jsonb_build_object(
            'id',m.account_id,'self',m.account_id=fv.actor_id(),'staff_id',l.subject,
            'role',m.staff_role,'active',m.revoked_at IS NULL,'version',m.access_version,
            'publish',m.publish_grant) ORDER BY m.revoked_at NULLS FIRST,m.account_id)
            FROM fv.membership m LEFT JOIN fv.staff_link l
                ON l.account_id=m.account_id AND l.revoked_at IS NULL
            WHERE m.store_id=shop),'[]'::jsonb),
        'devices',coalesce((SELECT jsonb_agg(jsonb_build_object(
            'id',d.id,'state',x.state,'expires',d.expires_at,'renew',d.renew_until,
            'limit',d.owner_limit,'revoked',x.revoked_at) ORDER BY d.id)
            FROM fv.list_devices() x JOIN fv.device d ON d.id=x.device_id AND d.store_id=shop),'[]'::jsonb)
    );
END $$;

CREATE FUNCTION desk_history(before_id bigint) RETURNS TABLE(
    id text, actor uuid, action text, target uuid, previous text, value text, result text, happened_at timestamptz)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
BEGIN
    IF fv.staff_role() IS DISTINCT FROM 'owner' THEN RAISE insufficient_privilege; END IF;
    RETURN QUERY SELECT e.event_id::text,e.actor,e.payload->>'action',
        (e.payload->>'target')::uuid,e.previous,coalesce(CASE WHEN e.payload->>'publish'='true' THEN 'catalogue_editor + publish' ELSE e.payload->>'role' END,e.payload->>'zone',
        e.payload->>'until'),e.result,e.happened_at FROM fv.desk_event e
        WHERE branch=fv.store_id() AND (before_id IS NULL OR event_id<before_id)
        -- The projected ID is text for JS precision. Page by its numeric source.
        ORDER BY e.event_id DESC LIMIT 26;
END $$;

CREATE FUNCTION desk_change(cmd uuid, body jsonb) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    shop uuid:=fv.store_id(); operator_id uuid:=fv.actor_id();
    op text:=body->>'action'; target uuid:=(body->>'target')::uuid;
    desired text:=body->>'role'; zone_name text:=body->>'zone';
    prior fv.desk_event; member fv.membership; phone fv.device;
    outcome text:='conflict'; was text; cap timestamptz;
BEGIN
    IF current_setting('fv.kind',true) IS DISTINCT FROM 'staff' OR fv.staff_role() IS NULL
        THEN RAISE insufficient_privilege; END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended(shop::text,735));
    SELECT * INTO prior FROM fv.desk_event
        WHERE branch=shop AND actor=operator_id AND request_id=cmd;
    IF FOUND THEN
        IF fv.staff_role()<>'owner' THEN RETURN 'denied'; END IF;
        IF prior.payload<>body THEN RETURN 'conflict'; END IF;
        RETURN prior.result;
    END IF;
    PERFORM 1 FROM fv.membership WHERE store_id=shop AND account_id=operator_id
        AND staff_role='owner' AND revoked_at IS NULL FOR SHARE;
    IF NOT FOUND THEN outcome:='denied';
    ELSIF op='access' THEN
        SELECT * INTO member FROM fv.membership WHERE store_id=shop AND account_id=target FOR UPDATE;
        IF target=operator_id THEN outcome:='denied';
        ELSIF FOUND AND member.access_version=(body->>'version')::uuid AND
             desired IN ('owner','cashier','catalogue_editor','disabled') AND
             (desired='catalogue_editor' OR NOT (body->>'publish')::boolean) THEN
            was:=CASE WHEN member.revoked_at IS NOT NULL THEN 'disabled'
                WHEN member.publish_grant THEN 'catalogue_editor + publish' ELSE member.staff_role END;
            -- A second owner must be an active, linked staff member. Restoring
            -- access and promoting a user are distinct decisions.
            IF desired='owner' AND (member.revoked_at IS NOT NULL OR NOT EXISTS(
                SELECT FROM fv.staff_link WHERE account_id=target AND revoked_at IS NULL))
                THEN outcome:='denied';
            ELSIF desired='disabled' OR member.revoked_at IS NULL OR EXISTS(
                SELECT FROM fv.staff_link WHERE account_id=target AND revoked_at IS NULL) THEN
                UPDATE fv.membership SET staff_role=CASE WHEN desired='disabled' THEN staff_role ELSE desired END,
                    revoked_at=CASE WHEN desired='disabled' THEN clock_timestamp() END,
                    publish_grant=(body->>'publish')::boolean
                    WHERE store_id=shop AND account_id=target;
                UPDATE fv.api_session SET revoked_at=clock_timestamp() WHERE store_id=shop
                    AND kind='staff' AND actor_id=target AND revoked_at IS NULL;
                outcome:='saved';
            END IF;
        END IF;
    ELSIF op='zone' AND (zone_name='UTC' OR (zone_name LIKE '%/%' AND zone_name NOT LIKE 'posix/%'
        AND zone_name NOT LIKE 'right/%' AND EXISTS(SELECT FROM pg_timezone_names WHERE name=zone_name))) THEN
        SELECT reporting_zone INTO was FROM fv.store WHERE id=shop
            AND settings_version=(body->>'version')::uuid FOR UPDATE;
        IF FOUND THEN
            UPDATE fv.store SET reporting_zone=zone_name,settings_version=gen_random_uuid() WHERE id=shop;
            outcome:='saved';
        END IF;
    ELSIF op IN ('revoke','limit') THEN
        PERFORM pg_advisory_xact_lock(hashtextextended(target::text,0));
        SELECT * INTO phone FROM fv.device WHERE store_id=shop AND id=target FOR UPDATE;
        IF FOUND AND phone.revoked_at IS NULL AND phone.expires_at=(body->>'expires')::timestamptz
           AND phone.owner_limit IS NOT DISTINCT FROM (body->>'limit')::timestamptz THEN
            was:=phone.expires_at::text;
            IF op='revoke' THEN
                PERFORM fv.revoke_device(target,cmd);
                outcome:='saved';
            ELSE
                cap:=(body->>'until')::timestamptz;
                IF cap>clock_timestamp() AND cap<phone.expires_at THEN
                    UPDATE fv.device SET owner_limit=cap,expires_at=cap WHERE id=target AND store_id=shop;
                    UPDATE fv.api_session SET expires_at=least(expires_at,cap) WHERE store_id=shop
                        AND actor_id=target AND kind='device' AND revoked_at IS NULL;
                    outcome:='saved';
                END IF;
            END IF;
        END IF;
    END IF;
    INSERT INTO fv.desk_event(branch,actor,request_id,payload,previous,result)
        VALUES(shop,operator_id,cmd,body,was,outcome);
    RETURN outcome;
END $$;
REVOKE ALL ON FUNCTION desk_roster(),desk_history(bigint),desk_change(uuid,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION desk_roster(),desk_history(bigint),desk_change(uuid,jsonb) TO fv_backend;
COMMIT;
