import sys
import json
import traceback


def _default_sma_strategy(kline_data, initial_capital):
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


def main():
    try:
        data = json.loads(sys.stdin.read())
        script_content = data["script_content"]
        kline_data = data["kline_data"]
        initial_capital = data["initial_capital"]

        strategy_globals = {"__builtins__": __builtins__}
        exec(compile(script_content, "<strategy>", "exec"), strategy_globals)

        if "on_bar" not in strategy_globals:
            result = _default_sma_strategy(kline_data, initial_capital)
        else:
            result = strategy_globals["on_bar"](kline_data, initial_capital)
            if not isinstance(result, dict) or "signals" not in result:
                result = _default_sma_strategy(kline_data, initial_capital)

        print(json.dumps({"status": "success", "result": result}))
    except Exception:
        error_info = traceback.format_exc()
        print(json.dumps({"status": "error", "error": error_info}), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
