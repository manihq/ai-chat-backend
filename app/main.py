from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.ai import AIServiceError
from app.config import get_settings
from app.database import Base, engine
from app.routers import auth, chat, conversations


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Creates the tables on first run. For a bigger project you'd use Alembic migrations.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="AI Chat API", version="1.0.0", lifespan=lifespan)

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
def health():
    return {"status": "ok"}
