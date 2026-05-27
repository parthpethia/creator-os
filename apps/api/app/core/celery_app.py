from celery import Celery
from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "creator_os_agents",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_default_queue="agents",
    task_routes={
        "app.agents.tasks.*": {"queue": "agents"},
        "app.agents.tasks.strategist_*": {"queue": "agents.strategist"},
        "app.agents.tasks.scriptwriter_*": {"queue": "agents.scriptwriter"},
        "app.agents.tasks.reviewer_*": {"queue": "agents.reviewer"},
        "app.agents.tasks.trend_*": {"queue": "agents.trends"},
        "app.agents.tasks.memory_*": {"queue": "agents.memory"},
    },
    task_default_retry_delay=5,
    task_max_retries=3,
    task_time_limit=600,
    task_soft_time_limit=300,
    worker_max_tasks_per_child=100,
    result_expires=86400,  # 24 hours
)

celery_app.autodiscover_tasks(["app.agents"])
