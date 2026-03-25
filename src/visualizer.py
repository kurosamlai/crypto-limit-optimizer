"""
Visualization module for optimization results.
"""

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import os

class ResultVisualizer:
    def __init__(self, results_dir: str = "results"):
        self.results_dir = Path(results_dir)
        self.results_dir.mkdir(exist_ok=True)
    
    def plot_histogram(self, histogram_df: pd.DataFrame, timeframe: str, is_long: bool = True):
        """Plot both arithmetic and compound gain histograms."""
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
        
        # Dynamic bar width based on bin spacing
        bin_centers = histogram_df['target_pct'].values
        if len(bin_centers) > 1:
            # Estimate width from median difference between consecutive bins
            diffs = np.diff(np.sort(bin_centers))
            width = np.median(diffs) * 0.8  # 80% of median spacing
        else:
            width = 0.1
        
        # Arithmetic sum
        ax1.bar(histogram_df['target_pct'], histogram_df['total_gain_arith'], width=width, alpha=0.7, color='blue')
        ax1.set_ylabel('Total Gain (Arithmetic Sum)')
        ax1.set_title(f'{"Long" if is_long else "Short"} Optimization - {timeframe}')
        ax1.grid(True, alpha=0.3)
        optimal_arith = histogram_df.loc[histogram_df['total_gain_arith'].idxmax(), 'target_pct']
        ax1.axvline(optimal_arith, color='blue', linestyle='--', label=f'Optimal arith: {optimal_arith:.2f}%')
        ax1.legend()
        
        # Compound growth
        ax2.bar(histogram_df['target_pct'], histogram_df['total_gain_compound'], width=width, alpha=0.7, color='green')
        ax2.set_xlabel('Target Take-Profit %')
        ax2.set_ylabel('Total Gain (Compound)')
        ax2.grid(True, alpha=0.3)
        optimal_compound = histogram_df.loc[histogram_df['total_gain_compound'].idxmax(), 'target_pct']
        ax2.axvline(optimal_compound, color='green', linestyle='--', label=f'Optimal compound: {optimal_compound:.2f}%')
        ax2.legend()
        
        filename = self.results_dir / f"histogram_both_{'long' if is_long else 'short'}_{timeframe}.png"
        plt.tight_layout()
        plt.savefig(filename, dpi=150)
        plt.close()
        print(f"Saved histogram to {filename}")
    
    def plot_optimal_curve(self, summary_files: List[str]):
        """Plot optimal percentage across timeframes for both arithmetic and compound."""
        records = []
        for filepath in summary_files:
            df = pd.read_csv(filepath)
            df['timeframe'] = os.path.basename(filepath).split('_')[-1].replace('.csv', '')
            records.append(df)
        
        summary = pd.concat(records, ignore_index=True)
        
        fig, ax = plt.subplots(figsize=(12, 6))
        long_data = summary[summary['mode'] == 'long']
        
        # Plot arithmetic optimal
        ax.plot(long_data['timeframe'], long_data['optimal_pct_arith'], marker='o', label='Long (Arith)', linewidth=2, color='blue')
        # Plot compound optimal
        ax.plot(long_data['timeframe'], long_data['optimal_pct_compound'], marker='s', label='Long (Compound)', linewidth=2, color='green')
        
        if 'short' in summary['mode'].values:
            short_data = summary[summary['mode'] == 'short']
            ax.plot(short_data['timeframe'], short_data['optimal_pct_arith'], marker='o', label='Short (Arith)', linewidth=2, color='red', linestyle='--')
            ax.plot(short_data['timeframe'], short_data['optimal_pct_compound'], marker='s', label='Short (Compound)', linewidth=2, color='orange', linestyle='--')
        
        ax.set_xlabel('Timeframe')
        ax.set_ylabel('Optimal Take-Profit %')
        ax.set_title('Optimal Percentage by Timeframe (Arithmetic vs Compound)')
        ax.legend()
        ax.grid(True, alpha=0.3)
        plt.xticks(rotation=45)
        
        filename = self.results_dir / "optimal_percentages_by_timeframe.png"
        plt.tight_layout()
        plt.savefig(filename, dpi=150)
        plt.close()
        print(f"Saved optimal curve to {filename}")
    
    def plot_equity_curve(self, backtest_results: pd.DataFrame):
        """Plot equity curve from walk-forward backtest."""
        if 'period_start' not in backtest_results.columns:
            print("No backtest results to plot")
            return
        
        fig, ax = plt.subplots(figsize=(12, 6))
        for mode in backtest_results['mode'].unique():
            subset = backtest_results[backtest_results['mode'] == mode].sort_values('period_start')
            ax.plot(subset['period_start'], subset['final_capital'].cumprod(), label=mode, marker='o')
        
        ax.set_xlabel('Time')
        ax.set_ylabel('Equity (normalized)')
        ax.set_title('Walk-Forward Equity Curve')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        filename = self.results_dir / "equity_curve.png"
        plt.tight_layout()
        plt.savefig(filename, dpi=150)
        plt.close()
        print(f"Saved equity curve to {filename}")
    
    def generate_report(self, summary_csv: str, output_html: str = "results/report.html"):
        """Generate an HTML report with key metrics."""
        summary = pd.read_csv(summary_csv)
        
        html = """
        <html>
        <head>
            <title>Crypto Limit Optimizer Report</title>
            <style>body { font-family: Arial; margin: 40px; } table { border-collapse: collapse; width: 100%; } th, td { border: 1px solid #ddd; padding: 8px; text-align: left; } th { background-color: #4CAF50; color: white; }</style>
        </head>
        <body>
            <h1>Crypto Limit Order Optimization Report</h1>
        """
        html += summary.to_html(index=False)
        html += """
            <h2>Plots</h2>
            <img src="optimal_percentages_by_timeframe.png" width="800"><br><br>
            <!-- Add more images as needed -->
        </body>
        </html>
        """
        
        with open(output_html, 'w') as f:
            f.write(html)
        print(f"Generated HTML report: {output_html}")

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--results', default='results', help='Results directory')
    parser.add_argument('--action', choices=['histogram', 'curve', 'report'], required=True)
    parser.add_argument('--input', help='Input CSV file (for histogram)')
    parser.add_argument('--timeframe', help='Timeframe label (for histogram)')
    parser.add_argument('--is_long', type=bool, default=True, help='Long or short (for histogram)')
    args = parser.parse_args()
    
    viz = ResultVisualizer(args.results)
    
    if args.action == 'histogram':
        if not args.input:
            raise ValueError("--input required for histogram")
        df = pd.read_csv(args.input)
        viz.plot_histogram(df, args.timeframe or 'unknown', args.is_long)
    
    elif args.action == 'curve':
        import glob
        summary_files = glob.glob(f"{args.results}/optimization_summary_*.csv")
        viz.plot_optimal_curve([str(f) for f in summary_files])
    
    elif args.action == 'report':
        viz.generate_report(f"{args.results}/combined_summary.csv")

if __name__ == "__main__":
    main()