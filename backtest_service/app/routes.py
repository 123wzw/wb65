from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from shared.database import get_db
from backtest_service.app.models import BacktestResult, StrategyComparison
from backtest_service.app.schemas import (
    BacktestSubmit,
    BacktestResponse,
    BacktestResultResponse,
    StrategyComparisonSubmit,
    StrategyComparisonResponse,
    StrategyComparisonResultResponse,
)
from backtest_service.app.tasks import run_backtest, aggregate_comparison

import uuid

router = APIRouter(prefix="/backtest", tags=["backtest"])


@router.post("/submit", response_model=BacktestResponse)
def submit_backtest(req: BacktestSubmit, db: Session = Depends(get_db)):
    task_id = str(uuid.uuid4())

    bt_result = BacktestResult(
        task_id=task_id,
        strategy_name=req.strategy_name,
        script_content=req.script_content,
        symbol=req.symbol,
        start_date=req.start_date,
        end_date=req.end_date,
        initial_capital=req.initial_capital,
        status="pending",
    )
    db.add(bt_result)
    db.commit()
    db.refresh(bt_result)

    run_backtest.delay(bt_result.id)

    return BacktestResponse(
        task_id=bt_result.task_id,
        strategy_name=bt_result.strategy_name,
        status=bt_result.status,
    )


@router.get("/result/{task_id}", response_model=BacktestResultResponse)
def get_backtest_result(task_id: str, db: Session = Depends(get_db)):
    bt_result = db.query(BacktestResult).filter(BacktestResult.task_id == task_id).first()
    if not bt_result:
        raise HTTPException(status_code=404, detail="回测结果不存在")
    return bt_result


@router.get("/results", response_model=list[BacktestResultResponse])
def list_backtest_results(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    results = db.query(BacktestResult).order_by(BacktestResult.created_at.desc()).offset(skip).limit(limit).all()
    return results


@router.post("/compare", response_model=StrategyComparisonResponse)
def submit_strategy_comparison(req: StrategyComparisonSubmit, db: Session = Depends(get_db)):
    comparison_id = str(uuid.uuid4())
    backtest_task_ids = []

    for strategy in req.strategies:
        task_id = str(uuid.uuid4())
        bt_result = BacktestResult(
            task_id=task_id,
            strategy_name=strategy.strategy_name,
            script_content=strategy.script_content,
            symbol=req.symbol,
            start_date=req.start_date,
            end_date=req.end_date,
            initial_capital=req.initial_capital,
            status="pending",
        )
        db.add(bt_result)
        db.flush()
        backtest_task_ids.append(task_id)
        run_backtest.delay(bt_result.id)

    comp = StrategyComparison(
        comparison_id=comparison_id,
        symbol=req.symbol,
        start_date=req.start_date,
        end_date=req.end_date,
        initial_capital=req.initial_capital,
        status="pending",
        backtest_task_ids=backtest_task_ids,
    )
    db.add(comp)
    db.commit()

    aggregate_comparison.delay(comparison_id, backtest_task_ids)

    return StrategyComparisonResponse(
        comparison_id=comparison_id,
        status=comp.status,
        backtest_task_ids=backtest_task_ids,
    )


@router.get("/compare/{comparison_id}", response_model=StrategyComparisonResultResponse)
def get_comparison_result(comparison_id: str, db: Session = Depends(get_db)):
    comp = db.query(StrategyComparison).filter(StrategyComparison.comparison_id == comparison_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="对比任务不存在")
    return comp


@router.get("/comparisons", response_model=list[StrategyComparisonResultResponse])
def list_comparison_results(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    results = db.query(StrategyComparison).order_by(StrategyComparison.created_at.desc()).offset(skip).limit(limit).all()
    return results
