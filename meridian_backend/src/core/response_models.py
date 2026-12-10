from typing import Any, Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: Literal["healthy", "degraded"]
    sqlite: str
    mongodb: str
    ollama: str
    details: dict[str, Any] = Field(default_factory=dict)

class DiagnosticsResponse(BaseModel):
    status: Literal["success", "error"]
    system: dict[str, Any]
    databases: dict[str, Any]
    environment: dict[str, Any]
    recent_logs: list[str]
    recent_audit_logs: list[dict[str, Any]]

class RotateKeyResponse(BaseModel):
    status: Literal["success", "failed"]
    message: str
    new_key_prefix: str
