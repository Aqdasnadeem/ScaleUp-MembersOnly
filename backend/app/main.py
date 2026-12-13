import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .routes_auth import router as auth_router
from .routes_uploads import router as uploads_router
from .routes_inventory_alerts import router as inventory_alerts_router
from .routes_inventory_history import router as inventory_history_router
from .routes_feedback_topics import router as feedback_topics_router
from .routes_expenses import router as expenses_router
from .routes_embedding_search import router as embedding_search_router

app = FastAPI(title="Scale Up API", version="0.2")          # OpenAPI docs at /docs (FR-API-01)
# The Next.js app runs on another port in development; list the allowed origins in CORS_ORIGINS (comma separated).
app.add_middleware(CORSMiddleware, allow_origins=[o for o in os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(",") if o],
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth_router)
app.include_router(uploads_router)
app.include_router(inventory_alerts_router)   # P2-25: /analytics/inventory/alerts, /products
app.include_router(inventory_history_router)  # P2-26: /analytics/inventory/products/{id}/history
app.include_router(feedback_topics_router)  # P2-32
app.include_router(expenses_router)  # P2-27/P2-28: /expenses
app.include_router(embedding_search_router)  # P2-34: /analytics/feedback/search
