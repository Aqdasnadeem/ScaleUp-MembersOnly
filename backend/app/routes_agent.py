"""P2-35: POST /agent/ask. The business comes ONLY from the token (auth.current_business_id); extra body fields
such as business_id are ignored. Order of checks: auth (401) -> body validation (422) -> GEMINI_API_KEY (503) -> run."""
import logging
import uuid
from typing import Any, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field

from .agent.gemini import GeminiModel, gemini_api_key
from .agent.graph import run_agent
from .auth import current_business_id, current_user_id
from .routes_agent_history import AgentRunCreate, save_agent_run
from .routes_uploads import get_conn

router = APIRouter(prefix="/agent", tags=["agent"])
logger = logging.getLogger("app.agent")


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000, description="The question, 1 to 1000 characters.")

    model_config = ConfigDict(json_schema_extra={"example": {"question": "What do customers say about delivery?"}})


class AgentStep(BaseModel):
    step: int = Field(description="1-based step number (one tool call).")
    tool: str
    input: dict = Field(description="Tool arguments (replaced by {'truncated': ...} when longer than 500 characters).")
    result: str = Field(description="Short summary of the tool result (at most about 200 characters).")
    duration_ms: int = 0
    evidence_ids: List[str] = Field(default_factory=list, description="Ids of the evidence items this step returned.")


class AgentEvidence(BaseModel):
    model_config = ConfigDict(extra="allow")                  # tools add their own detail fields (text, values, ...)
    id: str = Field(description="Stable evidence id.")
    source: str
    tool: Optional[str] = None
    step: Optional[int] = None


class AskResponse(BaseModel):
    answer: str
    steps: List[AgentStep]
    evidence: List[AgentEvidence]
    status: Literal["completed", "max_steps", "failed"]

    model_config = ConfigDict(json_schema_extra={"example": {
        "answer": "Customers mention late delivery (feedback:101).",
        "steps": [{"step": 1, "tool": "search_relevant_feedback", "input": {"query": "delivery"},
                   "result": "{\"query\": \"delivery\", \"evidence\": [...]}", "duration_ms": 1,
                   "evidence_ids": ["feedback:101"]}],
        "evidence": [{"id": "feedback:101", "source": "feedback", "tool": "search_relevant_feedback", "step": 1,
                      "text": "rating 2: Delivery was late."}],
        "status": "completed",
    }})


def get_agent_model():
    """Returns the model, or None when GEMINI_API_KEY is not set. It must NOT raise here: a dependency error is sent
    before FastAPI reports body-validation errors, so a missing key would hide the 422 for a bad question.
    The 503 is raised inside the endpoint, after the request has been validated."""
    key = gemini_api_key()
    return GeminiModel(key) if key else None


def business_currency(conn, business_id):
    """The signed-in business's currency, or None. business_id is the one from the token."""
    cur = conn.cursor()
    cur.execute("select currency from businesses where business_id = %s", (business_id,))
    row = cur.fetchone()
    return row[0] if row else None


def _save_history(conn, business_id, user_id, question, response):
    """P2-40: keep the run for this user's history. A failed run has no answer of its own and is not kept. History must
    never cost the user the answer, so any problem is only logged, by exception class name (no question, no data)."""
    if response["status"] == "failed" or not (response["answer"] or "").strip():
        return
    try:
        run = AgentRunCreate(question=question, answer=response["answer"],
                             tool_calls=jsonable_encoder(response["steps"]),
                             evidence=jsonable_encoder(response["evidence"]))
        save_agent_run(run, user_id=user_id, business_id=business_id, conn=conn)
    except Exception as exc:
        logger.warning("agent history save failed business_id=%s error=%s", business_id, type(exc).__name__)
        try:
            conn.rollback()
        except Exception:
            pass


@router.post(
    "/ask",
    response_model=AskResponse,
    summary="Ask the business assistant a question",
    description=(
        "Runs the agent for the signed-in business (the business comes from the bearer token, never from the body). "
        "The agent picks tools, runs them and answers from their evidence. `steps` is the log of tool calls and "
        "`evidence` lists the records used. `status` is `completed`, `max_steps` (the step limit was reached; the "
        "answer summarises the evidence found so far) or `failed` (the model could not be used; the answer is a "
        "polite message). Errors: 401 no/invalid token, 422 invalid question, 503 agent not configured."
    ),
    responses={401: {"description": "Missing or invalid token"}, 503: {"description": "agent not configured"}},
)
def ask(
    request: AskRequest,
    business_id: uuid.UUID = Depends(current_business_id),
    user_id: uuid.UUID = Depends(current_user_id),
    conn=Depends(get_conn),
    model=Depends(get_agent_model),
):
    if model is None:
        raise HTTPException(503, "agent not configured")
    response = run_agent(model, conn, business_id, request.question, currency=business_currency(conn, business_id))
    _save_history(conn, business_id, user_id, request.question, response)
    return response
