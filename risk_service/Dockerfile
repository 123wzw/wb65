FROM python:3.11-slim

WORKDIR /app

COPY shared/ /app/shared/
COPY risk_service/requirements.txt /app/risk_service/requirements.txt
RUN pip install --no-cache-dir -r /app/risk_service/requirements.txt

COPY risk_service/ /app/risk_service/

EXPOSE 8001

CMD ["uvicorn", "risk_service.app.main:app", "--host", "0.0.0.0", "--port", "8001"]
