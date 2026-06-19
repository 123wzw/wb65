from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from shared.database import engine, Base
from backtest_service.app.routes import router as backtest_router

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Backtest Service",
    description="量化策略回测微服务",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(backtest_router)


@app.get("/health")
def health_check():
    return {"service": "backtest", "status": "healthy"}
