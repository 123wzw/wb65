import os

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://quant:quant@postgres:5432/quantdb")

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://quant:quant@rabbitmq:5672//")

RISK_SERVICE_URL = os.getenv("RISK_SERVICE_URL", "http://risk_service:8001")

BACKTEST_SERVICE_URL = os.getenv("BACKTEST_SERVICE_URL", "http://backtest_service:8000")

