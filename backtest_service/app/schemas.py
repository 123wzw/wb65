from pydantic import BaseModel, Field
from typing import Optional, Any, List
from datetime import datetime


class BacktestSubmit(BaseModel):
    strategy_name: str = Field(..., description="策略名称")
    script_content: str = Field(..., description="策略 Python 脚本内容")
    symbol: str = Field(..., description="标的代码，如 000001.SZ")
    start_date: str = Field(..., description="回测起始日期 YYYY-MM-DD")
    end_date: str = Field(..., description="回测结束日期 YYYY-MM-DD")
    initial_capital: float = Field(default=1000000.0, description="初始资金")


class BacktestResponse(BaseModel):
    task_id: str
    strategy_name: str
    status: str

    class Config:
        from_attributes = True


class BacktestResultResponse(BaseModel):
    id: int
    task_id: str
    strategy_name: str
    symbol: str
    start_date: str
    end_date: str
    status: str
    initial_capital: Optional[float] = None
    final_capital: Optional[float] = None
    total_return: Optional[float] = None
    trade_signals: Optional[Any] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class StrategyItem(BaseModel):
    strategy_name: str = Field(..., description="策略名称")
    script_content: str = Field(..., description="策略 Python 脚本内容")


class StrategyComparisonSubmit(BaseModel):
    strategies: List[StrategyItem] = Field(..., min_length=2, max_length=5, description="待对比的策略列表（2-5 个）")
    symbol: str = Field(..., description="标的代码，如 000001.SZ")
    start_date: str = Field(..., description="回测起始日期 YYYY-MM-DD")
    end_date: str = Field(..., description="回测结束日期 YYYY-MM-DD")
    initial_capital: float = Field(default=1000000.0, description="初始资金")


class StrategyComparisonResponse(BaseModel):
    comparison_id: str
    status: str
    backtest_task_ids: List[str]


class StrategyRankingItem(BaseModel):
    rank: int
    strategy_name: str
    task_id: str
    total_score: float
    total_return: Optional[float] = None
    sharpe_ratio: Optional[float] = None
    max_drawdown: Optional[float] = None
    annualized_return: Optional[float] = None
    win_rate: Optional[float] = None
    profit_loss_ratio: Optional[float] = None
    scores: dict


class StrategyComparisonResultResponse(BaseModel):
    comparison_id: str
    status: str
    symbol: str
    start_date: str
    end_date: str
    initial_capital: float
    rankings: Optional[List[StrategyRankingItem]] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

