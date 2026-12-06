CREATE TABLE IF NOT EXISTS schema_migrations(version integer PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS artifacts (
  hash text PRIMARY KEY, kind text NOT NULL, content text NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_jobs (
  id text PRIMARY KEY, source text NOT NULL, call_id text NOT NULL, revision bigint NOT NULL,
  policy_hash text NOT NULL REFERENCES artifacts(hash), model_hash text NOT NULL REFERENCES artifacts(hash),
  payload_hash text NOT NULL, call_json text NOT NULL, context_json text NOT NULL,
  status text NOT NULL CHECK(status IN ('QUEUED','RUNNING','COMPLETED','FAILED')),
  attempts integer NOT NULL DEFAULT 0, lease_token text, lease_until timestamptz,
  available_at timestamptz NOT NULL DEFAULT now(), created_at timestamptz NOT NULL DEFAULT now(),
  completed_at timestamptz, result_json text, error_code text,
  UNIQUE(source,call_id,revision,policy_hash,model_hash)
);
CREATE INDEX IF NOT EXISTS audit_jobs_claim ON audit_jobs(status,available_at,lease_until);
CREATE INDEX IF NOT EXISTS audit_jobs_created ON audit_jobs(created_at DESC,id);
CREATE TABLE IF NOT EXISTS review_actions (
  id text PRIMARY KEY, audit_id text NOT NULL REFERENCES audit_jobs(id),
  disposition text NOT NULL CHECK(disposition IN ('confirmed','disputed','closed')),
  reason text NOT NULL, actor text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO schema_migrations(version) VALUES(1) ON CONFLICT DO NOTHING;
