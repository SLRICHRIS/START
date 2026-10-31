-- START LOCAL PILOT: Only a demonstrative task-resolution study.
-- Provenance MUST remain separate; do not combine simulated fixture counts with provider-reported counts.
-- The configured payer class is not billing verification. Cost is a tariff estimate only.
SELECT
  experiment_id,
  task_id,
  stage,
  arm,
  source_class,
  payer_class,
  payer_evidence,
  model_reported,
  COUNT(*) AS trials,
  SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) AS responses_completed,
  SUM(CASE WHEN input_tokens IS NOT NULL THEN 1 ELSE 0 END) AS requests_with_usage,
  SUM(CASE WHEN input_tokens IS NOT NULL THEN input_tokens ELSE 0 END) AS total_input_tokens,
  SUM(CASE WHEN output_tokens IS NOT NULL THEN output_tokens ELSE 0 END) AS total_output_tokens,
  SUM(CASE WHEN cached_input_tokens IS NOT NULL THEN cached_input_tokens ELSE 0 END) AS total_cached_input_tokens,
  SUM(CASE WHEN cache_write_tokens IS NOT NULL THEN cache_write_tokens ELSE 0 END) AS total_cache_write_tokens,
  SUM(CASE WHEN estimated_cost_usd IS NOT NULL THEN 1 ELSE 0 END) AS requests_with_price_estimate,
  ROUND(SUM(CAST(estimated_cost_usd AS REAL)), 8) AS estimated_usd_for_priced_requests,
  SUM(CASE WHEN resolved IS NOT NULL THEN 1 ELSE 0 END) AS responses_with_reported_resolution,
  SUM(CASE WHEN resolved = 1 THEN 1 ELSE 0 END) AS reported_resolved,
  ROUND(AVG(CASE WHEN resolved IS NOT NULL THEN CAST(resolved AS REAL) END),4) AS resolution_rate_among_reporting
FROM trials
GROUP BY experiment_id,task_id,stage,arm,source_class,payer_class,payer_evidence,model_reported
ORDER BY stage, task_id, arm, source_class;
