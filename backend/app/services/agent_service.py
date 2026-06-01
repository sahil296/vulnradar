import re
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.custom_agent_client import chat as complete_agent_chat
from app.ai.model_client import is_available
from app.ai.research_client import fetch_url
from app.config import settings
from app.models.agent import (
    AgentAction,
    AgentActionKind,
    AgentActionStatus,
    AgentArtifact,
    AgentJob,
    AgentJobStatus,
    AgentSession,
    ScopePolicy,
    ToolInstall,
)
from app.services.agent_policy import (
    command_is_safe,
    extract_host,
    install_command_is_safe,
    redact_sensitive,
    target_allowed,
)

URL_RE = re.compile(r"https?://[^\s<>)\"']+", re.IGNORECASE)
DOMAIN_RE = re.compile(r"\b(?:[a-z0-9-]+\.)+[a-z]{2,}\b", re.IGNORECASE)
INSTALL_RE = re.compile(r"\binstall\s+([a-zA-Z0-9_.@/+:-]+)")
RUN_RE = re.compile(r"\brun\s+(.+)", re.IGNORECASE | re.DOTALL)


async def create_session(db: AsyncSession, title: str) -> AgentSession:
    session = AgentSession(title=title.strip() or "Bug bounty session")
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


async def save_scope(db: AsyncSession, payload) -> ScopePolicy:
    if payload.session_id:
        await _get_session(db, payload.session_id)

    if payload.session_id:
        existing = await db.execute(
            select(ScopePolicy).where(
                ScopePolicy.session_id == payload.session_id,
                ScopePolicy.is_active.is_(True),
            )
        )
    else:
        existing = await db.execute(select(ScopePolicy).where(ScopePolicy.is_active.is_(True)))
    for policy in existing.scalars().all():
        policy.is_active = False

    policy = ScopePolicy(
        session_id=payload.session_id,
        name=payload.name,
        in_scope=payload.in_scope,
        exclusions=payload.exclusions,
        rate_limits=payload.rate_limits,
        allowed_validation_depth=payload.allowed_validation_depth,
        proof_rules=payload.proof_rules,
        notes=payload.notes,
        is_active=True,
    )
    db.add(policy)
    await db.commit()
    await db.refresh(policy)
    return policy


async def get_dashboard(db: AsyncSession) -> dict[str, Any]:
    sessions = (await db.execute(select(AgentSession).order_by(desc(AgentSession.created_at)).limit(5))).scalars().all()
    active_scope = (await db.execute(
        select(ScopePolicy).where(ScopePolicy.is_active.is_(True)).order_by(desc(ScopePolicy.created_at)).limit(1)
    )).scalar_one_or_none()
    actions = (await db.execute(select(AgentAction).order_by(desc(AgentAction.created_at)).limit(20))).scalars().all()
    jobs = (await db.execute(select(AgentJob).order_by(desc(AgentJob.created_at)).limit(20))).scalars().all()
    artifacts = (await db.execute(select(AgentArtifact).order_by(desc(AgentArtifact.created_at)).limit(20))).scalars().all()
    tool_installs = (await db.execute(select(ToolInstall).order_by(desc(ToolInstall.created_at)).limit(20))).scalars().all()
    return {
        "sessions": sessions,
        "active_scope": active_scope,
        "actions": actions,
        "jobs": jobs,
        "artifacts": artifacts,
        "tool_installs": tool_installs,
    }


async def handle_message(
    db: AsyncSession,
    session_id: UUID,
    message: str,
    scope_policy_id: UUID | None = None,
    strategy: str = "standard",
    vector: str = "web",
    target_uri: str | None = None,
) -> dict[str, Any]:
    session = await _get_session(db, session_id)
    scope = await _resolve_scope(db, session_id, scope_policy_id)
    sources = await _research_sources(message, strategy, vector, target_uri)
    actions = _propose_actions(session.id, message, scope)

    for action in actions:
        db.add(action)

    response = await _agent_response(session, message, scope, sources, actions, strategy, vector)
    messages = list(session.messages or [])
    messages.append({"role": "user", "content": message, "created_at": datetime.utcnow().isoformat()})
    messages.append({"role": "assistant", "content": response, "created_at": datetime.utcnow().isoformat()})
    session.messages = messages[-40:]
    session.updated_at = datetime.utcnow()
    await db.commit()

    for action in actions:
        await db.refresh(action)
    await db.refresh(session)
    return {"session": session, "response": response, "actions": actions, "sources": sources}


async def propose_manual_action(
    db: AsyncSession,
    session_id: UUID,
    payload,
) -> AgentAction:
    await _get_session(db, session_id)
    scope = await _resolve_scope(db, session_id, payload.scope_policy_id)

    if payload.kind == "install":
        decision = install_command_is_safe(payload.command)
        allowed = decision.allowed and settings.agent_allow_tool_install
        reason = decision.reason if settings.agent_allow_tool_install else "Tool installation is disabled."
        action = AgentAction(
            session_id=session_id,
            scope_policy_id=scope.id if scope else None,
            kind=AgentActionKind.install,
            status=AgentActionStatus.proposed if allowed else AgentActionStatus.blocked,
            target=payload.target,
            runner_image=payload.runner_image,
            command=payload.command,
            tool_name=payload.tool_name,
            install_source=payload.install_source,
            reason=payload.reason or f"Install {payload.tool_name or 'tool'} inside an ephemeral runner container.",
            expected_usage=payload.expected_usage,
            risk_level=payload.risk_level or "medium",
            policy_result={"allowed": allowed, "reason": reason, "route": "direct"},
        )
    else:
        target = payload.target or _target_from_text(payload.command)
        action = _command_action(
            session_id,
            payload.command,
            target,
            scope,
            payload.reason or f"Run approved {payload.runner_image} workspace command.",
            runner_image=payload.runner_image,
            expected_usage=payload.expected_usage,
            risk_level=payload.risk_level or "low",
        )

    db.add(action)
    await db.commit()
    await db.refresh(action)
    return action


async def list_actions(db: AsyncSession, status: str | None = None) -> list[AgentAction]:
    query = select(AgentAction).order_by(desc(AgentAction.created_at)).limit(50)
    if status:
        query = select(AgentAction).where(AgentAction.status == status).order_by(desc(AgentAction.created_at)).limit(50)
    return (await db.execute(query)).scalars().all()


async def approve_action(db: AsyncSession, action_id: UUID) -> tuple[AgentAction, AgentJob]:
    action = await _get_action(db, action_id)
    if action.status != AgentActionStatus.proposed:
        raise ValueError("Only proposed actions can be approved.")
    if not action.policy_result.get("allowed"):
        raise ValueError(action.policy_result.get("reason") or "Action is blocked by policy.")

    action.status = AgentActionStatus.approved
    action.approved_at = datetime.utcnow()
    job = AgentJob(
        action_id=action.id,
        session_id=action.session_id,
        status=AgentJobStatus.queued,
        runner_image=action.runner_image,
        command=action.command,
    )
    db.add(job)

    if action.kind == AgentActionKind.install:
        db.add(ToolInstall(
            session_id=action.session_id,
            action_id=action.id,
            tool_name=action.tool_name or "tool",
            source=action.install_source,
            install_command=action.command,
            status="queued",
            risk_level=action.risk_level,
        ))

    await db.commit()
    await db.refresh(action)
    await db.refresh(job)
    return action, job


async def reject_action(db: AsyncSession, action_id: UUID) -> AgentAction:
    action = await _get_action(db, action_id)
    if action.status not in {AgentActionStatus.proposed, AgentActionStatus.approved}:
        raise ValueError("Only proposed or approved actions can be rejected.")
    action.status = AgentActionStatus.rejected
    action.rejected_at = datetime.utcnow()
    await db.commit()
    await db.refresh(action)
    return action


async def get_job(db: AsyncSession, job_id: UUID) -> AgentJob | None:
    return await db.get(AgentJob, job_id)


async def _get_session(db: AsyncSession, session_id: UUID) -> AgentSession:
    session = await db.get(AgentSession, session_id)
    if not session:
        raise ValueError("Agent session not found.")
    return session


async def _get_action(db: AsyncSession, action_id: UUID) -> AgentAction:
    action = await db.get(AgentAction, action_id)
    if not action:
        raise ValueError("Agent action not found.")
    return action


async def _resolve_scope(db: AsyncSession, session_id: UUID, scope_policy_id: UUID | None) -> ScopePolicy | None:
    if scope_policy_id:
        return await db.get(ScopePolicy, scope_policy_id)

    scoped = await db.execute(
        select(ScopePolicy).where(
            ScopePolicy.session_id == session_id,
            ScopePolicy.is_active.is_(True),
        ).order_by(desc(ScopePolicy.created_at)).limit(1)
    )
    policy = scoped.scalar_one_or_none()
    if policy:
        return policy

    global_scope = await db.execute(
        select(ScopePolicy).where(ScopePolicy.is_active.is_(True)).order_by(desc(ScopePolicy.created_at)).limit(1)
    )
    return global_scope.scalar_one_or_none()


async def _research_sources(
    message: str, strategy: str, vector: str, target_uri: str | None
) -> list[dict[str, Any]]:
    sources = []
    # 1. URLs explicitly in the message or target URI
    urls_to_check = URL_RE.findall(message)[:2]
    if target_uri and target_uri not in urls_to_check:
        urls_to_check.append(target_uri)

    for url in urls_to_check:
        sources.append(await fetch_url(url.rstrip(".,;")))

    # 2. CVE IDs explicitly in the message
    from app.ai.web_search import search_vulnerability
    for cve in re.findall(r"CVE-\d{4}-\d{4,}", message, re.IGNORECASE)[:2]:
        for r in await search_vulnerability(cve):
            sources.append({'url': r.get('url'), 'snippet': r.get('snippet'), 'ok': True, 'source': 'cve_search'})

    # 3. General web search for keywords if no other sources found yet
    if not sources and len(message) > 10 and strategy in {"standard", "aggressive", "deep"}:
        for r in await search_vulnerability(message[:100]):
            sources.append({'url': r.get('url'), 'snippet': r.get('snippet'), 'ok': True, 'source': 'web_search'})

    return sources


def _propose_actions(session_id: UUID, message: str, scope: ScopePolicy | None) -> list[AgentAction]:
    actions: list[AgentAction] = []
    lowered = message.lower()

    for tool in INSTALL_RE.findall(message)[:3]:
        command = f"apt-get update && apt-get install -y --no-install-recommends {tool}"
        install_decision = install_command_is_safe(command)
        allowed = install_decision.allowed and settings.agent_allow_tool_install
        reason = install_decision.reason if settings.agent_allow_tool_install else "Tool installation is disabled."
        actions.append(AgentAction(
            session_id=session_id,
            scope_policy_id=scope.id if scope else None,
            kind=AgentActionKind.install,
            status=AgentActionStatus.proposed if allowed else AgentActionStatus.blocked,
            target=None,
            runner_image="linux",
            command=command,
            tool_name=tool,
            install_source=f"apt:{tool}",
            reason=f"Install {tool} inside an ephemeral Linux container for this validation session.",
            expected_usage=f"{tool} --help",
            risk_level="medium",
            policy_result={"allowed": allowed, "reason": reason, "route": "direct"},
        ))

    run_match = RUN_RE.search(message)
    if run_match:
        command = run_match.group(1).strip()
        target = _target_from_text(command) or _target_from_text(message)
        actions.append(_command_action(session_id, command, target, scope, "User requested command execution."))
        return actions

    target = _target_from_text(message)
    if target and any(token in lowered for token in ["validate", "check", "test", "probe", "explore"]):
        host = extract_host(target)
        command = f"curl -I --max-time 10 {target if target.startswith('http') else f'https://{host}'}"
        actions.append(_command_action(session_id, command, target, scope, "Collect safe HTTP headers as proof-only validation."))

    if target and "nmap" in lowered:
        host = extract_host(target)
        command = f"nmap -Pn -sV --top-ports 20 {host}"
        actions.append(_command_action(session_id, command, target, scope, "Run bounded service detection against an approved scoped host."))

    return actions


def _command_action(
    session_id: UUID,
    command: str,
    target: str | None,
    scope: ScopePolicy | None,
    reason: str,
    runner_image: str = "linux",
    expected_usage: str | None = None,
    risk_level: str = "low",
) -> AgentAction:
    command_decision = command_is_safe(command)
    if target and scope:
        scope_decision = target_allowed(target, scope.in_scope or [], scope.exclusions or [])
    elif target:
        scope_decision = target_allowed(target, [], [])
    else:
        scope_decision = type(command_decision)(True, "No network target detected; local runner command only.")

    allowed = command_decision.allowed and scope_decision.allowed
    status = AgentActionStatus.proposed if allowed else AgentActionStatus.blocked
    policy_reason = scope_decision.reason if not scope_decision.allowed else command_decision.reason

    return AgentAction(
        session_id=session_id,
        scope_policy_id=scope.id if scope else None,
        kind=AgentActionKind.command,
        status=status,
        target=target,
        runner_image=runner_image,
        command=command,
        reason=reason,
        expected_usage=expected_usage or "Review stdout/stderr and evidence artifacts after the job completes.",
        risk_level=risk_level,
        policy_result={"allowed": allowed, "reason": policy_reason, "route": "direct"},
    )


def _target_from_text(text: str) -> str | None:
    url_match = URL_RE.search(text)
    if url_match:
        return url_match.group(0).rstrip(".,;")
    domain_match = DOMAIN_RE.search(text)
    if domain_match:
        return domain_match.group(0)
    return None


async def _agent_response(
    session: AgentSession,
    message: str,
    scope: ScopePolicy | None,
    sources: list[dict[str, Any]],
    actions: list[AgentAction],
    strategy: str,
    vector: str,
) -> str:
    if not await is_available():
        return (
            "The configured AI model provider is not reachable. "
            f"I preserved the request context and proposed {len(actions)} approval-gated action(s) from policy-safe keywords. "
            "Connect the model provider to enable full agent reasoning."
        )

    history = (session.messages or [])[-6:]
    redacted_actions = [
        {
            "kind": a.kind.value,
            "command": redact_sensitive(a.command),
            "status": a.status.value,
            "reason": a.reason,
            "policy": a.policy_result,
        }
        for a in actions
    ]
    redacted_sources = [
        {
            "url": s.get("url"),
            "snippet": s.get("snippet", "No snippet available.")[:300],
            "source": s.get("source"),
        }
        for s in sources
    ]

    scope_payload = None
    if scope:
        scope_payload = {
            "name": scope.name,
            "in_scope": scope.in_scope,
            "exclusions": scope.exclusions,
            "rate_limits": scope.rate_limits,
            "allowed_validation_depth": scope.allowed_validation_depth,
            "proof_rules": scope.proof_rules,
            "notes": scope.notes,
        }

    return await complete_agent_chat(
        message,
        history=history,
        scope=scope_payload,
        sources=redacted_sources,
        actions=redacted_actions,
        strategy=strategy,
        vector=vector,
    )


def redact_sensitive(text: str, max_bytes: int = 6000) -> str:
    return text[:max_bytes]
