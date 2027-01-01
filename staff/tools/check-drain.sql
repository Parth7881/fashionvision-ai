-- Run as the maintenance operator after disabling write ingress on every replica.
-- Failure to bypass RLS is an error, never evidence of zero work.
BEGIN READ ONLY;
SET LOCAL statement_timeout = '8s';
SET LOCAL row_security = off;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM fv.intake WHERE state IN ('prepared','received'))
       OR EXISTS (SELECT 1 FROM fv.counter_job WHERE state IN ('prepared','committed')) THEN
        RAISE EXCEPTION 'Unresolved inventory work. Defer restart and reconcile first.'
            USING ERRCODE = '55000';
    END IF;
END
$$;
COMMIT;
