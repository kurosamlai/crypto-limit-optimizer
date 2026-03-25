"""
Backtester: simulate trading strategy with optimized percentages across multiple timeframes.
"""

import pandas as pd
import numpy as np
from typing import List, Dict
from src.optimizer import LimitOptimizer

class MultiTimeframeBacktester:
    def __init__(self, config: Dict, data_by_timeframe: Dict[str, pd.DataFrame]):
        self.config = config
        self.data_by_timeframe = data_by_timeframe
        self.optimizer = LimitOptimizer(config)
        self.optimal_params = {}
    
    def optimize_all_timeframes(self) -> Dict:
        """Compute optimal percentages for each timeframe."""
        for tf, df in self.data_by_timeframe.items():
            self.optimizer.config['timeframe'] = tf
            long_res = self.optimizer.optimize_timeframe(df, is_long=True)
            self.optimal_params[tf] = {
                'long_pct': long_res['optimal_pct'],
                'short_pct': None
            }
            if self.config['short_enabled']:
                short_res = self.optimizer.optimize_timeframe(df, is_long=False)
                self.optimal_params[tf]['short_pct'] = short_res['optimal_pct']
        return self.optimal_params
    
    def walk_forward_test(self, initial_capital: float = 10000.0) -> pd.DataFrame:
        """
        Perform walk-forward optimization and testing.
        Split each timeframe's data into training/validation segments.
        """
        results = []
        
        for tf, df in self.data_by_timeframe.items():
            train_ratio = self.config['walk_forward']['train_ratio']
            step = self.config['walk_forward']['step_size']
            
            # Rolling walk-forward
            for start in range(0, len(df) - step, step):
                train_end = start + int(len(df) * train_ratio)
                if train_end >= len(df):
                    break
                
                train_df = df.iloc[start:train_end]
                test_df = df.iloc[train_end:train_end + step]
                
                # Optimize on training set
                self.optimizer.config['timeframe'] = tf
                long_opt = self.optimizer.optimize_timeframe(train_df, is_long=True)
                long_pct = long_opt['optimal_pct']
                
                # Test on test set
                test_metrics = self._simulate_period(test_df, long_pct, is_long=True)
                test_metrics.update({
                    'timeframe': tf,
                    'period_start': test_df.index[0],
                    'period_end': test_df.index[-1],
                    'optimal_pct': long_pct,
                    'mode': 'long'
                })
                results.append(test_metrics)
        
        return pd.DataFrame(results)
    
    def _simulate_period(self, df: pd.DataFrame, target_pct: float, is_long: bool) -> Dict:
        """Simulate trading for a single period with fixed target %."""
        total_gain = 0.0
        trades = []
        capital = 1.0  # normalized
        
        for idx, row in df.iterrows():
            open_price = row['open']
            high = row['high']
            low = row['low']
            close = row['close']
            threshold = target_pct / 100.0
            
            if is_long:
                threshold_price = open_price * (1 + threshold)
                if high >= threshold_price:
                    # Limit filled during candle
                    fill_price = threshold_price * (1 + self.optimizer.slippage)
                    gain = (fill_price - open_price) / open_price
                else:
                    # Fallback at close
                    gain = (close - open_price) / open_price
            else:
                threshold_price = open_price * (1 - threshold)
                if low <= threshold_price:
                    fill_price = threshold_price * (1 - self.optimizer.slippage)
                    gain = (open_price - fill_price) / open_price
                else:
                    gain = (open_price - close) / open_price
            
            gain -= 2 * self.optimizer.fee_rate
            capital *= (1 + gain)
            trades.append(gain)
        
        trades = np.array(trades)
        return {
            'final_capital': capital,
            'total_return': capital - 1.0,
            'avg_gain_per_trade': trades.mean(),
            'win_rate': (trades > 0).mean(),
            'sharpe_ratio': trades.mean() / trades.std() if trades.std() > 0 else 0,
            'max_drawdown': self._max_drawdown(trades),
            'num_trades': len(trades)
        }
    
    def _max_drawdown(self, returns: np.ndarray) -> float:
        """Calculate maximum drawdown from a series of returns."""
        cumulative = np.cumprod(1 + returns)
        running_max = np.maximum.accumulate(cumulative)
        drawdown = (cumulative - running_max) / running_max
        return drawdown.min()

def main():
    import argparse
    import yaml
    import glob
    
    parser = argparse.ArgumentParser()
    parser.add_argument('--data_dir', default='data', help='Directory with OHLCV CSV files')
    parser.add_argument('--config', default='configs/default.yaml', help='Config file')
    parser.add_argument('--output', default='results', help='Output directory')
    args = parser.parse_args()
    
    with open(args.config, 'r') as f:
        config = yaml.safe_load(f)
    
    # Load all CSVs in data_dir
    data_by_tf = {}
    for filepath in glob.glob(f"{args.data_dir}/*.csv"):
        filename = os.path.basename(filepath)
        # Extract timeframe from filename pattern: SYMBOL_TIMEFRAME.csv
        parts = filename.split('_')
        if len(parts) >= 2:
            tf = parts[-1].replace('.csv', '')
            df = pd.read_csv(filepath, index_col=0, parse_dates=True)
            data_by_tf[tf] = df
    
    backtester = MultiTimeframeBacktester(config, data_by_tf)
    
    # Optimize all timeframes
    optimal_params = backtester.optimize_all_timeframes()
    print("Optimal percentages by timeframe:")
    for tf, params in optimal_params.items():
        print(f"  {tf}: long={params['long_pct']:.2f}% short={params['short_pct'] or 'N/A'}")
    
    # Walk-forward test
    if config['walk_forward']['enabled']:
        wf_results = backtester.walk_forward_test()
        wf_results.to_csv(f"{args.output}/walk_forward_results.csv", index=False)
        print(f"Walk-forward test completed. Results saved to {args.output}/walk_forward_results.csv")
    
if __name__ == "__main__":
    import os
    main()
