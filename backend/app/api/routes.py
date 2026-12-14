"""HTTP API (PRD 10)."""
from __future__ import annotations

import logging
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response

from app import __version__
from app.agents.language import detect_language
from app.config import get_settings
from app.engine.checklist import build_checklist
from app.models.schemas import ChatRequest, ChatResponse, HealthResponse, SessionResponse, VoiceResponse
from app.services import text as T
from app.services.agent_runner import AgentRunner, get_runner
from app.services.pdf import checklist_pdf
from app.services.ratelimit import rate_limit

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


def runner_dep() -> AgentRunner:
    return get_runner()


def require_admin(x_admin_token: Optional[str] = Header(default=None)) -> None:
    token = get_settings().admin_token
    if not token:
        raise HTTPException(status_code=503, detail="Admin is disabled: set ADMIN_TOKEN in .env")
    if x_admin_token != token:
        raise HTTPException(status_code=401, detail="Invalid admin token")


@router.get("/health", response_model=HealthResponse)
def health(runner: AgentRunner = Depends(runner_dep)) -> HealthResponse:
    s = get_settings()
    return HealthResponse(status="ok", schemes=len(runner.store.schemes), mock_llm=runner.llm.is_mock,
                          llm_configured=s.llm_enabled, rag_backend=runner.retriever.backend, version=__version__)


@router.post("/session", response_model=SessionResponse)
def create_session(runner: AgentRunner = Depends(runner_dep)) -> SessionResponse:
    return SessionResponse(session_id=runner.new_session(), expires_in_minutes=get_settings().session_ttl_minutes)


@router.post("/chat", response_model=ChatResponse, dependencies=[Depends(rate_limit)])
async def chat(req: ChatRequest, runner: AgentRunner = Depends(runner_dep)) -> ChatResponse:
    if not req.message.strip() and not req.profile_patch:
        raise HTTPException(status_code=422, detail="message is empty")
    try:
        out = await runner.chat(req.session_id, req.message, simple_mode=req.simple_mode, for_someone_else=req.for_someone_else,
                                language_hint=req.language_hint, profile_patch=req.profile_patch)
    except ValueError as exc:  # invalid profile_patch values
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return ChatResponse(**out)


@router.post("/voice", response_model=VoiceResponse, dependencies=[Depends(rate_limit)])
async def voice(file: UploadFile = File(...), runner: AgentRunner = Depends(runner_dep)) -> VoiceResponse:
    data = await file.read()
    if not data:
        raise HTTPException(status_code=422, detail="empty audio")
    if len(data) > get_settings().max_audio_bytes:
        raise HTTPException(status_code=413, detail="audio too large")
    try:
        text = await runner.llm.transcribe(data, file.filename or "audio.webm", mock=lambda: get_settings().mock_transcript)
    except Exception as exc:  # noqa: BLE001 - provider failure
        log.warning("Transcription failed: %s", exc)
        raise HTTPException(status_code=502, detail="Speech-to-text is unavailable right now, please type instead") from exc
    lang, _ = detect_language(text, None)
    return VoiceResponse(transcript=text, language=lang or "hinglish")


@router.get("/schemes")
def list_schemes(level: Optional[str] = Query(None, pattern="^(central|state)$"), state: Optional[str] = None,
                 category: Optional[str] = None, lang: str = Query("en", pattern="^(en|hi|hinglish)$"),
                 runner: AgentRunner = Depends(runner_dep)) -> dict[str, Any]:
    items = runner.store.filter(level=level, state=state, category=category)
    return {"count": len(items), "schemes": [
        {"id": s["id"], "name": T.scheme_text(s, "name", lang), "benefit": T.scheme_text(s, "benefit", lang), "level": s["level"],
         "state": s["state"], "category": s["category"], "apply_url": s["apply_url"], "last_verified": s["last_verified"],
         "verified_by": s["verified_by"]} for s in items]}


@router.get("/schemes/{scheme_id}")
def get_scheme(scheme_id: str, runner: AgentRunner = Depends(runner_dep)) -> dict[str, Any]:
    s = runner.store.get(scheme_id)
    if not s:
        raise HTTPException(status_code=404, detail="scheme not found")
    out = dict(s)
    out["eligibility_text"] = {"en": T.requirement(s["eligibility"], "en"), "hi": T.requirement(s["eligibility"], "hi")}
    out["document_names"] = {"en": [runner.store.doc_name(d, "en") for d in s["documents"]],
                             "hi": [runner.store.doc_name(d, "hi") for d in s["documents"]]}
    return out


def _session_checklist(runner: AgentRunner, session_id: str, lang: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    state = runner.sessions.get(session_id)
    if state is None:
        raise HTTPException(status_code=404, detail="session not found or expired")
    ids = state.get("shown_scheme_ids") or []
    cl = build_checklist(ids, runner.store.schemes, runner.store.documents, lang)
    cards = [{"id": i, "name": T.scheme_text(runner.store.get(i), "name", lang), "benefit": T.scheme_text(runner.store.get(i), "benefit", lang),
              "apply_url": runner.store.get(i)["apply_url"], "last_verified": runner.store.get(i)["last_verified"]} for i in ids if runner.store.get(i)]
    return cl, cards


@router.get("/checklist/{session_id}")
def checklist(session_id: str, lang: str = Query("en", pattern="^(en|hi|hinglish)$"), runner: AgentRunner = Depends(runner_dep)) -> dict[str, Any]:
    cl, cards = _session_checklist(runner, session_id, lang)
    return {"session_id": session_id, "checklist": cl, "schemes": cards}


@router.get("/checklist/{session_id}/pdf")
def checklist_pdf_route(session_id: str, lang: str = Query("en", pattern="^(en|hi|hinglish)$"), runner: AgentRunner = Depends(runner_dep)) -> Response:
    cl, cards = _session_checklist(runner, session_id, lang)
    pdf = checklist_pdf(cl, cards, lang)
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="sahay-checklist.pdf"'})


@router.get("/stats")
def stats(runner: AgentRunner = Depends(runner_dep)) -> dict[str, Any]:
    """Anonymous counters only (no profiles, no messages)."""
    return {"analytics": runner.analytics.summary(), "active_sessions": len(runner.sessions),
            "llm": runner.llm.stats.__dict__, "cache_entries": runner.llm.cache.count()}


# ---------------------------------------------------------------- admin (v2)
@router.post("/admin/schemes", dependencies=[Depends(require_admin)])
def admin_create(payload: dict[str, Any], runner: AgentRunner = Depends(runner_dep)) -> dict[str, Any]:
    if runner.store.get(payload.get("id", "")):
        raise HTTPException(status_code=409, detail="scheme id already exists; use PUT to update")
    return _admin_save(payload, runner)


@router.put("/admin/schemes/{scheme_id}", dependencies=[Depends(require_admin)])
def admin_update(scheme_id: str, payload: dict[str, Any], runner: AgentRunner = Depends(runner_dep)) -> dict[str, Any]:
    if payload.get("id") != scheme_id:
        raise HTTPException(status_code=422, detail="id in body must match the URL")
    if not runner.store.get(scheme_id):
        raise HTTPException(status_code=404, detail="scheme not found")
    return _admin_save(payload, runner)


@router.post("/admin/schemes/{scheme_id}/verify", dependencies=[Depends(require_admin)])
def admin_verify(scheme_id: str, verified_by: str = Query(..., min_length=2, max_length=80), runner: AgentRunner = Depends(runner_dep)) -> dict[str, Any]:
    try:
        saved = runner.store.mark_verified(scheme_id, verified_by)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="scheme not found") from exc
    runner.rebuild()
    return saved


def _admin_save(payload: dict[str, Any], runner: AgentRunner) -> dict[str, Any]:
    try:
        saved = runner.store.save(payload)
    except Exception as exc:  # noqa: BLE001 - pydantic validation errors -> 422
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    runner.rebuild()
    return saved
