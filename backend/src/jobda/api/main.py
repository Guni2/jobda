from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from jobda.api.admin import router as admin
from jobda.api.public import router as public
from jobda.chat.router import warn_missing_jev_key
from jobda.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    warn_missing_jev_key(settings)
    app = FastAPI(title="잡다")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["Content-Type", "X-Admin-Token"],
    )
    app.include_router(public)
    app.include_router(admin)
    return app
