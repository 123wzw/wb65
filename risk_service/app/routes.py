from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session

from shared.database import get_db
from risk_service.app.models import RiskAnalysis, BacktestResult
from risk_service.app.schemas import RiskAnalysisRequest, RiskAnalysisResponse
from risk_service.app.analysis import (
    calc_sharpe_ratio,
    calc_max_drawdown,
    calc_annualized_return,
    calc_annualized_volatility,
    calc_win_rate,
    calc_profit_loss_ratio,
    build_equity_curve,
    build_daily_returns,
    generate_risk_warnings,
)

router = APIRouter(prefix="/risk", tags=["risk"])


def _perform_analysis(
    backtest_result_id: int,
    task_id: str,
    strategy_name: str,
    symbol: str,
    trade_signals: list,
    initial_capital: float,
    total_return: float,
) -> dict:
    equity_curve = build_equity_curve(trade_signals, initial_capital or 1000000.0)
    daily_returns = build_daily_returns(equity_curve)
    trading_days = len(daily_returns)

    sharpe_ratio = calc_sharpe_ratio(daily_returns)
    max_drawdown = calc_max_drawdown(equity_curve)
    annualized_return = calc_annualized_return(total_return or 0, trading_days)
    annualized_volatility = calc_annualized_volatility(daily_returns)
    win_rate = calc_win_rate(trade_signals)
    profit_loss_ratio = calc_profit_loss_ratio(trade_signals)

    risk_warnings = generate_risk_warnings(sharpe_ratio, max_drawdown, win_rate, profit_loss_ratio)

    return {
        "backtest_result_id": backtest_result_id,
        "task_id": task_id,
        "strategy_name": strategy_name,
        "symbol": symbol,
        "sharpe_ratio": sharpe_ratio,
        "max_drawdown": max_drawdown,
        "annualized_return": annualized_return,
        "annualized_volatility": annualized_volatility,
        "win_rate": win_rate,
        "profit_loss_ratio": profit_loss_ratio,
        "risk_warnings": risk_warnings,
    }


@router.post("/analyze", response_model=RiskAnalysisResponse)
def analyze_risk(req: RiskAnalysisRequest, db: Session = Depends(get_db)):
    result = _perform_analysis(
        backtest_result_id=req.backtest_result_id,
        task_id=req.task_id,
        strategy_name=req.strategy_name,
        symbol=req.symbol,
        trade_signals=req.trade_signals,
        initial_capital=req.initial_capital,
        total_return=req.total_return,
    )

    analysis = RiskAnalysis(**result)
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    return analysis


@router.post("/analyze/{task_id}", response_model=RiskAnalysisResponse)
def analyze_risk_by_task_id(task_id: str, db: Session = Depends(get_db)):
    bt = db.query(BacktestResult).filter(BacktestResult.task_id == task_id).first()
    if not bt:
        raise HTTPException(status_code=404, detail=f"回测任务 {task_id} 不存在")
    if bt.status != "completed":
        raise HTTPException(status_code=400, detail=f"回测任务状态为 {bt.status}，尚未完成")

    if not bt.trade_signals:
        raise HTTPException(status_code=400, detail="回测结果中没有交易信号数据")

    result = _perform_analysis(
        backtest_result_id=bt.id,
        task_id=bt.task_id,
        strategy_name=bt.strategy_name,
        symbol=bt.symbol,
        trade_signals=bt.trade_signals,
        initial_capital=bt.initial_capital,
        total_return=bt.total_return,
    )

    existing = db.query(RiskAnalysis).filter(RiskAnalysis.task_id == task_id).first()
    if existing:
        for key, value in result.items():
            setattr(existing, key, value)
        analysis = existing
    else:
        analysis = RiskAnalysis(**result)
        db.add(analysis)

    db.commit()
    db.refresh(analysis)

    return analysis


@router.get("/analysis/{task_id}", response_model=RiskAnalysisResponse)
def get_risk_analysis(task_id: str, db: Session = Depends(get_db)):
    analysis = db.query(RiskAnalysis).filter(RiskAnalysis.task_id == task_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="风险分析结果不存在")
    return analysis


@router.get("/analyses", response_model=list[RiskAnalysisResponse])
def list_risk_analyses(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    results = db.query(RiskAnalysis).order_by(RiskAnalysis.created_at.desc()).offset(skip).limit(limit).all()
    return results
