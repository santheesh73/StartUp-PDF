from fastapi import APIRouter

from app.api.v1.endpoints import (
    ai,
    auth,
    comparison,
    documents,
    health,
    jobs,
    optimization,
    security,
    signatures,
    tools,
    upload,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(auth.router, tags=["Authentication"])
api_router.include_router(ai.router, tags=["AI"])
api_router.include_router(tools.router, tags=["Tools"])
api_router.include_router(upload.router, tags=["Files"])
api_router.include_router(jobs.router, tags=["Jobs"])
api_router.include_router(documents.router, tags=["Documents"])
api_router.include_router(signatures.router, tags=["Signatures"])
api_router.include_router(comparison.router, tags=["Comparison"])
api_router.include_router(security.router, tags=["Security"])
api_router.include_router(optimization.router, tags=["Optimization"])
