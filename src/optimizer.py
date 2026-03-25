"""
Core optimizer: compute histograms and find optimal take-profit/stop-loss percentages.
"""

import pandas as pd
import numpy as np
from typing import List, Tuple, Dict
from tqdm import tqdm

class LimitOptimizer:
    def __init__(self, config: Dict):
        self.config = config
        self.gain_percentages = config['gain_percentages']
        self.fallback_at_close = config['fallback_at_close']
        self.fee_rate = config['fee_rate']
        self.slippage = config['slippage']
    
    def compute_gain_histogram(self, df: pd.DataFrame, is_long: bool = True) -> pd.DataFrame:
        """
        For each target percentage, simulate limit orders across all candles.
        Returns a DataFrame with total gain for each percentage.
        """
        results = []
        
        if is_long:
            price_move_series = df['high_open_pct']  # potential upside
        else:
            price_move_series = df['low_open_pct']   # potential downside (negative)
        
        for target_pct in tqdm(self.gain_percentages, desc="Optimizing percentages"):
            total_gain = 0.0
            fills = 0
            for idx, (open_price, move_pct) in enumerate(zip(df['open'], price_move_series)):
                # Determine if limit order would fill during the candle
                if is_long:
                    threshold = target_pct / 100.0
                    fill_condition = move_pct >= threshold
                else:
                    threshold = -target_pct / 100.0
                    fill_condition = move_pct <= threshold
                
                if fill_condition:
                    # Filled at open + target% (with slippage)
                    fill_price = open_price * (1 + threshold) * (1 + self.slippage)
                    # For long: sell at fill price; for short: buy back at fill price
                    gain = (fill_price - open_price) / open_price if is_long else (open_price - fill_price) / open_price
                    fills += 1
                else:
                    # Fallback: use close price
                    close_price = df.iloc[idx]['close']
                    gain = (close_price - open_price) / open_price if is_long else (open_price - close_price) / open_price
                
                # Subtract fees (entry + exit)
                gain -= 2 * self.fee_rate
                total_gain += gain
            
            # Compute metrics
            win_rate = fills / len(df) if is_long else (len(df) - fills) / len(df)
            avg_gain = total_gain / len(df)
            
            results.append({
                'target_pct': target_pct,
                'total_gain': total_gain,
                'avg_gain_per_trade': avg_gain,
                'fills': fills,
                'fill_rate': fills / len(df),
                'win_rate': win_rate if is_long else 1 - win_rate,
                'num_candles': len(df)
            })
        
        return pd.DataFrame(results)
    
    def find_optimal_percentage(self, histogram_df: pd.DataFrame, metric: str = 'total_gain') -> float:
        """Return the target percentage that maximizes the given metric."""
        if metric == 'sharpe_ratio':
            # Approximation: assume zero risk-free rate, use sqrt(n) * mean / std
            # For simplicity, we'll use avg_gain / (std of gains) - need per-trade array
            raise NotImplementedError("Sharpe requires storing per-trade gains")
        idx = histogram_df[metric].idxmax()
        return histogram_df.loc[idx, 'target_pct']
    
    def optimize_timeframe(self, df: pd.DataFrame, is_long: bool = True) -> Dict:
        """Run optimization for a single timeframe DataFrame."""
        histogram = self.compute_gain_histogram(df, is_long)
        optimal_pct = self.find_optimal_percentage(histogram)
        
        best_row = histogram[histogram['target_pct'] == optimal_pct].iloc[0]
        
        return {
            'timeframe': self.config.get('timeframe', 'unknown'),
            'is_long': is_long,
            'optimal_pct': optimal_pct,
            'expected_total_gain': best_row['total_gain'],
            'expected_avg_gain': best_row['avg_gain_per_trade'],
            'fill_rate': best_row['fill_rate'],
            'win_rate': best_row['win_rate'],
            'histogram': histogram
        }

def main():
    import argparse
    import yaml
    
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True, help='Input CSV file with OHLCV data')
    parser.add_argument('--config', default='configs/default.yaml', help='Config file')
    parser.add_argument('--output', default='results', help='Output directory')
    parser.add_argument('--timeframe', default='5m', help='Timeframe label')
    args = parser.parse_args()
    
    # Load config
    with open(args.config, 'r') as f:
        config = yaml.safe_load(f)
    config['timeframe'] = args.timeframe
    
    # Load data
    df = pd.read_csv(args.input, index_col=0, parse_dates=True)
    
    optimizer = LimitOptimizer(config)
    
    # Long optimization
    long_result = optimizer.optimize_timeframe(df, is_long=True)
    print(f"Long optimal % for {args.timeframe}: {long_result['optimal_pct']:.2f}%")
    print(f"  Expected total gain: {long_result['expected_total_gain']:.2%}")
    print(f"  Fill rate: {long_result['fill_rate']:.2%}")
    
    # Short optimization (if enabled)
    if config['short_enabled']:
        short_result = optimizer.optimize_timeframe(df, is_long=False)
        print(f"Short optimal % for {args.timeframe}: {short_result['optimal_pct']:.2f}%")
        print(f"  Expected total gain: {short_result['expected_total_gain']:.2%}")
        print(f"  Fill rate: {short_result['fill_rate']:.2%}")
    
    # Save histogram
    import os
    os.makedirs(args.output, exist_ok=True)
    long_hist = long_result.pop('histogram')
    long_hist.to_csv(f"{args.output}/histogram_long_{args.timeframe}.csv", index=False)
    
    if config['short_enabled']:
        short_hist = short_result.pop('histogram')
        short_hist.to_csv(f"{args.output}/histogram_short_{args.timeframe}.csv", index=False)
    
    # Save summary metrics
    summary = pd.DataFrame([long_result])
    if config['short_enabled']:
        summary = pd.concat([summary, pd.DataFrame([short_result])], ignore_index=True)
    summary.to_csv(f"{args.output}/optimization_summary_{args.timeframe}.csv", index=False)

if __name__ == "__main__":
    main()
