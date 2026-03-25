"""
Main pipeline: fetch data -> optimize -> backtest -> visualize.
"""

import argparse
import yaml
import pandas as pd
from pathlib import Path
from src.data_fetcher import CryptoDataFetcher
from src.optimizer import LimitOptimizer
from src.backtester import MultiTimeframeBacktester
from src.visualizer import ResultVisualizer

def main():
    parser = argparse.ArgumentParser(description="Crypto Limit Order Optimizer")
    parser.add_argument('--symbol', default='BTC/USDT', help='Trading pair')
    parser.add_argument('--config', default='configs/default.yaml', help='Config file')
    parser.add_argument('--data_dir', default='data', help='Data directory')
    parser.add_argument('--results_dir', default='results', help='Results directory')
    parser.add_argument('--skip_fetch', action='store_true', help='Skip data fetching')
    parser.add_argument('--skip_backtest', action='store_true', help='Skip walk-forward backtest')
    args = parser.parse_args()
    
    # Load config
    with open(args.config, 'r') as f:
        config = yaml.safe_load(f)
    
    # Ensure directories exist
    Path(args.data_dir).mkdir(exist_ok=True)
    Path(args.results_dir).mkdir(exist_ok=True)
    
    # Step 1: Fetch data for all timeframes
    if not args.skip_fetch:
        print("=== Data Fetching ===")
        fetcher = CryptoDataFetcher(args.config)
        for tf in config['timeframes']:
            print(f"Fetching {args.symbol} {tf}...")
            try:
                df = fetcher.fetch_ohlcv(args.symbol, tf, config['lookback_candles'])
                filename = fetcher.save_to_csv(df, args.symbol, tf, args.data_dir)
            except Exception as e:
                print(f"Error fetching {tf}: {e}")
    
    # Step 2: Load all data
    print("\n=== Loading Data ===")
    data_by_tf = {}
    for tf in config['timeframes']:
        filepath = Path(args.data_dir) / f"{args.symbol.replace('/', '_')}_{tf}.csv"
        if filepath.exists():
            df = pd.read_csv(filepath, index_col=0, parse_dates=True)
            data_by_tf[tf] = df
            print(f"Loaded {tf}: {len(df)} candles")
        else:
            print(f"Missing data for {tf}")
    
    if not data_by_tf:
        raise RuntimeError("No data available. Fetch first or check data directory.")
    
    # Step 3: Optimize each timeframe
    print("\n=== Optimization ===")
    optimizer = LimitOptimizer(config)
    optimal_params = {}
    
    for tf, df in data_by_tf.items():
        print(f"\nOptimizing {tf}...")
        optimizer.config['timeframe'] = tf
        
        long_res = optimizer.optimize_timeframe(df, is_long=True)
        print(f"  Long: optimal (arith)={long_res['optimal_pct_arith']:.2f}%, (compound)={long_res['optimal_pct_compound']:.2f}%")
        print(f"        total gain: arith={long_res['expected_total_gain_arith']:.2%}, compound={long_res['expected_total_gain_compound']:.2%}")
        optimal_params[tf] = {'long': long_res}
        
        if config['short_enabled']:
            short_res = optimizer.optimize_timeframe(df, is_long=False)
            print(f"  Short: optimal (arith)={short_res['optimal_pct_arith']:.2f}%, (compound)={short_res['optimal_pct_compound']:.2f}%")
            print(f"        total gain: arith={short_res['expected_total_gain_arith']:.2%}, compound={short_res['expected_total_gain_compound']:.2%}")
            optimal_params[tf]['short'] = short_res
    
    # Save optimization summary
    summary_records = []
    for tf, res in optimal_params.items():
        long = res['long']
        summary_records.append({
            'timeframe': tf,
            'mode': 'long',
            'optimal_pct_arith': long['optimal_pct_arith'],
            'optimal_pct_compound': long['optimal_pct_compound'],
            'total_gain_arith': long['expected_total_gain_arith'],
            'total_gain_compound': long['expected_total_gain_compound'],
            'avg_gain': long['expected_avg_gain'],
            'fill_rate': long['fill_rate'],
            'win_rate': long['win_rate']
        })
        if 'short' in res:
            short = res['short']
            summary_records.append({
                'timeframe': tf,
                'mode': 'short',
                'optimal_pct_arith': short['optimal_pct_arith'],
                'optimal_pct_compound': short['optimal_pct_compound'],
                'total_gain_arith': short['expected_total_gain_arith'],
                'total_gain_compound': short['expected_total_gain_compound'],
                'avg_gain': short['expected_avg_gain'],
                'fill_rate': short['fill_rate'],
                'win_rate': short['win_rate']
            })
    
    summary_df = pd.DataFrame(summary_records)
    summary_csv = Path(args.results_dir) / "optimization_summary_all.csv"
    summary_df.to_csv(summary_csv, index=False)
    print(f"\nOptimization summary saved to {summary_csv}")
    
    # Step 4: Walk-forward backtest
    if not args.skip_backtest and config['walk_forward']['enabled']:
        print("\n=== Walk-Forward Backtest ===")
        backtester = MultiTimeframeBacktester(config, data_by_tf)
        wf_results = backtester.walk_forward_test()
        wf_csv = Path(args.results_dir) / "walk_forward_results.csv"
        wf_results.to_csv(wf_csv, index=False)
        print(f"Walk-forward results saved to {wf_csv}")
    
    # Step 5: Visualize
    print("\n=== Visualization ===")
    visualizer = ResultVisualizer(args.results_dir)
    
    # Plot histograms for each timeframe (use first available)
    for tf, df in data_by_tf.items():
        optimizer.config['timeframe'] = tf
        long_res = optimizer.optimize_timeframe(df, is_long=True)
        visualizer.plot_histogram(long_res['histogram'], tf, is_long=True)
        if config['short_enabled']:
            short_res = optimizer.optimize_timeframe(df, is_long=False)
            visualizer.plot_histogram(short_res['histogram'], tf, is_long=False)
    
    # Plot optimal curve
    summary_files = list(Path(args.results_dir).glob("optimization_summary_*.csv"))
    if summary_files:
        visualizer.plot_optimal_curve([str(f) for f in summary_files])
    
    # Generate HTML report
    visualizer.generate_report(str(summary_csv))
    
    print("\n✅ Pipeline completed!")

if __name__ == "__main__":
    main()
