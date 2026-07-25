from fastapi import FastAPI

from app.api.routers.admin import router as admin_router
from app.api.routers.players import router as players_router
from app.core.config import settings

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
)

app.include_router(admin_router)
app.include_router(players_router)


@app.get("/healthz")
async def healthz():
    return {
        "status": "ok",
        "app_name": settings.app_name,
        "env": settings.env,
    }
