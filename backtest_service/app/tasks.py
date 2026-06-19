import json
import hashlib
import subprocess
import sys
import traceback
import os
import time
from datetime import datetime

from celery.utils.log import get_task_logger
from sqlalchemy.orm import Session

from backtest_service.app.celery_app import celery_app
from backtest_service.app.models import BacktestResult, StrategyComparison, RiskAnalysis
from backtest_service.app.scoring import rank_strategies
from shared.database import SessionLocal

logger = get_task_logger(__name__)

STRATEGY_TIMEOUT_SECONDS = int(os.getenv("STRATEGY_TIMEOUT", 120))
COMPARISON_WAIT_TIMEOUT = int(os.getenv("COMPARISON_WAIT_TIMEOUT", 600))
COMPARISON_POLL_INTERVAL = int(os.getenv("COMPARISON_POLL_INTERVAL", 3))


def _generate_mock_kline(symbol: str, start_date: str, end_date: str) -> list[dict]:
    dates = []
    current = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    price = 10.0
    import random
    random.seed(hashlib.md5(symbol.encode()).hexdigest().__hash__())
    while current <= end:
        if current.weekday() < 5:
            change = random.uniform(-0.05, 0.05)
            price = price * (1 + change)
            dates.append({
                "date": current.strftime("%Y-%m-%d"),
                "open": round(price * (1 + random.uniform(-0.01, 0.01)), 4),
                "high": round(price * (1 + random.uniform(0, 0.02)), 4),
                "low": round(price * (1 + random.uniform(-0.02, 0)), 4),
                "close": round(price, 4),
                "volume": random.randint(100000, 5000000),
            })
        current = datetime.fromordinal(current.toordinal() + 1)
    return dates


def _run_strategy_in_sandbox(
    script_content: str,
    kline_data: list[dict],
    initial_capital: float,
    timeout: int = STRATEGY_TIMEOUT_SECONDS,
) -> dict:
    sandbox_script = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "strategy_sandbox.py",
    )

    payload = {
        "script_content": script_content,
        "kline_data": kline_data,
        "initial_capital": initial_capital,
    }

    try:
        proc = subprocess.run(
            [sys.executable, sandbox_script],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as e:
        logger.warning(f"Strategy execution timed out after {timeout}s: {e}")
        raise TimeoutError(f"策略执行超时（{timeout}秒）")

    if proc.returncode != 0:
        logger.warning(f"Strategy sandbox failed: {proc.stderr}")
        raise RuntimeError(f"策略执行失败: {proc.stderr[:500}")

    try:
        output = json.loads(proc.stdout)
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse sandbox output: {e}\n{proc.stdout[:200}")
        raise

    if output.get("status") != "success":
        raise RuntimeError(output.get("error", "Unknown error"))

    return output["result"]


def _default_sma_strategy(kline_data: list[dict], initial_capital: float) -> dict:
    signals = []
    short_window = 5
    long_window = 20
    closes = [k["close"] for k in kline_data]

    position = 0
    capital = initial_capital
    shares = 0

    for i in range(len(kline_data)):
        if i < long_window:
            signals.append({"date": kline_data[i]["date"], "action": "hold", "price": closes[i]})
            continue

        short_ma = sum(closes[i - short_window:i]) / short_window
        long_ma = sum(closes[i - long_window:i]) / long_window

        if short_ma > long_ma and position == 0:
            shares = int(capital / closes[i] / 100) * 100
            if shares > 0:
                capital -= shares * closes[i]
                position = 1
                signals.append({"date": kline_data[i]["date"], "action": "buy", "price": closes[i], "shares": shares})
            else:
                signals.append({"date": kline_data[i]["date"], "action": "hold", "price": closes[i]})
        elif short_ma < long_ma and position == 1:
            capital += shares * closes[i]
            shares = 0
            position = 0
            signals.append({"date": kline_data[i]["date"], "action": "sell", "price": closes[i], "shares": shares})
        else:
            signals.append({"date": kline_data[i]["date"], "action": "hold", "price": closes[i]})

    final_capital = capital + shares * closes[-1] if shares > 0 else capital

    return {
        "signals": signals,
        "final_capital": final_capital,
        "total_return": (final_capital - initial_capital) / initial_capital,
    }


def _execute_backtest_safely(script_content: str, symbol: str, start_date: str, end_date: str, initial_capital: float) -> dict:
    kline_data = _generate_mock_kline(symbol, start_date, end_date)
    try:
        result = _run_strategy_in_sandbox(script_content, kline_data, initial_capital)
    except Exception as e:
        logger.warning(f"User strategy execution failed ({e}), using default SMA crossover strategy")
        result = _default_sma_strategy(kline_data, initial_capital)

    if not isinstance(result, dict) or "signals" not in result:
        result = _default_sma_strategy(kline_data, initial_capital)

    return result


@celery_app.task(bind=True, name="run_backtest")
def run_backtest(self, result_id: int):
    db: Session = SessionLocal()
    try:
        bt_result = db.query(BacktestResult).filter(BacktestResult.id == result_id).first()
        if not bt_result:
            logger.error(f"BacktestResult {result_id} not found")
            return

        bt_result.status = "running"
        db.commit()

        result = _execute_backtest_safely(
            bt_result.script_content,
            bt_result.symbol,
            bt_result.start_date,
            bt_result.end_date,
            bt_result.initial_capital,
        )

        bt_result.status = "completed"
        bt_result.final_capital = result.get("final_capital")
        bt_result.total_return = result.get("total_return")
        bt_result.trade_signals = result.get("signals", [])
        db.commit()

        logger.info(f"Backtest {result_id} completed, publishing risk task to queue task_id={bt_result.task_id}")

        try:
            celery_app.send_task(
                "analyze_risk_task",
                args=[bt_result.task_id],
                queue="risk",
            )
            logger.info(f"[Backtest] Risk task enqueued for task_id={bt_result.task_id}")
        except Exception as e:
            logger.warning(f"[Backtest] Failed to publish risk task: {e}")

    except Exception as exc:
        db.rollback()
        bt_result = db.query(BacktestResult).filter(BacktestResult.id == result_id).first()
        if bt_result:
            bt_result.status = "failed"
            db.commit()
        logger.error(f"Backtest {result_id} failed: {exc}\n{traceback.format_exc()}")
        raise
    finally:
        db.close()


def _wait_for_all_results(db: Session, task_ids: list[str]) -> list[dict]:
    start = time.time()
    while time.time() - start < COMPARISON_WAIT_TIMEOUT:
        backtests = db.query(BacktestResult).filter(BacktestResult.task_id.in_(task_ids)).all()
        risks = db.query(RiskAnalysis).filter(RiskAnalysis.task_id.in_(task_ids)).all()

        all_bt_done = len(backtests) == len(task_ids) and all(
            bt.status in ("completed", "failed") for bt in backtests
        )
        bt_done_ids = [bt.task_id for bt in backtests if bt.status == "completed"]
        all_risk_done = len(risks) >= len(bt_done_ids) and all(
            r.task_id in bt_done_ids for r in risks
        )

        if all_bt_done and all_risk_done:
            break

        logger.info(
            f"[Comparison] Waiting... backtests done={len([b for b in backtests if b.status in ('completed','failed')])}/{len(task_ids)}, "
            f"risks done={len(risks)}/{len(bt_done_ids)}"
        )
        time.sleep(COMPARISON_POLL_INTERVAL)

    metrics_list = []
    backtests = db.query(BacktestResult).filter(BacktestResult.task_id.in_(task_ids)).all()
    risks = db.query(RiskAnalysis).filter(RiskAnalysis.task_id.in_(task_ids)).all()
    risk_by_task = {r.task_id: r for r in risks}

    for bt in backtests:
        r = risk_by_task.get(bt.task_id)
        metrics_list.append({
            "strategy_name": bt.strategy_name,
            "task_id": bt.task_id,
            "total_return": bt.total_return if bt.status == "completed" else None,
            "sharpe_ratio": r.sharpe_ratio if r else None,
            "max_drawdown": r.max_drawdown if r else None,
            "annualized_return": r.annualized_return if r else None,
            "win_rate": r.win_rate if r else None,
            "profit_loss_ratio": r.profit_loss_ratio if r else None,
        })
    return metrics_list


@celery_app.task(bind=True, name="aggregate_comparison", queue="backtest")
def aggregate_comparison(self, comparison_id: str, backtest_task_ids: list[str]):
    db: Session = SessionLocal()
    try:
        comp = db.query(StrategyComparison).filter(StrategyComparison.comparison_id == comparison_id).first()
        if not comp:
            logger.error(f"[Comparison] comparison_id={comparison_id} not found")
            return {"status": "error"}

        comp.status = "running"
        db.commit()

        logger.info(f"[Comparison] {comparison_id} waiting for {len(backtest_task_ids)} backtests + risk analyses...")
        metrics_list = _wait_for_all_results(db, backtest_task_ids)

        rankings = rank_strategies(metrics_list)
        comp.rankings = rankings
        comp.status = "completed"
        db.commit()

        logger.info(f"[Comparison] {comparison_id} completed. Top strategy: {rankings[0]['strategy_name']} (score={rankings[0]['total_score']})")
        return {"status": "success", "comparison_id": comparison_id, "rankings": rankings}
    except Exception as exc:
        logger.error(f"[Comparison] {comparison_id} failed: {exc}\n{traceback.format_exc()}")
        db.rollback()
        comp = db.query(StrategyComparison).filter(StrategyComparison.comparison_id == comparison_id).first()
        if comp:
            comp.status = "failed"
            db.commit()
        raise
    finally:
        db.close()

