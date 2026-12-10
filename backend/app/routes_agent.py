"""Authenticated agent questions and user-scoped history."""
import logging
import uuid

import httpx
import jwt
import ollama
import psycopg2.extras
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from . import config
from .agent import AgentFailure, run_agent
from .routes_uploads import get_conn

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/agent", tags=["agent"])


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=2000)

    @field_validator("question")
    @classmethod
    def nonempty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Enter a question.")
        return value


def identity(authorization: str = Header(default="")) -> tuple[uuid.UUID, uuid.UUID]:
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "missing token")
    try:
        claims = jwt.decode(authorization[7:], config.jwt_secret(), algorithms=["HS256"])
        if claims.get("role", "business_user") != "business_user":
            raise HTTPException(403, "business user access required")
        return uuid.UUID(claims["business_id"]), uuid.UUID(claims["sub"])
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        raise HTTPException(401, "invalid token")


def verify_user(conn, owner: tuple[uuid.UUID, uuid.UUID]) -> None:
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM users u JOIN businesses b USING (business_id) WHERE u.business_id = %s AND u.user_id = %s AND u.role = 'business_user' AND u.is_active AND b.status = 'active'", owner)
    if cursor.fetchone() is None:
        raise HTTPException(401, "invalid token")


@router.post("/questions")
def ask(body: Question, owner=Depends(identity), conn=Depends(get_conn)):
    verify_user(conn, owner)
    try:
        result = run_agent(body.question, owner[0], conn)
    except (AgentFailure, httpx.HTTPError, ollama.ResponseError, ValueError) as exc:
        logger.warning("Agent request failed: %s", type(exc).__name__)
        raise HTTPException(503, "The assistant could not complete your question. Please try again.") from exc
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO agent_history (business_id, user_id, question, answer, steps, evidence)
           VALUES (%s, %s, %s, %s, %s, %s) RETURNING id, created_at""",
        (*owner, body.question, result["answer"], psycopg2.extras.Json(result["steps"]),
         psycopg2.extras.Json(result["evidence"])),
    )
    item_id, created_at = cursor.fetchone()
    conn.commit()
    return {"id": str(item_id), "question": body.question, **result, "created_at": created_at.isoformat()}


@router.get("/history")
def history(limit: int = Query(50, ge=1, le=100), owner=Depends(identity), conn=Depends(get_conn)):
    verify_user(conn, owner)
    cursor = conn.cursor()
    cursor.execute(
        """SELECT id, question, answer, steps, evidence, created_at FROM agent_history
           WHERE business_id = %s AND user_id = %s
           ORDER BY created_at DESC, id DESC LIMIT %s""",
        (*owner, limit),
    )
    return {"items": [
        {"id": str(row[0]), "question": row[1], "answer": row[2],
         "steps": row[3], "evidence": row[4], "created_at": row[5].isoformat()}
        for row in cursor.fetchall()
    ]}
