import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class AgentSessionStatus(str, enum.Enum):
    active = "active"
    closed = "closed"


class AgentActionKind(str, enum.Enum):
    command = "command"
    install = "install"
    research = "research"


class AgentActionStatus(str, enum.Enum):
    proposed = "proposed"
    approved = "approved"
    rejected = "rejected"
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"
    blocked = "blocked"


class AgentJobStatus(str, enum.Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"


class AgentSession(Base):
    __tablename__ = "agent_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(255), nullable=False, default="Bug bounty session")
    status = Column(Enum(AgentSessionStatus), default=AgentSessionStatus.active, nullable=False)
    messages = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    scope_policies = relationship("ScopePolicy", back_populates="session", cascade="all, delete-orphan")
    actions = relationship("AgentAction", back_populates="session", cascade="all, delete-orphan")
    jobs = relationship("AgentJob", back_populates="session", cascade="all, delete-orphan")
    artifacts = relationship("AgentArtifact", back_populates="session", cascade="all, delete-orphan")
    tool_installs = relationship("ToolInstall", back_populates="session", cascade="all, delete-orphan")


class ScopePolicy(Base):
    __tablename__ = "scope_policies"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(UUID(as_uuid=True), ForeignKey("agent_sessions.id"), nullable=True)
    name = Column(String(255), nullable=False, default="Manual scope")
    in_scope = Column(JSON, default=list, nullable=False)
    exclusions = Column(JSON, default=list, nullable=False)
    rate_limits = Column(Text, nullable=True)
    allowed_validation_depth = Column(String(50), nullable=False, default="proof-only")
    proof_rules = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    session = relationship("AgentSession", back_populates="scope_policies")
    actions = relationship("AgentAction", back_populates="scope_policy")


class AgentAction(Base):
    __tablename__ = "agent_actions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(UUID(as_uuid=True), ForeignKey("agent_sessions.id"), nullable=False)
    scope_policy_id = Column(UUID(as_uuid=True), ForeignKey("scope_policies.id"), nullable=True)
    kind = Column(Enum(AgentActionKind), nullable=False)
    status = Column(Enum(AgentActionStatus), default=AgentActionStatus.proposed, nullable=False)
    target = Column(String(500), nullable=True)
    runner_image = Column(String(255), nullable=False, default="linux")
    command = Column(Text, nullable=False)
    tool_name = Column(String(255), nullable=True)
    install_source = Column(String(500), nullable=True)
    reason = Column(Text, nullable=True)
    expected_usage = Column(Text, nullable=True)
    risk_level = Column(String(50), nullable=False, default="low")
    policy_result = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    approved_at = Column(DateTime, nullable=True)
    rejected_at = Column(DateTime, nullable=True)

    session = relationship("AgentSession", back_populates="actions")
    scope_policy = relationship("ScopePolicy", back_populates="actions")
    jobs = relationship("AgentJob", back_populates="action", cascade="all, delete-orphan")
    tool_installs = relationship("ToolInstall", back_populates="action", cascade="all, delete-orphan")


class AgentJob(Base):
    __tablename__ = "agent_jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    action_id = Column(UUID(as_uuid=True), ForeignKey("agent_actions.id"), nullable=False)
    session_id = Column(UUID(as_uuid=True), ForeignKey("agent_sessions.id"), nullable=False)
    status = Column(Enum(AgentJobStatus), default=AgentJobStatus.queued, nullable=False)
    runner_image = Column(String(255), nullable=False)
    command = Column(Text, nullable=False)
    exit_code = Column(Integer, nullable=True)
    output = Column(Text, nullable=True)
    error = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    action = relationship("AgentAction", back_populates="jobs")
    session = relationship("AgentSession", back_populates="jobs")
    artifacts = relationship("AgentArtifact", back_populates="job", cascade="all, delete-orphan")


class AgentArtifact(Base):
    __tablename__ = "agent_artifacts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(UUID(as_uuid=True), ForeignKey("agent_jobs.id"), nullable=True)
    session_id = Column(UUID(as_uuid=True), ForeignKey("agent_sessions.id"), nullable=False)
    kind = Column(String(50), nullable=False, default="log")
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=True)
    artifact_metadata = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    job = relationship("AgentJob", back_populates="artifacts")
    session = relationship("AgentSession", back_populates="artifacts")


class ToolInstall(Base):
    __tablename__ = "tool_installs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(UUID(as_uuid=True), ForeignKey("agent_sessions.id"), nullable=False)
    action_id = Column(UUID(as_uuid=True), ForeignKey("agent_actions.id"), nullable=True)
    tool_name = Column(String(255), nullable=False)
    source = Column(String(500), nullable=True)
    install_command = Column(Text, nullable=False)
    status = Column(String(50), nullable=False, default="proposed")
    risk_level = Column(String(50), nullable=False, default="medium")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    session = relationship("AgentSession", back_populates="tool_installs")
    action = relationship("AgentAction", back_populates="tool_installs")
