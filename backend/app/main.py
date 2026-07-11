from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.services.score_service import BenchmarkLoadError, get_score_service

app = FastAPI(
    title="How Cooked Am I Backend",
    description="Scoring API for the Canadian finance roast card app.",
    version="1.0.0",
)


# Custom middleware to handle OPTIONS requests properly
class OptionsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method == "OPTIONS":
            return Response(status_code=200)
        return await call_next(request)


# Add OPTIONS middleware first
app.add_middleware(OptionsMiddleware)

# Set up CORS - Expanded configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
        *settings.CORS_ORIGINS,
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["Content-Type", "Authorization", "Accept", "Origin", "X-Requested-With", "X-CSRF-Token"],
    expose_headers=["Content-Type", "Authorization"],
    max_age=600,  # 10 minutes cache for preflight requests
)

# Include API router
app.include_router(api_router, prefix="/api")


@app.get("/")
async def root():
    """Service metadata endpoint."""
    return {"name": "CanadianStats API", "status": "online", "version": "1.0.0"}


@app.get("/health")
async def health():
    """Confirm the API and committed benchmark artifact are ready."""
    try:
        service = get_score_service()
        return {
            "status": "healthy",
            "benchmark_schema_version": service.artifact_schema_version,
            "provinces": len(service.income_benchmarks),
        }
    except BenchmarkLoadError as exc:
        return Response(content=str(exc), status_code=503, media_type="text/plain")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=settings.ENVIRONMENT == "development")
