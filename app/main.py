import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai import AIServiceError
from app.config import DEFAULT_JWT_SECRET, get_settings
from app.database import Base, engine, get_db
from app.routers import auth, chat, conversations

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    if settings.jwt_secret == DEFAULT_JWT_SECRET:
        logger.warning(
            "JWT_SECRET is still the default value. Anyone who knows it can forge login tokens. "
            "Set your own in .env before deploying."
        )
    if settings.ai_provider.lower() != "mock" and not settings.openai_api_key:
        logger.warning("OPENAI_API_KEY is not set: chat messages will fail. Use AI_PROVIDER=mock to test without it.")

    # Creates the tables on first run. For a bigger project you'd use Alembic migrations.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="AI Chat API", version="1.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(conversations.router)
app.include_router(chat.router)


@app.exception_handler(AIServiceError)
async def ai_service_error_handler(_: Request, error: AIServiceError):
    return JSONResponse(status_code=status.HTTP_502_BAD_GATEWAY, content={"detail": str(error)})


@app.get("/health", tags=["health"])
def health(db: Session = Depends(get_db)):
    """Liveness check that also confirms the database answers, for load balancers and uptime monitors."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Health check: database unavailable")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "error", "database": "unavailable"},
        )
    return {"status": "ok", "database": "ok"}
