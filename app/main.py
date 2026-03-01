"""FastAPI application entry point."""

import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(name)s │ %(levelname)s │ %(message)s",
)
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from app.config import APP_TITLE, APP_VERSION
from app.model_loader import load_model
from app.pipeline import analyze_prompt
from app.schemas import AnalyzeRequest, AnalyzeResponse, HealthResponse


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Load heavy resources once at startup, clean up on shutdown."""
    # --- Startup ---
    application.state.model = load_model()
    yield
    # --- Shutdown (cleanup if needed) ---


app = FastAPI(title=APP_TITLE, version=APP_VERSION, lifespan=lifespan)


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Return service health status."""
    return HealthResponse()


@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze(request: AnalyzeRequest, req: Request):
    """Analyze a prompt using the retrieval + model pipeline."""
    result = analyze_prompt(request.prompt, req.app.state.model)
    return AnalyzeResponse(**result)
