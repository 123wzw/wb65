from sqlalchemy import Column, Integer, String, Float, DateTime, Text, JSON
from sqlalchemy.sql import func
from shared.database import Base


class BacktestResult(Base):
    __tablename__ = "backtest_results"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String(255), unique=True, index=True)
    strategy_name = Column(String(255), nullable=False)
    script_content = Column(Text, nullable=False)
    symbol = Column(String(50), nullable=False)
    start_date = Column(String(20), nullable=False)
    end_date = Column(String(20), nullable=False)
    status = Column(String(50), default="pending")
    initial_capital = Column(Float, default=1000000.0)
    final_capital = Column(Float, nullable=True)
    total_return = Column(Float, nullable=True)
    trade_signals = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RiskAnalysis(Base):
    __tablename__ = "risk_analyses"

    id = Column(Integer, primary_key=True, index=True)
    backtest_result_id = Column(Integer, index=True)
    task_id = Column(String(255), index=True)
    strategy_name = Column(String(255), nullable=False)
    symbol = Column(String(50), nullable=False)
    sharpe_ratio = Column(Float, nullable=True)
    max_drawdown = Column(Float, nullable=True)
    annualized_return = Column(Float, nullable=True)
    annualized_volatility = Column(Float, nullable=True)
    win_rate = Column(Float, nullable=True)
    profit_loss_ratio = Column(Float, nullable=True)
    risk_warnings = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class StrategyComparison(Base):
    __tablename__ = "strategy_comparisons"

    id = Column(Integer, primary_key=True, index=True)
    comparison_id = Column(String(255), unique=True, index=True)
    symbol = Column(String(50), nullable=False)
    start_date = Column(String(20), nullable=False)
    end_date = Column(String(20), nullable=False)
    initial_capital = Column(Float, default=1000000.0)
    status = Column(String(50), default="pending")
    backtest_task_ids = Column(JSON, nullable=False)
    rankings = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

