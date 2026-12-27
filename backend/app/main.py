import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .routes_auth import router as auth_router
from .routes_analytics import router as analytics_router
from .routes_anomalies import router as anomalies_router
from .routes_inventory_alerts import router as inventory_alerts_router
from .routes_inventory_history import router as inventory_history_router
from .routes_admin import router as admin_router
from .billing import router as billing_router
from .routes_uploads import router as uploads_router
from .routes_sales import router as sales_router
from .routes_products import router as products_router
from .routes_expenses import router as expenses_router
from .routes_feedback import router as feedback_router
from .routes_feedback_topics import router as feedback_topics_router
from .routes_embedding_search import router as embedding_search_router
from .routes_agent import router as agent_router
from .routes_agent_history import router as agent_history_router

app = FastAPI(title="Scale Up API", version="0.2")          # OpenAPI docs at /docs (FR-API-01)
# The Next.js app runs on another port in development; list the allowed origins in CORS_ORIGINS (comma separated).
app.add_middleware(CORSMiddleware, allow_origins=[o for o in os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(",") if o],
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth_router)
app.include_router(uploads_router)
app.include_router(analytics_router)
app.include_router(anomalies_router)
app.include_router(inventory_alerts_router)
app.include_router(inventory_history_router)
app.include_router(admin_router)
app.include_router(billing_router)
app.include_router(sales_router)          # P2-23: /analytics/sales/kpis, /analytics/sales/trend
app.include_router(products_router)       # P2-24: /analytics/products/ranking
app.include_router(expenses_router)       # P2-27/P2-28: /expenses/categories, /expenses/categories/{category}/entries
app.include_router(feedback_router)       # P2-52: /analytics/feedback/summary, /analytics/feedback/topic/{topic}
app.include_router(feedback_topics_router)  # P2-32: /analytics/feedback/topics, /analytics/feedback/topics/{topic_label}
app.include_router(embedding_search_router)  # P2-33: POST /analytics/feedback/search (real embeddings, see app/embeddings.py)
app.include_router(agent_router)  # P2-35: POST /agent/ask (skeleton, stub tools)
app.include_router(agent_history_router)  # P2-40
