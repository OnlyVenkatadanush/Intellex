import asyncio
from typing import Any, Dict, Optional

import structlog
from arq import create_pool
from arq.connections import RedisSettings
from fastapi import BackgroundTasks

from backend.app.config import settings
from backend.app.database import SessionLocal
from backend.app.infrastructure.db.models import DBIdeaSpec, DBNotebook
from backend.app.pipeline.validator_graph import run_validation_pipeline
from backend.app.utils.event_bus import event_bus

logger = structlog.get_logger(__name__)


async def run_notebook_validation(ctx: Dict[str, Any], notebook_id: str, user_id: str) -> Dict[str, Any]:
    db = SessionLocal()
    try:
        nb = db.query(DBNotebook).filter(DBNotebook.id == notebook_id, DBNotebook.user_id == user_id).first()
        if not nb:
            return {"status": "not_found"}

        spec_row = db.query(DBIdeaSpec).filter(DBIdeaSpec.notebook_id == notebook_id).first()
        idea_spec = (
            {
                "title": nb.title,
                "problem": spec_row.problem,
                "method": spec_row.method,
                "data": spec_row.data,
                "domain": spec_row.domain,
                "search_queries": spec_row.search_queries or [],
            }
            if spec_row
            else {"title": nb.title, "problem": nb.raw_idea, "method": "", "data": "", "domain": "", "search_queries": []}
        )

        async def _emit(stage: str, status: str, message: str, meta: Optional[Dict[str, Any]] = None):
            await event_bus.publish(
                notebook_id,
                {"stage": stage, "status": status, "message": message, "metadata": meta or {}},
            )

        await run_validation_pipeline(
            notebook_id=notebook_id,
            user_id=user_id,
            raw_idea=nb.raw_idea,
            idea_spec=idea_spec,
            db=db,
            emit_event=_emit,
        )
        return {"status": "completed", "notebook_id": notebook_id}
    finally:
        db.close()


async def enqueue_validation_job(
    notebook_id: str,
    user_id: str,
    background_tasks: Optional[BackgroundTasks] = None,
) -> str:
    from backend.app.utils.rate_limit import _is_redis_reachable

    if settings.ENVIRONMENT.lower() != "test" and settings.REDIS_URL and _is_redis_reachable(settings.REDIS_URL):
        try:
            pool = await create_pool(RedisSettings.from_dsn(settings.REDIS_URL))
            job = await pool.enqueue_job("run_notebook_validation", notebook_id, user_id)
            await pool.aclose()
            if job:
                return job.job_id
        except Exception as exc:
            logger.warning("arq_enqueue_fallback_local", error=str(exc))

    if background_tasks is not None:
        background_tasks.add_task(run_notebook_validation, {}, notebook_id, user_id)
    else:
        asyncio.create_task(run_notebook_validation({}, notebook_id, user_id))
    return f"local:{notebook_id}"


class WorkerSettings:
    functions = [run_notebook_validation]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
    max_jobs = 4
    job_timeout = 300
