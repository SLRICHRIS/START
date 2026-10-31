CREATE SCHEMA IF NOT EXISTS reporting;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON SCHEMA reporting FROM PUBLIC;
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='start_app') THEN
    CREATE ROLE start_app LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
  END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='start_reporter') THEN
    CREATE ROLE start_reporter NOLOGIN NOSUPERUSER NOBYPASSRLS;
  END IF;
  IF EXISTS (SELECT FROM pg_roles WHERE rolname IN ('start_app','start_reporter') AND (rolsuper OR rolbypassrls)) THEN
    RAISE EXCEPTION 'Runtime/reporting roles must not bypass RLS';
  END IF;
END $$;

-- session_user remains the login identity even if a client executes SET ROLE.
CREATE FUNCTION reporting.current_tenant() RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS $$
  SELECT CASE WHEN session_user='start_app' THEN nullif(current_setting('start.tenant_id',true),'')
    ELSE (SELECT tenant_id FROM public.reporting_principals WHERE role_name=session_user) END
$$;
CREATE FUNCTION reporting.current_mode() RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS $$
  SELECT CASE WHEN session_user='start_app' THEN nullif(current_setting('start.data_mode',true),'')
    ELSE (SELECT data_mode FROM public.reporting_principals WHERE role_name=session_user) END
$$;
REVOKE ALL ON FUNCTION reporting.current_tenant(), reporting.current_mode() FROM PUBLIC;
GRANT USAGE ON SCHEMA reporting TO start_app, start_reporter;
GRANT EXECUTE ON FUNCTION reporting.current_tenant(), reporting.current_mode() TO start_app, start_reporter;

DO $$ DECLARE t text; BEGIN
  FOREACH t IN ARRAY ARRAY['journeys','inference_events','outcome_events','rate_cards','invoice_lines','event_outbox'] LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY',t);
    EXECUTE format('ALTER TABLE public.%I FORCE ROW LEVEL SECURITY',t);
    EXECUTE format('CREATE POLICY scope_isolation ON public.%I USING (tenant_id=reporting.current_tenant() AND data_mode=reporting.current_mode()) WITH CHECK (tenant_id=reporting.current_tenant() AND data_mode=reporting.current_mode())',t);
    EXECUTE format('GRANT SELECT, INSERT ON public.%I TO start_app',t);
  END LOOP;
END $$;
GRANT SELECT ON api_keys, schema_metadata TO start_app;
GRANT USAGE, SELECT ON SEQUENCE event_outbox_sequence_seq TO start_app;
GRANT SELECT ON journeys, inference_events, outcome_events, rate_cards, invoice_lines TO start_reporter;

CREATE EXTENSION IF NOT EXISTS btree_gist;
ALTER TABLE rate_cards ADD CONSTRAINT rate_intervals_do_not_overlap
EXCLUDE USING gist (tenant_id WITH =, data_mode WITH =, provider WITH =, model WITH =, service_tier WITH =,
  tstzrange(occurred_at, valid_to, '[)') WITH &&);

CREATE VIEW reporting.usage WITH (security_invoker=true) AS
SELECT event_id, journey_id, data_mode, occurred_at AT TIME ZONE 'UTC' AS occurred_at,
       (occurred_at AT TIME ZONE 'UTC')::date AS usage_date, ingested_at AT TIME ZONE 'UTC' AS ingested_at,
       platform, stakeholder, stakeholder_step, stage, payer, beneficiary, provider, model, service_tier,
       status, usage_evidence, input_tokens, output_tokens, cached_input_tokens, cache_write_tokens,
       reasoning_output_tokens, input_tokens+output_tokens AS total_tokens, latency_ms,
       estimated_cost_usd, rate_card_id,
       CASE WHEN input_tokens IS NOT NULL THEN 1 ELSE 0 END AS has_usage,
       CASE WHEN estimated_cost_usd IS NOT NULL THEN 1 ELSE 0 END AS is_priced,
       CASE WHEN status='error' THEN 1 ELSE 0 END AS is_error,
       GREATEST(0, EXTRACT(epoch FROM ingested_at-occurred_at)*1000)::double precision AS ingestion_delay_ms
FROM public.inference_events;

CREATE VIEW reporting.journeys WITH (security_invoker=true) AS
SELECT journey_id, data_mode, occurred_at AT TIME ZONE 'UTC' AS occurred_at,
       (occurred_at AT TIME ZONE 'UTC')::date AS journey_date,
       platform, stakeholder, policy_arm, experiment_id FROM public.journeys;

CREATE VIEW reporting.outcomes WITH (security_invoker=true) AS
SELECT event_id, journey_id, data_mode, occurred_at AT TIME ZONE 'UTC' AS occurred_at, booked, fulfilled, retained, resolved,
       revenue_usd, non_ai_variable_cost_usd,
       revenue_usd-non_ai_variable_cost_usd AS reported_pre_ai_contribution_usd
FROM public.outcome_events;

CREATE VIEW reporting.invoices WITH (security_invoker=true) AS
SELECT event_id, data_mode, provider, payer, period_start AT TIME ZONE 'UTC' AS period_start,
       period_end AT TIME ZONE 'UTC' AS period_end, amount_usd, settlement
FROM public.invoice_lines;

CREATE VIEW reporting.stages AS
SELECT * FROM (VALUES ('Discovery',1),('Consideration',2),('Booking',3),('Fulfilment',4),('Support',5),('Retention',6)) AS t(stage,stage_order);

CREATE VIEW reporting.stakeholders AS
SELECT * FROM (VALUES ('patient','Patient'),('doctor','Doctor'),('phlebotomist','Phlebotomist'),
 ('laboratory','Laboratory'),('corporate_group','Corporate / Group'),('customer','Customer'),
 ('operator','Operator'),('platform','Platform'),('partner','Partner'),('unknown','Unknown')) AS t(stakeholder,stakeholder_label);

CREATE VIEW reporting.dates AS
SELECT day::date AS date FROM generate_series((CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date-3650,
       (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date+1, interval '1 day') AS day;

CREATE VIEW reporting.freshness WITH (security_invoker=true) AS
SELECT reporting.current_mode() AS data_mode, CURRENT_TIMESTAMP AT TIME ZONE 'UTC' AS queried_at,
       MAX(ingested_at) AT TIME ZONE 'UTC' AS latest_ingested_at,
       MAX(occurred_at) AT TIME ZONE 'UTC' AS latest_occurred_at,
       EXTRACT(epoch FROM CURRENT_TIMESTAMP-MAX(ingested_at))::double precision AS ingest_idle_seconds,
       COUNT(*) AS total_requests FROM public.inference_events;

GRANT SELECT ON ALL TABLES IN SCHEMA reporting TO start_reporter;

