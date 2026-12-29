from fastapi import FastAPI

from app.adoptions.router import router as adoptions_router
from app.config import Environment, get_settings
from app.error_handlers import register_error_handlers
from app.health.router import router as health_router


def create_app() -> FastAPI:
    is_local = get_settings().environment is Environment.LOCAL
    app = FastAPI(
        title="squareCat",
        openapi_url="/openapi.json" if is_local else None,
    )
    register_error_handlers(app)
    app.include_router(health_router)
    app.include_router(adoptions_router, prefix="/v1")
    return app


app = create_app()
