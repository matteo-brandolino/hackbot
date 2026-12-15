from fastapi import APIRouter

from app.api.routes import (
    app_map,
    burp,
    exchanges,
    filter,
    llm,
    notes,
    projects,
    scope,
    suggestions,
    utils,
)

api_router = APIRouter()
api_router.include_router(utils.router)
api_router.include_router(projects.router)
api_router.include_router(scope.router)
api_router.include_router(burp.router)
api_router.include_router(exchanges.router)
api_router.include_router(filter.router)
api_router.include_router(app_map.router)
api_router.include_router(suggestions.router)
api_router.include_router(llm.router)
api_router.include_router(notes.router)
