import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.core.config import get_settings
from app.core.errors import AppError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
for noisy in ("httpx", "httpx2", "httpcore", "httpcore2", "google_genai"):  # their URLs can carry tokens
    logging.getLogger(noisy).setLevel(logging.WARNING)
log = logging.getLogger("invoiceguard")

app = FastAPI(title="InvoiceGuard AI", version="1.0.0")


@app.middleware("http")
async def safe_errors(request: Request, call_next):
    try:
        response = await call_next(request)
    except Exception as exc:  # log the type only: messages may quote invoice data
        log.error("unhandled %s on %s %s", type(exc).__name__, request.method, request.url.path)
        return JSONResponse({"detail": "Something went wrong on the server."}, status_code=500)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


app.add_middleware(CORSMiddleware, allow_origins=get_settings().origins,
                   allow_methods=["GET", "POST", "PUT"],
                   allow_headers=["Authorization", "Content-Type"])


@app.exception_handler(AppError)
async def app_error(_: Request, exc: AppError):
    return JSONResponse({"detail": exc.message}, status_code=exc.status_code)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    fields = "; ".join(f"{'.'.join(str(p) for p in e['loc'][1:])}: {e['msg']}" for e in exc.errors())
    return JSONResponse({"detail": f"Invalid input. {fields}"}, status_code=422)


@app.get("/health")
def health():
    s = get_settings()
    return {"status": "ok", "configured": {
        "database": bool(s.database_url),
        "supabase": bool(s.supabase_url and s.supabase_secret_key),
        "gemini": bool(s.gemini_api_key),
        "clerks": bool(s.clerks)}}


app.include_router(router)
