from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.app.config import settings
from backend.app.database.db import init_db
from backend.app.api.routes import auth, models as model_routes

app = FastAPI(title=settings.app_name, version=settings.app_version)

outputs_dir = Path("outputs").resolve()
outputs_dir.mkdir(parents=True, exist_ok=True)
app.mount("/outputs", StaticFiles(directory=str(outputs_dir)), name="outputs")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(model_routes.router, prefix="/api", tags=["models"])


@app.on_event("startup")
def startup_event() -> None:
    init_db()



@app.get("/")
def root() -> dict[str, str]:
    return {"app": settings.app_name, "status": "running"}
