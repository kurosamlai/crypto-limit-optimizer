# Crypto Limit Order Optimizer

Adaptive take-profit/stop-loss optimization across multiple timeframes using historical candle data.

## Strategy Overview

1. **Multi-timeframe iteration** – analyze from low to high timeframes (e.g., 1m → 5m → 15m → 1h → 4h → 1d)
2. **Histogram analysis** – for each timeframe:
   - Compute `max_gain = (high - open) / open` over past N candles (e.g., 1000)
   - For a range of target percentages (0.1% to 10%), simulate limit orders:
     - If price reaches `open * (1 + X%)` during the candle, count it as a fill and stop further tracking for that candle
     - If not reached by candle close, use fallback: sell at close price
   - Build histogram of total gains for each X%
3. **Optimal percentage** – choose X% that maximizes expected gain (or risk-adjusted metric)
4. **Shorting** – similar but using `(low - open) / open` for drops
5. **Plot** – optimal percentage vs timeframe

## Project Structure

```
crypto-limit-optimizer/
├── README.md
├── requirements.txt
├── configs/
│   ├── default.yaml
│   └── symbols.yaml
├── src/
│   ├── data_fetcher.py   # fetch OHLCV from crypto APIs (Binance, Coinbase, etc.)
│   ├── optimizer.py      # core histogram & optimization logic
│   ├── backtester.py     # simulate trades with computed percentages
│   ├── visualizer.py     # plot histograms, optimal % curves
│   └── config_loader.py  # load YAML configs
├── notebooks/
│   └── exploratory.ipynb
├── tests/
│   └── test_optimizer.py
├── data/                 # cached OHLCV data (CSV/Parquet)
└── results/              # plots, optimization results, metrics
```

## Dependencies

- Python 3.10+
- pandas, numpy
- ccxt (for live crypto data)
- matplotlib / plotly
- pyyaml
- tqdm (progress bars)

## Quick Start

```bash
pip install -r requirements.txt
python src/data_fetcher.py --symbol BTC/USDT --timeframe 5m --limit 1000
python src/optimizer.py --input data/BTC_USDT_5m.csv --output results/
python src/visualizer.py --input results/
```

## Configuration

Edit `configs/default.yaml`:

```yaml
timeframes: ["1m", "5m", "15m", "1h", "4h", "1d"]
lookback_candles: 1000
gain_percentages: [0.1, 0.2, 0.5, 1, 2, 3, 5, 8, 10]
include_fallback: true   # sell at close if limit not hit
short_enabled: true
metrics:
  - total_gain
  - sharpe_ratio
  - win_rate
  - max_drawdown
```

## Key Implementation Notes

- Use vectorized pandas operations for speed
- Avoid lookahead: when evaluating candle i, only use data up to i
- For histogram smoothing, consider kernel density estimation (KDE)
- Walk-forward optimization: split data into training/validation windows
-手续费 (fees) should be subtracted from gains (e.g., 0.1% per trade)

## Extensions

- Volume confirmation: require minimum volume for limit fills
- Trend filter: only take longs if EMA(20) > EMA(50)
- Volatility adjustment: scale target % by ATR
- Monte Carlo: randomize candle order to test robustness
- Multi-symbol aggregation: find universal optimal % across top 10 cryptos

## Status

🚧 In development – initial data fetcher and optimizer in progress.
