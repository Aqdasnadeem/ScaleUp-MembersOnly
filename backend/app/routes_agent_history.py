"""P2-40: User-scoped agent run history API."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from psycopg2.extras import Json

from .auth import current_business_id, current_user_id
from .routes_uploads import get_conn

from .api_docs import api
from .api_examples.routes_agent_history import HISTORY_EXAMPLE, HISTORY_ONE_EXAMPLE, HISTORY_SAVE_EXAMPLE

router = APIRouter(prefix="/agent/history", tags=["agent history"])


class AgentRunCreate(BaseModel):
    question: str = Field(..., min_length=1)
    tool_calls: list[Any] = Field(default_factory=list)
    evidence: list[Any] = Field(default_factory=list)
    answer: str


def verify_user(cursor, user_id: uuid.UUID, business_id: uuid.UUID):
    cursor.execute(
        """
        SELECT 1
        FROM users
        WHERE user_id = %s AND business_id = %s
        """,
        (user_id, business_id),
    )
    if cursor.fetchone() is None:
        raise HTTPException(401, "invalid user")


@router.post("", **api("Save an agent run", HISTORY_SAVE_EXAMPLE, description='Stores one run for the signed-in user. POST /agent/ask already does this itself.'))
def save_agent_run(
    payload: AgentRunCreate,
    user_id: uuid.UUID = Depends(current_user_id),
    business_id: uuid.UUID = Depends(current_business_id),
    conn=Depends(get_conn),
):
    cursor = conn.cursor()
    verify_user(cursor, user_id, business_id)

    cursor.execute(
        """
        INSERT INTO agent_runs
            (user_id, business_id, question, tool_calls, evidence, answer)
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING run_id, created_at
        """,
        (
            user_id,
            business_id,
            payload.question,
            Json(payload.tool_calls),
            Json(payload.evidence),
            payload.answer,
        ),
    )

    run_id, created_at = cursor.fetchone()
    conn.commit()

    return {
        "run_id": str(run_id),
        "question": payload.question,
        "tool_calls": payload.tool_calls,
        "evidence": payload.evidence,
        "answer": payload.answer,
        "created_at": created_at.isoformat(),
    }


@router.get("", **api("My question history", HISTORY_EXAMPLE, description="The signed-in user's own runs, newest first."))
def get_agent_history(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user_id: uuid.UUID = Depends(current_user_id),
    business_id: uuid.UUID = Depends(current_business_id),
    conn=Depends(get_conn),
):
    cursor = conn.cursor()
    verify_user(cursor, user_id, business_id)

    cursor.execute(
        """
        SELECT run_id, question, tool_calls, evidence, answer, created_at
        FROM agent_runs
        WHERE user_id = %s AND business_id = %s
        ORDER BY created_at DESC, run_id DESC
        LIMIT %s OFFSET %s
        """,
        (user_id, business_id, limit, offset),
    )

    rows = cursor.fetchall()

    return {
        "items": [
            {
                "run_id": str(run_id),
                "question": question,
                "tool_calls": tool_calls,
                "evidence": evidence,
                "answer": answer,
                "created_at": created_at.isoformat(),
            }
            for run_id, question, tool_calls, evidence, answer, created_at in rows
        ],
        "limit": limit,
        "offset": offset,
    }


@router.get("/{run_id}", **api("One saved run", HISTORY_ONE_EXAMPLE, description="Another user's run is a 404.", errors=(401, 403, 404)))
def get_agent_run(
    run_id: uuid.UUID,
    user_id: uuid.UUID = Depends(current_user_id),
    business_id: uuid.UUID = Depends(current_business_id),
    conn=Depends(get_conn),
):
    cursor = conn.cursor()
    verify_user(cursor, user_id, business_id)

    cursor.execute(
        """
        SELECT run_id, question, tool_calls, evidence, answer, created_at
        FROM agent_runs
        WHERE run_id = %s AND user_id = %s AND business_id = %s
        """,
        (run_id, user_id, business_id),
    )

    row = cursor.fetchone()
    if row is None:
        raise HTTPException(404, "agent run not found")

    run_id, question, tool_calls, evidence, answer, created_at = row

    return {
        "run_id": str(run_id),
        "question": question,
        "tool_calls": tool_calls,
        "evidence": evidence,
        "answer": answer,
        "created_at": created_at.isoformat(),
    }
