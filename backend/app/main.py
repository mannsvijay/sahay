"""FastAPI application entry point: `uvicorn app.main:app --reload`."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.api.routes import router
from app.config import get_settings
from app.services.agent_runner import get_runner

settings = get_settings()
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("sahay")
for noisy in ("fontTools", "httpx", "httpx2", "chromadb"):
    logging.getLogger(noisy).setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(_: FastAPI):
    runner = get_runner()  # loads schemes and builds the RAG index once at startup
    log.info("Sahay %s ready: %d schemes, mock_llm=%s, rag=%s", __version__, len(runner.store.schemes), runner.llm.is_mock,
             runner.retriever.backend)
    yield


app = FastAPI(title="Sahay API", version=__version__, lifespan=lifespan,
              description="Multilingual assistant that finds Indian government schemes a citizen is eligible for.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins(), allow_credentials=False,
                   allow_methods=["GET", "POST", "PUT", "OPTIONS"], allow_headers=["Content-Type", "X-Admin-Token"])
app.include_router(router)


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    # keep errors short and free of user input echoes
    msgs = [f"{'.'.join(str(p) for p in e['loc'][1:])}: {e['msg']}" for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": msgs})


@app.get("/")
def root() -> dict[str, str]:
    return {"name": "Sahay API", "docs": "/docs", "health": "/api/health"}
