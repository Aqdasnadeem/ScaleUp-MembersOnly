BEGIN;

CREATE TABLE agent_history (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    business_id UUID NOT NULL REFERENCES businesses(business_id),
    user_id UUID NOT NULL REFERENCES users(user_id),
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    steps JSONB NOT NULL,
    evidence JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_agent_history_owner_created
    ON agent_history (business_id, user_id, created_at DESC, id DESC);

COMMIT;
