"""
Core optimizer: compute histograms and find optimal take-profit/stop-loss percentages.
"""

import pandas as pd
import numpy as np
from typing import List, Tuple, Dict
from tqdm import tqdm
import logging

logger = logging.getLogger(__name__)

class LimitOptimizer:
    def __init__(self, config: Dict):
        self.config = config
        self.gain_percentages = config['gain_percentages']
        self.fallback_at_close = config['fallback_at_close']
        self.fee_rate = config['fee_rate']
        self.slippage = config['slippage']
    
    def _compute_dynamic_bins(self, price_move_series: pd.Series) -> List[float]:
        """Compute optimal histogram bin edges using Freedman-Diaconis rule."""
        import numpy as np
        data = price_move_series.dropna() * 100  # convert to percentage
        if len(data) < 2:
            return self.config.get('gain_percentages', [0.1, 0.5, 1, 2, 3, 5])
        
        # Freedman-Diaconis: bin_width = 2 * IQR * n^(-1/3)
        q25 = np.percentile(data, 25)
        q75 = np.percentile(data, 75)
        iqr = q75 - q25
        n = len(data)
        
        if iqr == 0:
            # Fallback to Scott's rule or simple heuristic
            bin_width = 3.5 * np.std(data) / (n ** (1/3))
        else:
            bin_width = 2 * iqr / (n ** (1/3))
        
        if bin_width <= 0:
            bin_width = 0.1  # default 0.1% if calculation fails
        
        # Create bins from min to max, with some padding
        data_min = data.min()
        data_max = data.max()
        # Round to nice numbers
        start = np.floor(data_min / bin_width) * bin_width
        end = np.ceil(data_max / bin_width) * bin_width
        
        num_bins = int(np.ceil((end - start) / bin_width))
        # Ensure we have at least 10 bins, at most 100
        num_bins = max(10, min(100, num_bins))
        
        bin_edges = np.linspace(start, end, num_bins + 1)
        # Use bin centers as target percentages (convert back to float)
        target_percentages = ((bin_edges[:-1] + bin_edges[1:]) / 2).tolist()
        
        # Round to 2 decimal places for readability
        target_percentages = [round(p, 2) for p in target_percentages]
        
        return sorted(set(target_percentages))  # remove duplicates
    
    def compute_gain_histogram(self, df: pd.DataFrame, is_long: bool = True) -> pd.DataFrame:
        """
        For each target percentage, simulate limit orders across all candles.
        Uses dynamic bin selection if gain_percentages is not provided in config.
        Returns a DataFrame with both arithmetic sum and compound total gain.
        """
        if is_long:
            price_move_series = df['high_open_pct']
        else:
            price_move_series = df['low_open_pct']
        
        # Determine target percentages dynamically if not specified
        if 'gain_percentages' in self.config and self.config['gain_percentages']:
            target_percentages = self.config['gain_percentages']
        else:
            target_percentages = self._compute_dynamic_bins(price_move_series)
        
        results = []
        
        for target_pct in tqdm(target_percentages, desc="Optimizing percentages"):
            total_gain_arith = 0.0
            compound_factor = 1.0
            fills = 0
            per_trade_gains = []  # for potential Sharpe later
            
            for idx, (open_price, move_pct) in enumerate(zip(df['open'], price_move_series)):
                if is_long:
                    threshold = target_pct / 100.0
                    fill_condition = move_pct >= threshold
                else:
                    threshold = -target_pct / 100.0
                    fill_condition = move_pct <= threshold
                
                if fill_condition:
                    fill_price = open_price * (1 + threshold) * (1 + self.slippage)
                    gain = (fill_price - open_price) / open_price if is_long else (open_price - fill_price) / open_price
                    fills += 1
                else:
                    close_price = df.iloc[idx]['close']
                    gain = (close_price - open_price) / open_price if is_long else (open_price - close_price) / open_price
                
                gain -= 2 * self.fee_rate
                total_gain_arith += gain
                compound_factor *= (1 + gain)
                per_trade_gains.append(gain)
            
            total_gain_compound = compound_factor - 1.0
            win_rate = fills / len(df) if is_long else (len(df) - fills) / len(df)
            avg_gain_arith = total_gain_arith / len(df)
            
            results.append({
                'target_pct': target_pct,
                'total_gain_arith': total_gain_arith,
                'total_gain_compound': total_gain_compound,
                'avg_gain_per_trade': avg_gain_arith,
                'fills': fills,
                'fill_rate': fills / len(df),
                'win_rate': win_rate if is_long else 1 - win_rate,
                'num_candles': len(df)
            })
        
        return pd.DataFrame(results)
    
    def find_optimal_percentage(self, histogram_df: pd.DataFrame, metric: str = 'total_gain_arith') -> float:
        """Return the target percentage that maximizes the given metric.
        metric can be 'total_gain_arith' or 'total_gain_compound' or 'sharpe_ratio' (not implemented)"""
        if metric == 'sharpe_ratio':
            raise NotImplementedError("Sharpe requires storing per-trade gains")
        idx = histogram_df[metric].idxmax()
        return histogram_df.loc[idx, 'target_pct']
    
    def _compute_bin_edges(self, data_percent: np.ndarray) -> np.ndarray:
        """Compute histogram bin edges using Freedman-Diaconis rule."""
        n = len(data_percent)
        if n < 2:
            # Not enough data; return simple default
            return np.array([data_percent.min(), data_percent.max() + 0.1]) if n > 0 else np.array([0, 1])
        
        q25 = np.percentile(data_percent, 25)
        q75 = np.percentile(data_percent, 75)
        iqr = q75 - q25
        if iqr == 0:
            bin_width = 3.5 * np.std(data_percent) / (n ** (1/3))
        else:
            bin_width = 2 * iqr / (n ** (1/3))
        if bin_width <= 0:
            bin_width = 0.1  # fallback
        
        data_min = data_percent.min()
        data_max = data_percent.max()
        start = np.floor(data_min / bin_width) * bin_width
        end = np.ceil(data_max / bin_width) * bin_width
        num_bins = max(10, min(100, int(np.ceil((end - start) / bin_width))))
        return np.linspace(start, end, num_bins + 1)
    
    def compute_raw_histogram(self, df: pd.DataFrame, is_long: bool = True) -> pd.DataFrame:
        """
        Compute frequency histogram of raw price moves (high-open)/open.
        Returns DataFrame with columns: bin_center, count, density.
        """
        if is_long:
            moves = df['high_open_pct'].values * 100  # convert to percent
        else:
            moves = df['low_open_pct'].values * 100
        
        edges = self._compute_bin_edges(moves)
        counts, _ = np.histogram(moves, bins=edges)
        bin_centers = (edges[:-1] + edges[1:]) / 2
        density = counts / counts.sum() if counts.sum() > 0 else counts
        
        result = pd.DataFrame({
            'bin_center': bin_centers,
            'count': counts,
            'density': density
        })
        logger.debug(f"Raw histogram computed: {len(result)} bins, range [{moves.min():.2f}%, {moves.max():.2f}%]")
        return result
    
    def optimize_timeframe(self, df: pd.DataFrame, is_long: bool = True) -> Dict:
        """Run optimization for a single timeframe DataFrame."""
        histogram = self.compute_gain_histogram(df, is_long)
        
        # Find optimal for both arithmetic and compound
        optimal_arith = self.find_optimal_percentage(histogram, 'total_gain_arith')
        optimal_compound = self.find_optimal_percentage(histogram, 'total_gain_compound')
        
        best_arith = histogram[histogram['target_pct'] == optimal_arith].iloc[0]
        best_compound = histogram[histogram['target_pct'] == optimal_compound].iloc[0]
        
        return {
            'timeframe': self.config.get('timeframe', 'unknown'),
            'is_long': is_long,
            'optimal_pct_arith': optimal_arith,
            'optimal_pct_compound': optimal_compound,
            'expected_total_gain_arith': best_arith['total_gain_arith'],
            'expected_total_gain_compound': best_compound['total_gain_compound'],
            'expected_avg_gain': best_arith['avg_gain_per_trade'],
            'fill_rate': best_arith['fill_rate'],
            'win_rate': best_arith['win_rate'],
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
