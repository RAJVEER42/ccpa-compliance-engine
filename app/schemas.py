"""Pydantic models for request/response validation."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str = "ok"


class AnalyzeRequest(BaseModel):
    prompt: str


class AnalyzeResponse(BaseModel):
    harmful: bool
    articles: list[str]
