# Data Directory

This directory is for cached OHLCV data in CSV format.

## File Naming Convention

```
SYMBOL_TIMEFRAME.csv
```

Example:
- `BTC_USDT_5m.csv`
- `ETH_USDT_1h.csv`
- `SOL_USDT_15m.csv`

## CSV Format

The CSV files should have the following columns:

| Column | Type | Description |
|--------|------|-------------|
| timestamp (index) | datetime | Candle open time |
| open | float | Opening price |
| high | float | Highest price during candle |
| low | float | Lowest price during candle |
| close | float | Closing price |
| volume | float | Trading volume (quote asset) |

Additional computed columns (added by data_fetcher or backtester):
- `pct_change` – percent change from previous close
- `high_open_pct` – `(high - open) / open`
- `low_open_pct` – `(low - open) / open`

## Obtaining Data

### Option 1: Use the provided fetcher
```bash
python src/data_fetcher.py --symbol BTC/USDT --timeframe 5m --limit 1000
```

### Option 2: Download manually from exchange
You can export CSV from TradingView, Binance, etc. Ensure columns match.

### Option 3: Use ccxt in your own script
```python
import ccxt
exchange = ccxt.binance()
ohlcv = exchange.fetch_ohlcv('BTC/USDT', '5m', limit=1000)
# Convert to DataFrame with proper column names
```

## Data Storage Tips

- Use Parquet for large datasets (not implemented yet, but easy to add)
- Keep different symbols in separate files
- Record the fetch date in a metadata file if you need to track freshness
- For backtesting, ensure data continuity (no missing candles)
