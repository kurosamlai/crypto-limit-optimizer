# Implementation Plan: Crypto Limit Order Optimizer

## Phase 1: Current State (MVP Complete)

- [x] Project structure
- [x] Config management (YAML)
- [x] Data fetcher (ccxt)
- [x] Core optimizer: histogram simulation for single timeframe
- [x] Backtester: walk-forward optimization
- [x] Visualizer: histograms, optimal curves, equity curves
- [x] Command-line pipeline

**Deliverable:** Working prototype that takes OHLCV data and outputs optimal take-profit percentages per timeframe.

## Phase 2: Refinements & Extensions (Next)

- [ ] **Sharpe ratio optimization** – store per-trade returns, compute Sharpe
- [ ] **Volume confirmation filter** – require minimum volume during candle for fill
- [ ] **Multiple symbols aggregation** – compute universal optimal % across top 20 cryptos
- [ ] **Monte Carlo robustness** – bootstrap resampling to compute confidence intervals
- [ ] **ATR-based dynamic scaling** – adjust target % based on recent volatility
- [ ] **Stop-loss integration** – simultaneous histogram for stop-loss and analyze risk-reward
- [ ] **Trend filter module** – only trade in direction of higher timeframe trend

## Phase 3: Production Features

- [ ] **Real-time trading bot** – connect to exchange WebSocket, place actual limit orders
- [ ] **Dashboard** – Streamlit/Dash app to visualize results and adjust parameters
- [ ] **Parameter autotuning** – automatic re-optimization on schedule (e.g., daily)
- [ ] **Performance metrics API** – JSON endpoint for Grafana/Prometheus
- [ ] **Alert system** – notify when optimal % drifts significantly
- [ ] **Multi-exchange support** – compare results across Binance, Coinbase, Bybit

## Phase 4: Advanced Analytics

- [ ] **Machine learning predictor** – use market regime features to predict optimal % in advance
- [ ] **Correlation analysis** – how do optimal %s correlate across assets?
- [ ] **Liquidity impact model** – simulate slippage more realistically based on order book depth
- [ ] **Funding rate integration** – for futures, include funding costs in short calculations
- [ ] **Tax-aware calculations** – account for short-term vs long-term capital gains (if applicable)

## Phase 5: Optimization & Performance

- [ ] **Vectorized backtest** – replace loops with pandas/numpy vectorization for speed
- [ ] **Parallel timeframe processing** – optimize all timeframes concurrently
- [ ] **GPU acceleration** – for Monte Carlo simulations (CUDA)
- [ ] **Incremental updates** – only re-optimize new candles, not entire dataset

## Testing Strategy

### Unit Tests
- `tests/test_optimizer.py`: test compute_gain_histogram with synthetic data
- `tests/test_backtester.py`: test walk-forward logic
- `tests/test_data_fetcher.py`: mock ccxt responses

### Integration Tests
- End-to-end: fetch → optimize → backtest → visualize
- Cross-validation: compare results across multiple days

### Regression Tests
- Fixed dataset with known optimal percentages to ensure no code changes break results

## Documentation Tasks

- [ ] Add docstrings with examples for all public functions
- [ ] Create user guide (markdown) with step-by-step tutorial
- [ ] API reference (Sphinx)
- [ ] Deployment guide (Docker, cloud)

## Risk Warnings

Must include clear disclaimers:
- Past performance does not guarantee future results
- This is not financial advice
- Trading cryptocurrencies carries substantial risk of loss
- Always test thoroughly with paper trading first

## Timeline Estimate

| Phase | Duration (solo dev) |
|-------|-------------------|
| Phase 1 (done) | 4 hours |
| Phase 2 | 2 weeks |
| Phase 3 | 1-2 months |
| Phase 4 | 3-6 months (research-heavy) |
| Phase 5 | 1-2 weeks (spread over time) |

---

**Current focus:** Phase 2 – refine the optimizer with more realistic assumptions (fees, slippage, volume filters) and add stop-loss histogram.
