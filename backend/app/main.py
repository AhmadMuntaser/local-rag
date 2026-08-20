"""FastAPI application entrypoint.

Wires routers, configures loopback-only CORS, initializes storage on startup,
and exposes auth endpoints. Binds to ``127.0.0.1:9100`` by default.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from . import auth, db, ollama_client
from .config import settings
from .models import LoginRequest, LoginResponse, MeResponse

logger = logging.getLogger("rag")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize storage and log Ollama connectivity on startup (never crash)."""
    settings.ensure_dirs()
    db.init_db()
    info = ollama_client.check_connectivity()
    if not info["reachable"]:
        logger.warning(
            "Ollama unreachable at %s (start it to enable RAG/edit).",
            settings.ollama_base_url,
        )
    else:
        if not info["gen_present"]:
            logger.warning("Generation model '%s' not found on Ollama.", settings.gen_model)
        if not info["embed_present"]:
            logger.warning("Embedding model '%s' not found on Ollama.", settings.embed_model)
    yield


app = FastAPI(title="Local RAG Dashboard", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------- #
# Auth endpoints
# --------------------------------------------------------------------------- #


@app.post("/auth/login", response_model=LoginResponse)
def auth_login(body: LoginRequest, response: Response) -> LoginResponse:
    from fastapi import HTTPException

    if not auth.login(response, body.password):
        raise HTTPException(status_code=401, detail="invalid password")
    return LoginResponse(ok=True)


@app.post("/auth/logout", response_model=LoginResponse)
def auth_logout(response: Response) -> LoginResponse:
    auth.logout(response)
    return LoginResponse(ok=True)


@app.get("/auth/me", response_model=MeResponse)
def auth_me(request: Request) -> MeResponse:
    return MeResponse(authenticated=auth.is_authenticated(request))


# --------------------------------------------------------------------------- #
# Routers
# --------------------------------------------------------------------------- #

from .routers import chat, documents, download, health, ingest  # noqa: E402

app.include_router(health.router)
app.include_router(ingest.router)
app.include_router(chat.router)
app.include_router(documents.router)
app.include_router(download.router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.backend_host, port=settings.backend_port)
