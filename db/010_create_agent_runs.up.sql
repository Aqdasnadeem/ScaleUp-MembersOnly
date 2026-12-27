-- P2-40: Persist agent run history per authenticated user.

BEGIN;

CREATE TABLE agent_runs (
    run_id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    business_id UUID NOT NULL,
    question TEXT NOT NULL,
    tool_calls JSONB NOT NULL DEFAULT '[]'::jsonb,
    evidence JSONB NOT NULL DEFAULT '[]'::jsonb,
    answer TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT pk_agent_runs PRIMARY KEY (run_id),
    CONSTRAINT fk_agent_runs_user_id
        FOREIGN KEY (user_id) REFERENCES users(user_id),
    CONSTRAINT fk_agent_runs_business_id
        FOREIGN KEY (business_id) REFERENCES businesses(business_id)
);

CREATE INDEX idx_agent_runs_user_created
    ON agent_runs (user_id, created_at DESC);

CREATE INDEX idx_agent_runs_business_user
    ON agent_runs (business_id, user_id, created_at DESC);

COMMENT ON TABLE agent_runs IS
    'P2-40: Stores agent questions, tool calls, evidence, and answers per user.';

COMMIT;
