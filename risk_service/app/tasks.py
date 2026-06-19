import traceback

from celery.utils.log import get_task_logger
from sqlalchemy.orm import Session

from risk_service.app.celery_app import celery_app
from risk_service.app.models import RiskAnalysis, BacktestResult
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
from shared.database import SessionLocal

logger = get_task_logger(__name__)


def _perform_analysis_for(bt: BacktestResult) -> dict:
    equity_curve = build_equity_curve(bt.trade_signals or [], bt.initial_capital or 1000000.0)
    daily_returns = build_daily_returns(equity_curve)
    trading_days = len(daily_returns)

    sharpe_ratio = calc_sharpe_ratio(daily_returns)
    max_drawdown = calc_max_drawdown(equity_curve)
    annualized_return = calc_annualized_return(bt.total_return or 0, trading_days)
    annualized_volatility = calc_annualized_volatility(daily_returns)
    win_rate = calc_win_rate(bt.trade_signals or [])
    profit_loss_ratio = calc_profit_loss_ratio(bt.trade_signals or [])

    risk_warnings = generate_risk_warnings(sharpe_ratio, max_drawdown, win_rate, profit_loss_ratio)

    return {
        "backtest_result_id": bt.id,
        "task_id": bt.task_id,
        "strategy_name": bt.strategy_name,
        "symbol": bt.symbol,
        "sharpe_ratio": sharpe_ratio,
        "max_drawdown": max_drawdown,
        "annualized_return": annualized_return,
        "annualized_volatility": annualized_volatility,
        "win_rate": win_rate,
        "profit_loss_ratio": profit_loss_ratio,
        "risk_warnings": risk_warnings,
    }


@celery_app.task(bind=True, name="analyze_risk_task", queue="risk")
def analyze_risk_task(self, backtest_task_id: str):
    db: Session = SessionLocal()
    try:
        logger.info(f"[Risk] Consuming analysis request for task_id={backtest_task_id}")

        bt = db.query(BacktestResult).filter(BacktestResult.task_id == backtest_task_id).first()
        if not bt:
            logger.error(f"[Risk] Backtest task {backtest_task_id} not found")
            return {"status": "error", "message": "backtest not found"}

        if bt.status != "completed" or not bt.trade_signals:
            logger.warning(f"[Risk] Backtest {backtest_task_id} not ready (status={bt.status})")
            return {"status": "skipped", "message": "backtest not completed"}

        result_dict = _perform_analysis_for(bt)

        existing = db.query(RiskAnalysis).filter(RiskAnalysis.task_id == backtest_task_id).first()
        if existing:
            for key, value in result_dict.items():
                setattr(existing, key, value)
            analysis = existing
        else:
            analysis = RiskAnalysis(**result_dict)
            db.add(analysis)
        db.commit()
        db.refresh(analysis)

        logger.info(f"[Risk] Analysis completed for {backtest_task_id}: sharpe={analysis.sharpe_ratio}, max_dd={analysis.max_drawdown}")
        return {"status": "success", "analysis_id": analysis.id, "task_id": backtest_task_id}
    except Exception as exc:
        logger.error(f"[Risk] Analysis failed for {backtest_task_id}: {exc}\n{traceback.format_exc()}")
        db.rollback()
        raise
    finally:
        db.close()
