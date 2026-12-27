"""Semantic search over feedback, always scoped to the authenticated business."""
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .auth import current_business_id
from .routes_uploads import get_conn
from .semantic_search import search_feedback

from .api_docs import api
from .api_examples.routes_embedding_search import SEARCH_EXAMPLE

router = APIRouter(prefix="/analytics/feedback", tags=["feedback analytics"])


class SemanticSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=10000)
    limit: int = Field(default=10, ge=1, le=50)


@router.post("/search", **api("Semantic search over reviews", SEARCH_EXAMPLE, description='Returns the reviews whose meaning is nearest to the query. There is no relevance threshold.'))
def feedback_search(
    request: SemanticSearchRequest,
    business_id: uuid.UUID = Depends(current_business_id),
    conn=Depends(get_conn),
):
    try:
        items = search_feedback(
            conn, business_id, request.query, limit=request.limit
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"items": items}
