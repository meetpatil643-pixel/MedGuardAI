import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException

from api.routes import router
from services.responses import ApiError, fail, ok
from prescription_engine.ocr import ocr_status

log = logging.getLogger("mediguard")
app = FastAPI(title="MediGuard API", version="0.1.0")
app.include_router(router)
MAX_REQUEST = 34 * 1024 * 1024  # four 8 MB images plus multipart overhead


@app.middleware("http")
async def guard(request: Request, call_next):
    """Size limit, no caching of medical data, and no exception text (which may hold data) in logs."""
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > MAX_REQUEST:
        return fail(413, "request_too_large", "Request body is too large")
    try:
        response = await call_next(request)
    except Exception as exc:
        log.error("Unhandled %s on %s", type(exc).__name__, request.method)
        response = fail(500, "internal_error", "Unexpected server error")
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health():
    return ok({"status": "ok", "ocr": ocr_status()})


@app.exception_handler(ApiError)
def api_error(_: Request, exc: ApiError):
    return fail(exc.status, exc.code, exc.message, exc.details)


@app.exception_handler(RequestValidationError)
def validation_error(_: Request, exc: RequestValidationError):
    details = [{"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]} for e in exc.errors()]
    return fail(422, "validation_error", "Request validation failed", details)


@app.exception_handler(HTTPException)
def http_error(_: Request, exc: HTTPException):
    return fail(exc.status_code, "http_error", str(exc.detail))
