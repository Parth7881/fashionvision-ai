BEGIN;
SET LOCAL ROLE fv_owner;
SET LOCAL search_path=fv,pg_catalog;
CREATE INDEX pairing_code ON edition(store_id,garment_type,display_code)
 WHERE published_at IS NOT NULL AND retired_at IS NULL;

-- No direct write privilege. Session identity is set by the authenticated API.
CREATE FUNCTION review_pair(
 top_code text, bottom_code text, action text, expected bigint,
 top_id uuid, top_rev int, bottom_id uuid, bottom_rev int
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
 branch uuid := fv.store_id();
 actor uuid := fv.actor_id();
 item record;
 choices jsonb := '[]'::jsonb;
 current_decision text;
 current_version bigint;
BEGIN
 IF current_setting('fv.kind',true) IS DISTINCT FROM 'staff'
    OR action IS NULL OR action NOT IN ('inspect','approved','excluded','neutral')
 THEN RAISE insufficient_privilege; END IF;
 PERFORM 1 FROM fv.membership WHERE store_id=branch AND account_id=actor
   AND revoked_at IS NULL AND staff_role IN ('owner','catalogue_editor') FOR SHARE;
 IF NOT FOUND THEN RAISE insufficient_privilege; END IF;
 IF action<>'inspect' THEN
   PERFORM 1 FROM fv.store WHERE id=branch FOR UPDATE;
 END IF;
 FOR item IN
   SELECT s.variant_id AS top,s.revision AS tr,p.variant_id AS bottom,p.revision AS br,
    s.collection,s.category,s.brand AS sb,s.colour AS sc,s.size_label AS ss,
    p.brand AS pb,p.colour AS pc,p.size_label AS ps
   FROM fv.edition s JOIN fv.edition p USING(store_id,collection,category)
   WHERE s.store_id=branch AND s.garment_type='shirt' AND p.garment_type='trousers'
     AND s.display_code=top_code AND p.display_code=bottom_code
     AND s.published_at IS NOT NULL AND p.published_at IS NOT NULL
     AND s.retired_at IS NULL AND p.retired_at IS NULL
     AND (action='inspect' OR (s.variant_id,s.revision,p.variant_id,p.revision)=(top_id,top_rev,bottom_id,bottom_rev))
   ORDER BY s.variant_id,p.variant_id LIMIT 41 FOR SHARE OF s,p
 LOOP
   SELECT decision,version INTO current_decision,current_version FROM fv.pairing_review
    WHERE (store_id,shirt,shirt_revision,trousers,trousers_revision)
    =(branch,item.top,item.tr,item.bottom,item.br) ORDER BY version DESC LIMIT 1;
   current_version:=coalesce(current_version,0);
   IF action<>'inspect' THEN
     IF current_version IS DISTINCT FROM expected THEN RETURN NULL; END IF;
     IF action IS DISTINCT FROM current_decision THEN
       INSERT INTO fv.pairing_review(store_id,collection,category,shirt,shirt_revision,
          trousers,trousers_revision,decision,reviewer)
         VALUES(branch,item.collection,item.category,item.top,item.tr,item.bottom,item.br,action,actor)
         RETURNING version,decision INTO current_version,current_decision;
     END IF;
   END IF;
   choices:=choices || jsonb_build_object(
      'shirt',jsonb_build_object('variant_id',item.top,'revision',item.tr,'brand',item.sb,'colour',item.sc,'size',item.ss),
      'trousers',jsonb_build_object('variant_id',item.bottom,'revision',item.br,'brand',item.pb,'colour',item.pc,'size',item.ps),
      'collection',item.collection,'category',item.category,'decision',coalesce(current_decision,'neutral'),
      'version',current_version::text);
 END LOOP;
 IF action<>'inspect' AND jsonb_array_length(choices)<>1 THEN RETURN NULL; END IF;
 RETURN choices;
END $$;
REVOKE ALL ON FUNCTION review_pair(text,text,text,bigint,uuid,int,uuid,int) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION review_pair(text,text,text,bigint,uuid,int,uuid,int) TO fv_backend;
COMMIT;
