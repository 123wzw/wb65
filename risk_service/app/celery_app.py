from celery import Celery
from shared.config import RABBITMQ_URL, REDIS_URL

celery_app = Celery(
    "risk_worker",
    broker=RABBITMQ_URL,
    backend=REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_track_started=True,
    broker_connection_retry_on_startup=True,
    task_routes={
        "analyze_risk_task": {"queue": "risk"},
    },
)
