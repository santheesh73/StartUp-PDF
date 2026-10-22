from fastapi import APIRouter

from app.api.v1.endpoints import health, jobs, tools

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(jobs.router, tags=["Jobs"])
api_router.include_router(tools.router, tags=["Tools"])
