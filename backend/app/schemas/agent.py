from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class AgentSessionCreate(BaseModel):
    title: str = Field(default="Recon Operation", max_length=255)


class AgentSessionOut(BaseModel):
    id: UUID
    title: str
    status: str
    messages: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ScopePolicyIn(BaseModel):
    session_id: UUID | None = None
    name: str = Field(default="Target Boundary Profile", max_length=255)
    in_scope: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    rate_limits: str | None = None
    allowed_validation_depth: str = "proof-only"
    proof_rules: str | None = None
    notes: str | None = None


class ScopePolicyOut(BaseModel):
    id: UUID
    session_id: UUID | None
    name: str
    in_scope: list[str]
    exclusions: list[str]
    rate_limits: str | None
    allowed_validation_depth: str
    proof_rules: str | None
    notes: str | None
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class AgentMessageIn(BaseModel):
    message: str = Field(..., min_length=1)
    scope_policy_id: UUID | None = None
    strategy: str = "standard"
    vector: str = "web"
    target_uri: str | None = None
    file_ids: list[UUID] = Field(default_factory=list)
    operator_name: str | None = None
    agent_name: str | None = None


class AgentActionCreate(BaseModel):
    kind: str = Field(default="command", pattern="^(command|install)$")
    runner_image: str = Field(default="linux", pattern="^(linux|python)$")
    command: str = Field(..., min_length=1)
    target: str | None = None
    tool_name: str | None = None
    install_source: str | None = None
    reason: str | None = None
    expected_usage: str | None = None
    risk_level: str = "low"
    scope_policy_id: UUID | None = None


class AgentActionOut(BaseModel):
    id: UUID
    session_id: UUID
    scope_policy_id: UUID | None
    kind: str
    status: str
    target: str | None
    runner_image: str
    command: str
    tool_name: str | None
    install_source: str | None
    reason: str | None
    expected_usage: str | None
    risk_level: str
    policy_result: dict[str, Any]
    created_at: datetime
    approved_at: datetime | None
    rejected_at: datetime | None

    class Config:
        from_attributes = True


class AgentArtifactOut(BaseModel):
    id: UUID
    job_id: UUID | None
    session_id: UUID
    kind: str
    title: str
    content: str | None
    artifact_metadata: dict[str, Any]
    created_at: datetime

    class Config:
        from_attributes = True


class AgentJobOut(BaseModel):
    id: UUID
    action_id: UUID
    session_id: UUID
    status: str
    runner_image: str
    command: str
    exit_code: int | None
    output: str | None
    error: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    class Config:
        from_attributes = True


class ToolInstallOut(BaseModel):
    id: UUID
    session_id: UUID
    action_id: UUID | None
    tool_name: str
    source: str | None
    install_command: str
    status: str
    risk_level: str
    created_at: datetime
    completed_at: datetime | None

    class Config:
        from_attributes = True


class AgentMessageOut(BaseModel):
    session: AgentSessionOut
    response: str
    actions: list[AgentActionOut] = Field(default_factory=list)
    sources: list[dict[str, Any]] = Field(default_factory=list)


class AgentDashboardOut(BaseModel):
    sessions: list[AgentSessionOut] = Field(default_factory=list)
    active_scope: ScopePolicyOut | None = None
    actions: list[AgentActionOut] = Field(default_factory=list)
    jobs: list[AgentJobOut] = Field(default_factory=list)
    artifacts: list[AgentArtifactOut] = Field(default_factory=list)
    tool_installs: list[ToolInstallOut] = Field(default_factory=list)
