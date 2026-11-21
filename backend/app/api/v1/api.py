from fastapi import APIRouter

from app.api.v1.endpoints import documents, health, jobs, tools, upload

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(tools.router, tags=["Tools"])
api_router.include_router(upload.router, tags=["Files"])
api_router.include_router(jobs.router, tags=["Jobs"])
api_router.include_router(documents.router, tags=["Documents"])
