import math
from typing import Optional


def calc_sharpe_ratio(daily_returns: list[float], risk_free_rate: float = 0.03) -> Optional[float]:
    if not daily_returns or len(daily_returns) < 2:
        return None
    mean_ret = sum(daily_returns) / len(daily_returns)
    variance = sum((r - mean_ret) ** 2 for r in daily_returns) / (len(daily_returns) - 1)
    std_ret = math.sqrt(variance) if variance > 0 else 0
    if std_ret == 0:
        return None
    daily_rf = risk_free_rate / 252
    sharpe = (mean_ret - daily_rf) / std_ret * math.sqrt(252)
    return round(sharpe, 4)


def calc_max_drawdown(equity_curve: list[float]) -> Optional[float]:
    if not equity_curve or len(equity_curve) < 2:
        return None
    peak = equity_curve[0]
    max_dd = 0.0
    for value in equity_curve:
        if value > peak:
            peak = value
        dd = (peak - value) / peak if peak > 0 else 0
        if dd > max_dd:
            max_dd = dd
    return round(max_dd, 4)


def calc_annualized_return(total_return: float, trading_days: int) -> Optional[float]:
    if trading_days <= 0 or total_return is None:
        return None
    n = trading_days / 252
    if n <= 0:
        return None
    annualized = (1 + total_return) ** (1 / n) - 1
    return round(annualized, 4)


def calc_annualized_volatility(daily_returns: list[float]) -> Optional[float]:
    if not daily_returns or len(daily_returns) < 2:
        return None
    mean_ret = sum(daily_returns) / len(daily_returns)
    variance = sum((r - mean_ret) ** 2 for r in daily_returns) / (len(daily_returns) - 1)
    vol = math.sqrt(variance) * math.sqrt(252)
    return round(vol, 4)


def calc_win_rate(trade_signals: list[dict]) -> Optional[float]:
    trades = [s for s in trade_signals if s.get("action") == "sell" and "pnl" in s]
    if not trades:
        sells = [s for s in trade_signals if s.get("action") == "sell"]
        buys = [s for s in trade_signals if s.get("action") == "buy"]
        if not sells or not buys:
            return None
        wins = 0
        total = 0
        buy_price = None
        for s in trade_signals:
            if s.get("action") == "buy":
                buy_price = s.get("price")
            elif s.get("action") == "sell" and buy_price is not None:
                sell_price = s.get("price")
                if sell_price and buy_price:
                    total += 1
                    if sell_price > buy_price:
                        wins += 1
                buy_price = None
        return round(wins / total, 4) if total > 0 else None
    wins = sum(1 for t in trades if t["pnl"] > 0)
    return round(wins / len(trades), 4)


def calc_profit_loss_ratio(trade_signals: list[dict]) -> Optional[float]:
    profits = []
    losses = []
    buy_price = None
    for s in trade_signals:
        if s.get("action") == "buy":
            buy_price = s.get("price")
        elif s.get("action") == "sell" and buy_price is not None:
            sell_price = s.get("price")
            if sell_price and buy_price:
                pnl = sell_price - buy_price
                if pnl > 0:
                    profits.append(pnl)
                elif pnl < 0:
                    losses.append(abs(pnl))
            buy_price = None
    if not profits and not losses:
        return None
    avg_profit = sum(profits) / len(profits) if profits else 0
    avg_loss = sum(losses) / len(losses) if losses else 1
    if avg_loss == 0:
        return None
    return round(avg_profit / avg_loss, 4)


def build_equity_curve(trade_signals: list[dict], initial_capital: float) -> list[float]:
    if not trade_signals:
        return [initial_capital]
    equity = initial_capital
    position = 0
    shares = 0
    curve = [equity]
    for s in trade_signals:
        price = s.get("price", 0)
        if s.get("action") == "buy":
            shares = int(equity / price / 100) * 100 if price > 0 else 0
            if shares > 0:
                equity -= shares * price
                position = 1
        elif s.get("action") == "sell" and position == 1:
            equity += shares * price
            shares = 0
            position = 0
        mark_to_market = equity + (shares * price if position == 1 else 0)
        curve.append(mark_to_market)
    return curve


def build_daily_returns(equity_curve: list[float]) -> list[float]:
    if len(equity_curve) < 2:
        return []
    returns = []
    for i in range(1, len(equity_curve)):
        if equity_curve[i - 1] > 0:
            returns.append((equity_curve[i] - equity_curve[i - 1]) / equity_curve[i - 1])
        else:
            returns.append(0)
    return returns


def generate_risk_warnings(
    sharpe_ratio: Optional[float],
    max_drawdown: Optional[float],
    win_rate: Optional[float],
    profit_loss_ratio: Optional[float],
) -> list[dict]:
    warnings = []
    if sharpe_ratio is not None and sharpe_ratio < 0.5:
        warnings.append({
            "level": "high",
            "metric": "sharpe_ratio",
            "message": f"夏普比率 {sharpe_ratio} 过低（< 0.5），策略风险调整后收益不足",
        })
    elif sharpe_ratio is not None and sharpe_ratio < 1.0:
        warnings.append({
            "level": "medium",
            "metric": "sharpe_ratio",
            "message": f"夏普比率 {sharpe_ratio} 偏低（< 1.0），建议优化策略",
        })

    if max_drawdown is not None and max_drawdown > 0.3:
        warnings.append({
            "level": "high",
            "metric": "max_drawdown",
            "message": f"最大回撤 {max_drawdown:.2%} 过大（> 30%），存在严重尾部风险",
        })
    elif max_drawdown is not None and max_drawdown > 0.2:
        warnings.append({
            "level": "medium",
            "metric": "max_drawdown",
            "message": f"最大回撤 {max_drawdown:.2%} 偏大（> 20%），需关注风险控制",
        })

    if win_rate is not None and win_rate < 0.4:
        warnings.append({
            "level": "medium",
            "metric": "win_rate",
            "message": f"胜率 {win_rate:.2%} 偏低（< 40%），需确认盈亏比是否补偿",
        })

    if profit_loss_ratio is not None and profit_loss_ratio < 1.0:
        warnings.append({
            "level": "high",
            "metric": "profit_loss_ratio",
            "message": f"盈亏比 {profit_loss_ratio} < 1.0，亏损交易平均亏损大于盈利交易平均盈利",
        })

    return warnings
