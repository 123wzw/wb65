from pydantic import BaseModel, Field
from typing import Optional, Any
from datetime import datetime


class RiskAnalysisRequest(BaseModel):
    backtest_result_id: int
    task_id: str
    strategy_name: str
    symbol: str = ""
    trade_signals: list[dict] = Field(default_factory=list)
    initial_capital: Optional[float] = None
    final_capital: Optional[float] = None
    total_return: Optional[float] = None


class RiskAnalysisResponse(BaseModel):
    id: int
    backtest_result_id: int
    task_id: str
    strategy_name: str
    symbol: str
    sharpe_ratio: Optional[float] = None
    max_drawdown: Optional[float] = None
    annualized_return: Optional[float] = None
    annualized_volatility: Optional[float] = None
    win_rate: Optional[float] = None
    profit_loss_ratio: Optional[float] = None
    risk_warnings: Optional[Any] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True
