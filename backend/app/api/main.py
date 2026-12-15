from fastapi import APIRouter

from app.api.routes import app_map, burp, exchanges, filter, projects, scope, utils

api_router = APIRouter()
api_router.include_router(utils.router)
api_router.include_router(projects.router)
api_router.include_router(scope.router)
api_router.include_router(burp.router)
api_router.include_router(exchanges.router)
api_router.include_router(filter.router)
api_router.include_router(app_map.router)
