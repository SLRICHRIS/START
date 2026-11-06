ALTER TABLE public.governance_observations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.governance_observations FORCE ROW LEVEL SECURITY;
CREATE POLICY scope_isolation ON public.governance_observations
USING (tenant_id=reporting.current_tenant() AND data_mode=reporting.current_mode())
WITH CHECK (tenant_id=reporting.current_tenant() AND data_mode=reporting.current_mode());
GRANT SELECT, INSERT ON public.governance_observations TO start_app;
GRANT SELECT ON public.governance_observations TO start_reporter;

CREATE VIEW reporting.governance WITH (security_invoker=true) AS
SELECT event_id, data_mode, occurred_at AT TIME ZONE 'UTC' AS occurred_at,
       (occurred_at AT TIME ZONE 'UTC')::date AS observation_date,
       team, service, access_route, approval_status, approval_reference,
       funding_basis, funding_reference, claimed_provider, claimed_model, model_evidence, model_reference,
       data_classification, data_review_status, data_review_reference, approved_budget_status,
       fallback_service, fallback_approval_status, fallback_reference,
       allowance_unit, allowance_remaining, allowance_limit, usage_evidence,
       input_tokens, output_tokens, input_tokens+output_tokens AS total_tokens,
       enterprise_charge_usd, charge_reference, reporting_source,
       CASE WHEN approval_status='unapproved' THEN 1 ELSE 0 END AS is_unapproved,
       CASE WHEN approval_status='unknown' THEN 1 ELSE 0 END AS approval_unknown,
       CASE WHEN access_route='third_party' THEN 1 ELSE 0 END AS is_third_party,
       CASE WHEN approval_status='unapproved' AND data_classification IN ('confidential','restricted')
            THEN 1 ELSE 0 END AS sensitive_unapproved,
       CASE WHEN access_route IN ('third_party','consumer_chat') AND approved_budget_status='exhausted'
            THEN 1 ELSE 0 END AS external_after_exhaustion,
       CASE WHEN approved_budget_status='exhausted' AND fallback_approval_status<>'approved'
            THEN 1 ELSE 0 END AS exhausted_without_fallback,
       CASE WHEN input_tokens IS NOT NULL THEN 1 ELSE 0 END AS has_usage,
       CASE WHEN enterprise_charge_usd IS NOT NULL THEN 1 ELSE 0 END AS has_charge,
       CASE WHEN approval_status<>'approved' THEN 'request_service_approval'
            WHEN data_classification<>'public' AND data_review_status<>'reviewed' THEN 'request_data_handling_review'
            WHEN approved_budget_status='exhausted' AND fallback_approval_status='approved' THEN 'request_approved_fallback'
            WHEN approved_budget_status='exhausted' THEN 'request_budget_or_approved_fallback'
            WHEN approved_budget_status='near_limit' THEN 'review_budget_before_exhaustion'
            ELSE 'monitor_reported_use' END AS suggested_action
FROM public.governance_observations;
GRANT SELECT ON reporting.governance TO start_reporter;
