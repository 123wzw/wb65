from typing import Optional


def _normalize(value: Optional[float], higher_is_better: bool = True, default: float = 0.0) -> float:
    if value is None:
        return default
    return float(value)


def score_total_return(value: Optional[float]) -> float:
    v = _normalize(value)
    score = max(0.0, min(100.0, v * 100))
    return round(score, 2)


def score_sharpe_ratio(value: Optional[float]) -> float:
    v = _normalize(value)
    if v < 0:
        return 0.0
    if v >= 3:
        return 100.0
    return round(v * 100 / 3, 2)


def score_max_drawdown(value: Optional[float]) -> float:
    v = _normalize(value)
    if v <= 0:
        return 100.0
    if v >= 0.5:
        return 0.0
    return round((0.5 - v) * 200, 2)


def score_annualized_return(value: Optional[float]) -> float:
    v = _normalize(value)
    if v < 0:
        return 0.0
    if v >= 0.5:
        return 100.0
    return round(v * 200, 2)


def score_win_rate(value: Optional[float]) -> float:
    v = _normalize(value, default=0.5)
    return round(max(0.0, min(100.0, v * 100)), 2)


def score_profit_loss_ratio(value: Optional[float]) -> float:
    v = _normalize(value, default=1.0)
    if v < 0:
        return 0.0
    if v >= 3:
        return 100.0
    return round(v * 100 / 3, 2)


WEIGHTS = {
    "sharpe_ratio": 0.25,
    "max_drawdown": 0.20,
    "annualized_return": 0.20,
    "total_return": 0.15,
    "win_rate": 0.10,
    "profit_loss_ratio": 0.10,
}


def compute_strategy_scores(metrics: dict) -> dict:
    scores = {
        "total_return": score_total_return(metrics.get("total_return")),
        "sharpe_ratio": score_sharpe_ratio(metrics.get("sharpe_ratio")),
        "max_drawdown": score_max_drawdown(metrics.get("max_drawdown")),
        "annualized_return": score_annualized_return(metrics.get("annualized_return")),
        "win_rate": score_win_rate(metrics.get("win_rate")),
        "profit_loss_ratio": score_profit_loss_ratio(metrics.get("profit_loss_ratio")),
    }
    total = sum(scores[k] * WEIGHTS[k] for k in WEIGHTS)
    scores["total_score"] = round(total, 2)
    return scores


def rank_strategies(strategy_metrics_list: list[dict]) -> list[dict]:
    ranked = []
    for m in strategy_metrics_list:
        scores = compute_strategy_scores(m)
        ranked.append({
            "strategy_name": m.get("strategy_name"),
            "task_id": m.get("task_id"),
            "total_return": m.get("total_return"),
            "sharpe_ratio": m.get("sharpe_ratio"),
            "max_drawdown": m.get("max_drawdown"),
            "annualized_return": m.get("annualized_return"),
            "win_rate": m.get("win_rate"),
            "profit_loss_ratio": m.get("profit_loss_ratio"),
            "scores": {k: v for k, v in scores.items() if k != "total_score"},
            "total_score": scores["total_score"],
        })
    ranked.sort(key=lambda x: x["total_score"], reverse=True)
    for i, item in enumerate(ranked):
        item["rank"] = i + 1
    return ranked
