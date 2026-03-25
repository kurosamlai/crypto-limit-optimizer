#!/usr/bin/env python3
"""
Test script for TAO/USD (Bittensor) using the crypto-limit-optimizer.

This script:
1. Fetches historical OHLCV data for TAO/USDT (or TAO/USD) from a crypto exchange
2. Runs the full optimizer pipeline
3. Generates CSV outputs and PNG plots in the results directory

Usage:
    python test_tao.py --exchange binance --symbol TAO/USDT --timeframe 5m --limit 2000
    python test_tao.py --exchange bybit --symbol TAO/USD --timeframe 1h --limit 1000

Requirements: pip install -r requirements.txt
"""

import argparse
import pandas as pd
from pathlib import Path
import sys
import os

# Add src to path
sys.path.append('src')
from data_fetcher import CryptoDataFetcher
from optimizer import LimitOptimizer
from visualizer import ResultVisualizer
import yaml

def main():
    parser = argparse.ArgumentParser(description="Test TAO/USD limit order optimization")
    parser.add_argument('--exchange', default='binance', help='Exchange name (binance, bybit, coinbase, etc.)')
    parser.add_argument('--symbol', default='TAO/USDT', help='Trading symbol (TAO/USDT or TAO/USD)')
    parser.add_argument('--timeframe', default='5m', help='Candle timeframe (1m, 5m, 15m, 1h, 4h, 1d)')
    parser.add_argument('--limit', type=int, default=2000, help='Number of candles to fetch')
    parser.add_argument('--config', default='configs/default.yaml', help='Config file')
    parser.add_argument('--data_dir', default='data', help='Data directory')
    parser.add_argument('--results_dir', default='results', help='Results directory')
    parser.add_argument('--skip_fetch', action='store_true', help='Skip fetching, use existing CSV')
    args = parser.parse_args()
    
    # Load config
    with open(args.config, 'r') as f:
        config = yaml.safe_load(f)
    
    data_dir = Path(args.data_dir)
    results_dir = Path(args.results_dir)
    data_dir.mkdir(exist_ok=True)
    results_dir.mkdir(exist_ok=True)
    
    # Step 1: Fetch data (if needed)
    if not args.skip_fetch:
        print(f"=== Fetching {args.symbol} from {args.exchange} ===")
        # Temporarily override exchange in config
        original_exchange = config.get('exchange', {}).get('name', 'binance')
        config['exchange'] = {'name': args.exchange, 'enable_rate_limit': True, 'timeout': 30000, 'max_retries': 3}
        
        fetcher = CryptoDataFetcher(args.config)
        df = fetcher.fetch_ohlcv(args.symbol, args.timeframe, args.limit)
        filename = fetcher.save_to_csv(df, args.symbol, args.timeframe, str(data_dir))
        print(f"Data saved to: {filename}")
        
        # Restore original exchange config
        config['exchange'] = {'name': original_exchange, 'enable_rate_limit': True, 'timeout': 30000, 'max_retries': 3}
    else:
        # Use existing CSV
        filename = data_dir / f"{args.symbol.replace('/', '_')}_{args.timeframe}.csv"
        if not filename.exists():
            print(f"Error: Data file {filename} not found. Run without --skip_fetch to fetch data.")
            sys.exit(1)
        df = pd.read_csv(filename, index_col=0, parse_dates=True)
        print(f"Loaded data from {filename}: {len(df)} candles")
    
    # Step 2: Optimize
    print("\n=== Optimization ===")
    optimizer = LimitOptimizer(config)
    optimizer.config['timeframe'] = args.timeframe
    
    # Long
    long_res = optimizer.optimize_timeframe(df, is_long=True)
    print(f"\nLONG RESULTS:")
    print(f"  Optimal % (arith): {long_res['optimal_pct_arith']:.2f}%")
    print(f"  Optimal % (compound): {long_res['optimal_pct_compound']:.2f}%")
    print(f"  Total gain (arith): {long_res['expected_total_gain_arith']:.2%}")
    print(f"  Total gain (compound): {long_res['expected_total_gain_compound']:.2%}")
    print(f"  Fill rate: {long_res['fill_rate']:.2%}")
    print(f"  Win rate: {long_res['win_rate']:.2%}")
    
    # Short (if enabled)
    if config['short_enabled']:
        short_res = optimizer.optimize_timeframe(df, is_long=False)
        print(f"\nSHORT RESULTS:")
        print(f"  Optimal % (arith): {short_res['optimal_pct_arith']:.2f}%")
        print(f"  Optimal % (compound): {short_res['optimal_pct_compound']:.2f}%")
        print(f"  Total gain (arith): {short_res['expected_total_gain_arith']:.2%}")
        print(f"  Total gain (compound): {short_res['expected_total_gain_compound']:.2%}")
        print(f"  Fill rate: {short_res['fill_rate']:.2%}")
        print(f"  Win rate: {short_res['win_rate']:.2%}")
    
    # Step 3: Save outputs
    print("\n=== Saving Results ===")
    
    # Save histograms
    long_hist = long_res['histogram']
    long_hist.to_csv(results_dir / f"histogram_long_{args.timeframe}.csv", index=False)
    print(f"Saved: histogram_long_{args.timeframe}.csv")
    
    if config['short_enabled']:
        short_hist = short_res['histogram']
        short_hist.to_csv(results_dir / f"histogram_short_{args.timeframe}.csv", index=False)
        print(f"Saved: histogram_short_{args.timeframe}.csv")
    
    # Save summary
    summary = pd.DataFrame([{
        'timeframe': args.timeframe,
        'mode': 'long',
        'optimal_pct_arith': long_res['optimal_pct_arith'],
        'optimal_pct_compound': long_res['optimal_pct_compound'],
        'total_gain_arith': long_res['expected_total_gain_arith'],
        'total_gain_compound': long_res['expected_total_gain_compound'],
        'avg_gain': long_res['expected_avg_gain'],
        'fill_rate': long_res['fill_rate'],
        'win_rate': long_res['win_rate']
    }])
    if config['short_enabled']:
        summary = pd.concat([summary, pd.DataFrame([{
            'timeframe': args.timeframe,
            'mode': 'short',
            'optimal_pct_arith': short_res['optimal_pct_arith'],
            'optimal_pct_compound': short_res['optimal_pct_compound'],
            'total_gain_arith': short_res['expected_total_gain_arith'],
            'total_gain_compound': short_res['expected_total_gain_compound'],
            'avg_gain': short_res['expected_avg_gain'],
            'fill_rate': short_res['fill_rate'],
            'win_rate': short_res['win_rate']
        }])], ignore_index=True)
    
    summary.to_csv(results_dir / "tao_summary.csv", index=False)
    print(f"Saved: tao_summary.csv")
    
    # Step 4: Visualize
    print("\n=== Generating Plots ===")
    visualizer = ResultVisualizer(str(results_dir))
    visualizer.plot_histogram(long_hist, args.timeframe, is_long=True)
    if config['short_enabled']:
        visualizer.plot_histogram(short_hist, args.timeframe, is_long=False)
    
    print(f"\n✅ TAO test complete!")
    print(f"   Data: {filename}")
    print(f"   Results: {results_dir}/")
    print(f"   - histograms: histogram_both_long_*.png, histogram_both_short_*.png")
    print(f"   - summary CSV: tao_summary.csv")

if __name__ == "__main__":
    main()
