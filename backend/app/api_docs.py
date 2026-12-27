"""P2-41: OpenAPI (/docs) metadata for the routes. Documentation only: nothing here changes what a route accepts or
returns (that is why `responses` examples are used and not `response_model`, which would filter the output)."""

ERRORS = {
    400: "The change is not allowed", 401: "Missing or invalid token (or wrong email/password)",
    402: "Plan limit reached", 403: "Not allowed: suspended business or wrong role", 404: "Not found",
    409: "Conflict with existing data", 413: "File too large", 415: "Only CSV files are accepted",
    501: "Not implemented yet",
}


def api(summary, example, *, description=None, status=200, errors=(401, 403), media="application/json"):
    """Keyword arguments for a route decorator: @router.get("/x", **api("Title", {...}))."""
    responses = {status: {"description": "Success", "content": {media: {"example": example}}}}
    responses.update({code: {"description": ERRORS[code]} for code in errors})
    out = {"summary": summary, "responses": responses}
    if description:
        out["description"] = description
    return out
