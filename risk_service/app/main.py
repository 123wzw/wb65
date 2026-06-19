from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from shared.database import engine, Base
from risk_service.app.routes import router as risk_router

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Risk Service",
    description="持仓风险监控微服务",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(risk_router)


@app.get("/health")
def health_check():
    return {"service": "risk", "status": "healthy"}
