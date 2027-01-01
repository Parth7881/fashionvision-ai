-- psql job. Use only a dedicated NOINHERIT login in fv_stock_audit.
\set ON_ERROR_STOP on
BEGIN;
SET LOCAL ROLE fv_stock_audit;
SET LOCAL statement_timeout='5min';
SET LOCAL lock_timeout='3s';
SELECT checked,held,held>0 AS alert FROM fv.audit_stock() \gset
COMMIT;
\echo checked=:checked held=:held
\if :alert
 -- Fail the job only after persisting the hold.
 DO $$ BEGIN RAISE EXCEPTION 'unresolved_stock_hold'; END $$;
\endif
