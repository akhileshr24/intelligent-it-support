"""Main entry point for the Multi-Department Agentic RAG backend."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.admin import router as admin_router
from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.tickets import router as tickets_router
from app.db.database import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Multi-Department Agentic RAG",
    description="Backend for the Multi-Department Agentic RAG web app using 100% free-tier resources",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(admin_router)
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(tickets_router)


@app.get("/health", include_in_schema=False)
def health():
    """Simple health check returning OK status."""
    return {"status": "ok"}
