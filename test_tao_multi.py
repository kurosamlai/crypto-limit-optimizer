#!/usr/bin/env python3
"""
Comprehensive TAO/USD test script across multiple timeframes.

Generates for each timeframe (5m, 15m, 1h, 4h, 1d):
  1. Raw histogram (frequency) - distribution of (high-open)/open
  2. Spectrum graph (line chart) - total gain vs target % (arith & compound)
  3. CSV outputs for both

Outputs organized in results_tao/ by timeframe.
"""

import argparse
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
import sys
import os
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

sys.path.append('src')
from data_fetcher import CryptoDataFetcher
from optimizer import LimitOptimizer
import yaml

def plot_raw_histogram(raw_hist_df, timeframe, is_long, output_dir):
    """Plot frequency histogram of raw price moves."""
    fig, ax = plt.subplots(figsize=(10, 5))
    bin_centers = raw_hist_df['bin_center'].values
    counts = raw_hist_df['count'].values
    
    # Determine bar width from bin spacing
    if len(bin_centers) > 1:
        diffs = np.diff(np.sort(bin_centers))
        width = np.median(diffs) * 0.8
    else:
        width = 0.1
    
    ax.bar(bin_centers, counts, width=width, alpha=0.7, color='steelblue')
    ax.set_xlabel('Price Move % (high-open)/open' if is_long else 'Price Move % (open-low)/open')
    ax.set_ylabel('Candle Count')
    ax.set_title(f'{"Long" if is_long else "Short"} Raw Distribution - {timeframe}')
    ax.grid(True, alpha=0.3)
    
    # Add basic stats
    total_candles = counts.sum()
    avg_move = (bin_centers * counts).sum() / total_candles if total_candles > 0 else 0
    ax.text(0.02, 0.95, f'Total candles: {total_candles}\nAvg move: {avg_move:.2f}%',
            transform=ax.transAxes, va='top', bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
    
    filename = output_dir / f"raw_histogram_{'long' if is_long else 'short'}_{timeframe}.png"
    plt.tight_layout()
    plt.savefig(filename, dpi=150)
    plt.close()
    logger.info(f"Saved raw histogram: {filename}")

def plot_spectrum(spectrum_df, timeframe, is_long, output_dir):
    """Line chart: total gain vs target % (arith & compound)."""
    fig, ax = plt.subplots(figsize=(12, 6))
    
    ax.plot(spectrum_df['target_pct'], spectrum_df['total_gain_arith'], marker='o', label='Arithmetic', linewidth=2, color='blue')
    ax.plot(spectrum_df['target_pct'], spectrum_df['total_gain_compound'], marker='s', label='Compound', linewidth=2, color='green')
    
    # Mark optimal points
    opt_arith = spectrum_df.loc[spectrum_df['total_gain_arith'].idxmax(), 'target_pct']
    opt_comp = spectrum_df.loc[spectrum_df['total_gain_compound'].idxmax(), 'target_pct']
    ax.axvline(opt_arith, color='blue', linestyle='--', alpha=0.5, label=f'Arith opt: {opt_arith:.2f}%')
    ax.axvline(opt_comp, color='green', linestyle='--', alpha=0.5, label=f'Compound opt: {opt_comp:.2f}%')
    
    ax.set_xlabel('Target Take-Profit %')
    ax.set_ylabel('Total Gain')
    ax.set_title(f'{"Long" if is_long else "Short"} Gain Spectrum - {timeframe}')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    filename = output_dir / f"spectrum_{'long' if is_long else 'short'}_{timeframe}.png"
    plt.tight_layout()
    plt.savefig(filename, dpi=150)
    plt.close()
    logger.info(f"Saved spectrum: {filename}")

def main():
    parser = argparse.ArgumentParser(description="Multi-timeframe TAO optimizer with raw histograms and spectrum graphs")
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
    
    overall_summary = []
    
    for tf in timeframes:
        logger.info(f"\n{'='*60}\nProcessing {args.symbol} - {tf}\n{'='*60}")
        tf_dir = results_base / tf
        tf_dir.mkdir(exist_ok=True)
        
        # Fetch data if needed
        if not args.skip_fetch:
            logger.info(f"Fetching {args.symbol} {tf} from {args.exchange}...")
            original_exchange = config.get('exchange', {}).get('name', 'binance')
            config['exchange'] = {'name': args.exchange, 'enable_rate_limit': True, 'timeout': 30000, 'max_retries': 3}
            
            fetcher = CryptoDataFetcher(args.config)
            df = fetcher.fetch_ohlcv(args.symbol, tf, args.limit_per_tf)
            filename = fetcher.save_to_csv(df, args.symbol, tf, str(data_dir))
            logger.info(f"Data saved: {filename}")
            
            config['exchange'] = {'name': original_exchange, 'enable_rate_limit': True, 'timeout': 30000, 'max_retries': 3}
        else:
            filename = data_dir / f"{args.symbol.replace('/', '_')}_{tf}.csv"
            if not filename.exists():
                logger.error(f"Data file {filename} not found. Use --skip_fetch false to fetch.")
                continue
            df = pd.read_csv(filename, index_col=0, parse_dates=True)
            logger.info(f"Loaded data: {len(df)} candles")
        
        # Optimizer
        optimizer = LimitOptimizer(config)
        optimizer.config['timeframe'] = tf
        
        # Long
        logger.info("Optimizing LONG...")
        long_res = optimizer.optimize_timeframe(df, is_long=True)
        long_spectrum = long_res['histogram']  # simulated gain spectrum
        long_raw = optimizer.compute_raw_histogram(df, is_long=True)
        
        # Save CSVs
        long_spectrum.to_csv(tf_dir / f"gain_spectrum_long_{tf}.csv", index=False)
        long_raw.to_csv(tf_dir / f"raw_histogram_long_{tf}.csv", index=False)
        
        # Plots
        plot_raw_histogram(long_raw, tf, is_long=True, output_dir=tf_dir)
        plot_spectrum(long_spectrum, tf, is_long=True, output_dir=tf_dir)
        
        logger.info(f"LONG results:")
        logger.info(f"  Optimal (arith): {long_res['optimal_pct_arith']:.2f}% | (compound): {long_res['optimal_pct_compound']:.2f}%")
        logger.info(f"  Total gain: arith={long_res['expected_total_gain_arith']:.2%} | compound={long_res['expected_total_gain_compound']:.2%}")
        logger.info(f"  Fill rate: {long_res['fill_rate']:.2%} | Win rate: {long_res['win_rate']:.2%}")
        
        # Short if enabled
        if config['short_enabled']:
            logger.info("Optimizing SHORT...")
            short_res = optimizer.optimize_timeframe(df, is_long=False)
            short_spectrum = short_res['histogram']
            short_raw = optimizer.compute_raw_histogram(df, is_long=False)
            
            short_spectrum.to_csv(tf_dir / f"gain_spectrum_short_{tf}.csv", index=False)
            short_raw.to_csv(tf_dir / f"raw_histogram_short_{tf}.csv", index=False)
            
            plot_raw_histogram(short_raw, tf, is_long=False, output_dir=tf_dir)
            plot_spectrum(short_spectrum, tf, is_long=False, output_dir=tf_dir)
            
            logger.info(f"SHORT results:")
            logger.info(f"  Optimal (arith): {short_res['optimal_pct_arith']:.2f}% | (compound): {short_res['optimal_pct_compound']:.2f}%")
            logger.info(f"  Total gain: arith={short_res['expected_total_gain_arith']:.2%} | compound={short_res['expected_total_gain_compound']:.2%}")
            logger.info(f"  Fill rate: {short_res['fill_rate']:.2%} | Win rate: {short_res['win_rate']:.2%}")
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
    logger.info(f"\n{'='*60}")
    logger.info("✅ ALL TIMEFRAMES COMPLETE")
    logger.info(f"Summary CSV: {summary_csv}")
    logger.info(f"Results directory: {results_base}/")
    logger.info("Per timeframe: raw_histogram_*.png, spectrum_*.png, and CSV files")

if __name__ == "__main__":
    main()
