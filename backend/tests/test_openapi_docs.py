"""P2-41 (FR-API-01): /docs describes every endpoint: tag, a written summary, a description and an example response."""
from fastapi.testclient import TestClient

from app.main import app
from tests.test_all_endpoints_require_auth import ROUTES, APIRoute

SPEC = app.openapi()
OPERATIONS = [(method.upper(), path, op) for path, ops in SPEC["paths"].items() for method, op in ops.items()]


def example_of(op):
    for status, response in op["responses"].items():
        if status.startswith("2"):
            for content in response.get("content", {}).values():
                if "example" in content:
                    return content["example"]
                ref = content.get("schema", {}).get("$ref", "")
                if ref:
                    return SPEC["components"]["schemas"][ref.rsplit("/", 1)[1]].get("example")
    return None


def test_every_endpoint_is_documented():
    missing = []
    for method, path, op in OPERATIONS:
        for what, present in (("tag", op.get("tags")), ("description", op.get("description") or op.get("summary")),
                              ("example", example_of(op))):
            if not present:
                missing.append((method, path, what))
    assert missing == []
    # a summary someone wrote, not the one FastAPI makes from the function name
    assert [r.path for r in ROUTES if isinstance(r, APIRoute) and not r.summary] == []


def test_the_agent_endpoint_has_request_and_response_examples():
    schemas = SPEC["components"]["schemas"]
    assert schemas["AskRequest"]["example"]["question"] and schemas["AskResponse"]["example"]["answer"]


def test_docs_page_loads():
    client = TestClient(app)
    assert client.get("/docs").status_code == 200 and client.get("/openapi.json").status_code == 200
