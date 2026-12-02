"""API REST de la calculadora científica (FastAPI)."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .calculator import (
    CONSTANTS,
    FUNCTION_INFO,
    MAX_EXPRESSION_LENGTH,
    CalculationError,
    evaluate,
    format_result,
)

APP_VERSION = "1.0.0"
STATIC_DIR = Path(__file__).parent / "static"
HISTORY_SIZE = 50

app = FastAPI(
    title="Calculadora Científica API",
    description="API para evaluar expresiones matemáticas científicas de forma segura.",
    version=APP_VERSION,
)


# --------------------------------------------------------------------------- #
# Modelos
# --------------------------------------------------------------------------- #

class EvaluateRequest(BaseModel):
    expression: str = Field(..., max_length=MAX_EXPRESSION_LENGTH, examples=["sin(30) + 2^3"])
    angle_mode: Literal["deg", "rad"] = Field("deg", description="Unidad de ángulos")
    ans: float | None = Field(None, description="Valor de 'ans' (resultado anterior)")


class EvaluateResponse(BaseModel):
    expression: str
    result: float
    formatted: str
    angle_mode: Literal["deg", "rad"]


class HistoryItem(EvaluateResponse):
    timestamp: datetime


class FunctionOut(BaseModel):
    name: str
    description: str
    arity: int


class ErrorResponse(BaseModel):
    detail: str


# --------------------------------------------------------------------------- #
# Historial en memoria (por instancia)
# --------------------------------------------------------------------------- #

_history: deque[HistoryItem] = deque(maxlen=HISTORY_SIZE)
_history_lock = Lock()


# --------------------------------------------------------------------------- #
# Endpoints
# --------------------------------------------------------------------------- #

@app.get("/api/health", tags=["sistema"])
def health() -> dict[str, str]:
    return {"status": "ok", "version": APP_VERSION}


@app.post(
    "/api/evaluate",
    response_model=EvaluateResponse,
    responses={400: {"model": ErrorResponse}},
    tags=["cálculo"],
)
def evaluate_expression(req: EvaluateRequest, preview: bool = False) -> EvaluateResponse:
    """Evalúa la expresión. Con `?preview=true` no se guarda en el historial."""
    variables = {"ans": req.ans if req.ans is not None else 0.0}
    try:
        value = evaluate(req.expression, req.angle_mode, variables)
    except CalculationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None

    response = EvaluateResponse(
        expression=req.expression,
        result=value,
        formatted=format_result(value),
        angle_mode=req.angle_mode,
    )
    if not preview:
        with _history_lock:
            _history.appendleft(
                HistoryItem(**response.model_dump(), timestamp=datetime.now(timezone.utc))
            )
    return response


@app.get("/api/history", response_model=list[HistoryItem], tags=["historial"])
def get_history(limit: int = 20) -> list[HistoryItem]:
    limit = max(1, min(limit, HISTORY_SIZE))
    with _history_lock:
        return list(_history)[:limit]


@app.delete("/api/history", status_code=204, tags=["historial"])
def clear_history() -> None:
    with _history_lock:
        _history.clear()


@app.get("/api/functions", response_model=list[FunctionOut], tags=["referencia"])
def list_functions() -> list[FunctionOut]:
    return [FunctionOut(**f.__dict__) for f in FUNCTION_INFO]


@app.get("/api/constants", tags=["referencia"])
def list_constants() -> dict[str, float]:
    return CONSTANTS


# --------------------------------------------------------------------------- #
# Frontend estático
# --------------------------------------------------------------------------- #

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
