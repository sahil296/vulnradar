import asyncio
import logging

from app.config import settings
from app.database import AsyncSessionLocal, init_db
from app.services.agent_runner import run_pending_jobs_once

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("vulnradar.agent.runner")


async def main() -> None:
    await init_db()
    logger.info("Agent runner started")
    while settings.agent_runner_enabled:
        async with AsyncSessionLocal() as db:
            count = await run_pending_jobs_once(db)
            if count:
                logger.info("Processed %s agent job(s)", count)
        await asyncio.sleep(settings.agent_runner_poll_interval)


if __name__ == "__main__":
    asyncio.run(main())
