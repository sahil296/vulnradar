import asyncio
import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.agent import AgentAction, AgentActionKind, AgentActionStatus, AgentArtifact, AgentJob, AgentJobStatus, ToolInstall
from app.services.agent_policy import redact_sensitive

logger = logging.getLogger("vulnradar.agent.runner")


def _image_name(runner_image: str) -> str:
    if runner_image == "python":
        return settings.agent_python_image
    return settings.agent_linux_image


async def run_pending_jobs_once(db: AsyncSession) -> int:
    result = await db.execute(
        select(AgentJob)
        .where(AgentJob.status == AgentJobStatus.queued)
        .order_by(AgentJob.created_at)
        .limit(3)
    )
    jobs = result.scalars().all()
    for job in jobs:
        await run_job(db, job)
    return len(jobs)


async def run_job(db: AsyncSession, job: AgentJob) -> AgentJob:
    action = await db.get(AgentAction, job.action_id)
    job.status = AgentJobStatus.running
    job.started_at = datetime.utcnow()
    if action:
        action.status = AgentActionStatus.running
    await db.commit()

    try:
        command, replayed_tools = await _command_with_session_tools(db, job, action)
        exit_code, output = await asyncio.to_thread(_run_container, job.runner_image, command)
        job.exit_code = exit_code
        job.output = redact_sensitive(output, settings.agent_max_output_bytes)
        job.status = AgentJobStatus.completed if exit_code == 0 else AgentJobStatus.failed
        if action:
            action.status = AgentActionStatus.completed if exit_code == 0 else AgentActionStatus.failed
        if action and action.kind == AgentActionKind.install:
            await _finish_tool_install(db, action, "completed" if exit_code == 0 else "failed")
        db.add(AgentArtifact(
            job_id=job.id,
            session_id=job.session_id,
            kind="log",
            title="Runner output",
            content=job.output,
            artifact_metadata={"exit_code": exit_code, "runner_image": job.runner_image, "replayed_tools": replayed_tools},
        ))
    except Exception as exc:
        logger.exception("Agent job failed: %s", job.id)
        message = redact_sensitive(str(exc), settings.agent_max_output_bytes)
        job.error = message
        job.status = AgentJobStatus.failed
        if action:
            action.status = AgentActionStatus.failed
        if action and action.kind == AgentActionKind.install:
            await _finish_tool_install(db, action, "failed")
        db.add(AgentArtifact(
            job_id=job.id,
            session_id=job.session_id,
            kind="error",
            title="Runner error",
            content=message,
            artifact_metadata={"runner_image": job.runner_image},
        ))
    finally:
        job.completed_at = datetime.utcnow()
        await db.commit()
        await db.refresh(job)

    return job


def _run_container(runner_image: str, command: str) -> tuple[int, str]:
    import docker

    client = docker.from_env()
    image = _image_name(runner_image)
    container = client.containers.run(
        image,
        ["/bin/sh", "-lc", command],
        detach=True,
        stdout=True,
        stderr=True,
        remove=False,
        mem_limit="512m",
        nano_cpus=500_000_000,
        pids_limit=128,
        network=settings.agent_docker_network,
        working_dir="/workspace",
        security_opt=["no-new-privileges:true"],
    )
    try:
        result = container.wait(timeout=settings.agent_job_timeout_seconds)
        output = container.logs(stdout=True, stderr=True).decode("utf-8", errors="ignore")
        return int(result.get("StatusCode", 1)), output
    except Exception:
        try:
            container.kill()
        except Exception:
            pass
        output = container.logs(stdout=True, stderr=True).decode("utf-8", errors="ignore")
        return 124, f"{output}\nCommand timed out after {settings.agent_job_timeout_seconds}s"
    finally:
        try:
            container.remove(force=True)
        except Exception:
            pass


async def _finish_tool_install(db: AsyncSession, action: AgentAction, status: str) -> None:
    result = await db.execute(select(ToolInstall).where(ToolInstall.action_id == action.id))
    for install in result.scalars().all():
        install.status = status
        install.completed_at = datetime.utcnow()


async def _command_with_session_tools(
    db: AsyncSession,
    job: AgentJob,
    action: AgentAction | None,
) -> tuple[str, list[str]]:
    if not action or action.kind == AgentActionKind.install:
        return job.command, []

    result = await db.execute(
        select(ToolInstall).where(
            ToolInstall.session_id == job.session_id,
            ToolInstall.status == "completed",
        ).order_by(ToolInstall.created_at)
    )
    installs = result.scalars().all()
    if not installs:
        return job.command, []

    prefix = " && ".join(install.install_command for install in installs)
    tools = [install.tool_name for install in installs]
    return f"{prefix} && {job.command}", tools
