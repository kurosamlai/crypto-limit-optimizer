#!/usr/bin/env python3
"""
Comprehensive TAO/USD test script across multiple timeframes.

Generates for each timeframe (5m, 15m, 1h, 4h, 1d):
  1. Histogram (arith + compound) - bar chart
  2. Spectrum graph (line chart) - total gain vs target % (arith & compound)
  3. CSV: histogram data + summary

Outputs organized in results/ by timeframe.
"""

import argparse
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
import sys
import os

sys.path.append('src')
from data_fetcher import CryptoDataFetcher
from optimizer import LimitOptimizer
import yaml

def plot_histogram(histogram_df, timeframe, is_long, output_dir):
    """Combined histogram (arith + compound) as dual-axis or subplots."""
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
    
    bin_centers = histogram_df['target_pct'].values
    if len(bin_centers) > 1:
        diffs = np.diff(np.sort(bin_centers))
        width = np.median(diffs) * 0.8
    else:
        width = 0.1
    
    # Arithmetic sum
    ax1.bar(histogram_df['target_pct'], histogram_df['total_gain_arith'], width=width, alpha=0.7, color='blue')
    ax1.set_ylabel('Total Gain (Arithmetic Sum)')
    ax1.set_title(f'{"Long" if is_long else "Short"} Histogram - {timeframe}')
    ax1.grid(True, alpha=0.3)
    opt_arith = histogram_df.loc[histogram_df['total_gain_arith'].idxmax(), 'target_pct']
    ax1.axvline(opt_arith, color='blue', linestyle='--', label=f'Optimal: {opt_arith:.2f}%')
    ax1.legend()
    
    # Compound growth
    ax2.bar(histogram_df['target_pct'], histogram_df['total_gain_compound'], width=width, alpha=0.7, color='green')
    ax2.set_xlabel('Target Take-Profit %')
    ax2.set_ylabel('Total Gain (Compound)')
    ax2.grid(True, alpha=0.3)
    opt_comp = histogram_df.loc[histogram_df['total_gain_compound'].idxmax(), 'target_pct']
    ax2.axvline(opt_comp, color='green', linestyle='--', label=f'Optimal: {opt_comp:.2f}%')
    ax2.legend()
    
    filename = output_dir / f"histogram_{'long' if is_long else 'short'}_{timeframe}.png"
    plt.tight_layout()
    plt.savefig(filename, dpi=150)
    plt.close()
    print(f"  Saved histogram: {filename}")

def plot_spectrum(histogram_df, timeframe, is_long, output_dir):
    """Line chart: total gain vs target % (spectrum)."""
    fig, ax = plt.subplots(figsize=(12, 6))
    
    ax.plot(histogram_df['target_pct'], histogram_df['total_gain_arith'], marker='o', label='Arithmetic', linewidth=2, color='blue')
    ax.plot(histogram_df['target_pct'], histogram_df['total_gain_compound'], marker='s', label='Compound', linewidth=2, color='green')
    
    # Mark optimal points
    opt_arith = histogram_df.loc[histogram_df['total_gain_arith'].idxmax(), 'target_pct']
    opt_comp = histogram_df.loc[histogram_df['total_gain_compound'].idxmax(), 'target_pct']
    ax.axvline(opt_arith, color='blue', linestyle='--', alpha=0.5)
    ax.axvline(opt_comp, color='green', linestyle='--', alpha=0.5)
    
    ax.set_xlabel('Target Take-Profit %')
    ax.set_ylabel('Total Gain')
    ax.set_title(f'{"Long" if is_long else "Short"} Gain Spectrum - {timeframe}')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    filename = output_dir / f"spectrum_{'long' if is_long else 'short'}_{timeframe}.png"
    plt.tight_layout()
    plt.savefig(filename, dpi=150)
    plt.close()
    print(f"  Saved spectrum: {filename}")

def main():
    parser = argparse.ArgumentParser(description="Multi-timeframe TAO optimizer with histograms and spectrum graphs")
    parser.add_argument('--exchange', default='binance', help='Exchange (binance, bybit, coinbase)')
    parser.add_argument('--symbol', default='TAO/USDT', help='Trading symbol')
    parser.add_argument('--timeframes', default='5m,15m,1h,4h,1d', help='Comma-separated timeframes')
    parser.add_argument('--limit_per_tf', type=int, default=2000, help='Candles per timeframe')
    parser.add_argument('--config', default='configs/default.yaml')
    parser.add_argument('--data_dir', default='data')
    parser.add_argument('--results_dir', default='results_tao')
    parser.add_argument('--skip_fetch', action='store_true')
    args = parser.parse_args()
    
    # Load config
    with open(args.config, 'r') as f:
        config = yaml.safe_load(f)
    
    timeframes = args.timeframes.split(',')
    data_dir = Path(args.data_dir)
    results_base = Path(args.results_dir)
    data_dir.mkdir(exist_ok=True)
    results_base.mkdir(exist_ok=True)
    
    # Summary across all timeframes
    overall_summary = []
    
    for tf in timeframes:
        print(f"\n{'='*60}")
        print(f"PROCESSING {args.symbol} - {tf}")
        print('='*60)
        
        # Create per-timeframe results directory
        tf_dir = results_base / tf
        tf_dir.mkdir(exist_ok=True)
        
        # Fetch data if needed
        if not args.skip_fetch:
            print(f"Fetching {args.symbol} {tf} from {args.exchange}...")
            original_exchange = config.get('exchange', {}).get('name', 'binance')
            config['exchange'] = {'name': args.exchange, 'enable_rate_limit': True, 'timeout': 30000, 'max_retries': 3}
            
            fetcher = CryptoDataFetcher(args.config)
            df = fetcher.fetch_ohlcv(args.symbol, tf, args.limit_per_tf)
            filename = fetcher.save_to_csv(df, args.symbol, tf, str(data_dir))
            print(f"Saved data: {filename}")
            
            config['exchange'] = {'name': original_exchange, 'enable_rate_limit': True, 'timeout': 30000, 'max_retries': 3}
        else:
            filename = data_dir / f"{args.symbol.replace('/', '_')}_{tf}.csv"
            if not filename.exists():
                print(f"ERROR: {filename} not found. Fetch first.")
                continue
            df = pd.read_csv(filename, index_col=0, parse_dates=True)
            print(f"Loaded data: {len(df)} candles")
        
        # Optimize long
        optimizer = LimitOptimizer(config)
        optimizer.config['timeframe'] = tf
        long_res = optimizer.optimize_timeframe(df, is_long=True)
        
        # Save long histogram CSV
        long_hist = long_res['histogram']
        long_hist.to_csv(tf_dir / f"histogram_long_{tf}.csv", index=False)
        # Save long spectrum graph
        plot_histogram(long_hist, tf, is_long=True, output_dir=tf_dir)
        plot_spectrum(long_hist, tf, is_long=True, output_dir=tf_dir)
        
        print(f"\nLONG:")
        print(f"  Optimal (arith): {long_res['optimal_pct_arith']:.2f}% | (compound): {long_res['optimal_pct_compound']:.2f}%")
        print(f"  Total gain: arith={long_res['expected_total_gain_arith']:.2%} | compound={long_res['expected_total_gain_compound']:.2%}")
        
        # Short if enabled
        if config['short_enabled']:
            short_res = optimizer.optimize_timeframe(df, is_long=False)
            short_hist = short_res['histogram']
            short_hist.to_csv(tf_dir / f"histogram_short_{tf}.csv", index=False)
            plot_histogram(short_hist, tf, is_long=False, output_dir=tf_dir)
            plot_spectrum(short_hist, tf, is_long=False, output_dir=tf_dir)
            print(f"\nSHORT:")
            print(f"  Optimal (arith): {short_res['optimal_pct_arith']:.2f}% | (compound): {short_res['optimal_pct_compound']:.2f}%")
            print(f"  Total gain: arith={short_res['expected_total_gain_arith']:.2%} | compound={short_res['expected_total_gain_compound']:.2%}")
        else:
            short_res = None
        
        # Record summary
        overall_summary.append({
            'timeframe': tf,
            'mode': 'long',
            'optimal_pct_arith': long_res['optimal_pct_arith'],
            'optimal_pct_compound': long_res['optimal_pct_compound'],
            'total_gain_arith': long_res['expected_total_gain_arith'],
            'total_gain_compound': long_res['expected_total_gain_compound'],
            'fill_rate': long_res['fill_rate'],
            'win_rate': long_res['win_rate']
        })
        if short_res:
            overall_summary.append({
                'timeframe': tf,
                'mode': 'short',
                'optimal_pct_arith': short_res['optimal_pct_arith'],
                'optimal_pct_compound': short_res['optimal_pct_compound'],
                'total_gain_arith': short_res['expected_total_gain_arith'],
                'total_gain_compound': short_res['expected_total_gain_compound'],
                'fill_rate': short_res['fill_rate'],
                'win_rate': short_res['win_rate']
            })
    
    # Save overall summary
    summary_df = pd.DataFrame(overall_summary)
    summary_csv = results_base / "tao_multi_timeframe_summary.csv"
    summary_df.to_csv(summary_csv, index=False)
    print(f"\n{'='*60}")
    print(f"✅ ALL TIMEFRAMES COMPLETE")
    print(f"Summary saved: {summary_csv}")
    print(f"Results directory: {results_base}/")
    print(f"  For each timeframe you'll find:")
    print(f"    - histogram_long_*.png (dual subplot)")
    print(f"    - spectrum_long_*.png (line chart)")
    print(f"    - histogram_short_*.png (if short enabled)")
    print(f"    - spectrum_short_*.png (if short enabled)")
    print(f"    - histogram_*_*.csv (raw data)")
    print(f"    - (also in {data_dir}/ for raw OHLCV)")

if __name__ == "__main__":
    main()
