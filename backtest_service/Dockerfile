FROM python:3.11-slim

WORKDIR /app

COPY shared/ /app/shared/
COPY backtest_service/requirements.txt /app/backtest_service/requirements.txt
RUN pip install --no-cache-dir -r /app/backtest_service/requirements.txt

COPY backtest_service/ /app/backtest_service/

EXPOSE 8000

CMD ["uvicorn", "backtest_service.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
