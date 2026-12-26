CREATE TABLE IF NOT EXISTS prediction_request (
    request_id uuid PRIMARY KEY,
    received_at timestamptz NOT NULL,
    endpoint text NOT NULL,
    service_mode text NOT NULL,
    requested_model text NOT NULL,
    operating_point text NOT NULL,
    input_kind text NOT NULL CHECK (input_kind IN ('text', 'pdf')),
    input_sha256 char(64) NOT NULL,
    input_chars integer,
    input_bytes integer,
    input_text text,
    oov_rate double precision,
    oov_validation_percentile double precision,
    http_status integer NOT NULL,
    error text,
    served_model text,
    fallback_reason text,
    total_latency_ms double precision NOT NULL
);
CREATE INDEX IF NOT EXISTS prediction_request_received_at ON prediction_request (received_at);

CREATE TABLE IF NOT EXISTS model_run (
    run_id bigserial PRIMARY KEY,
    request_id uuid NOT NULL REFERENCES prediction_request (request_id) ON DELETE CASCADE,
    role text NOT NULL CHECK (role IN ('served', 'shadow', 'llm_attempt')),
    model_name text NOT NULL,
    model_version text,
    operating_point text NOT NULL,
    status text NOT NULL CHECK (status IN ('ok', 'timeout', 'error', 'malformed', 'budget', 'skipped')),
    error text,
    latency_ms double precision,
    cost_usd double precision,
    segments_total integer,
    segments_not_classified integer,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS model_run_request ON model_run (request_id);
CREATE INDEX IF NOT EXISTS model_run_created_at ON model_run (created_at);

CREATE TABLE IF NOT EXISTS flagged_clause (
    run_id bigint NOT NULL REFERENCES model_run (run_id) ON DELETE CASCADE,
    segment_index integer NOT NULL,
    span_start integer NOT NULL,
    span_end integer NOT NULL,
    label text NOT NULL,
    score double precision NOT NULL,
    PRIMARY KEY (run_id, segment_index, label)
);
