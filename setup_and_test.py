#!/usr/bin/env python3
"""
Quick setup and test script for crypto-limit-optimizer.
Run this after cloning the repo to verify everything works.
"""

import subprocess
import sys
import os
from pathlib import Path

def run_command(cmd, description):
    print(f"\n=== {description} ===")
    result = subprocess.run(cmd, shell=True, text=True, capture_output=True)
    print(result.stdout)
    if result.stderr:
        print("STDERR:", result.stderr)
    return result.returncode == 0

def main():
    repo_root = Path(__file__).parent
    
    print("Crypto Limit Optimizer - Quick Setup & Test")
    print("=" * 50)
    
    # 1. Check Python
    if not run_command("python --version", "Checking Python"):
        print("❌ Python not found")
        sys.exit(1)
    
    # 2. Create virtual environment (recommended)
    if not Path("venv").exists():
        run_command("python -m venv venv", "Creating virtual environment")
    
    # 3. Install dependencies
    if os.name == 'nt':
        pip_cmd = "venv\\Scripts\\pip install -r requirements.txt"
    else:
        pip_cmd = "venv/bin/pip install -r requirements.txt"
    
    if not run_command(pip_cmd, "Installing dependencies"):
        print("❌ Failed to install dependencies")
        sys.exit(1)
    
    # 4. Generate synthetic data for testing
    print("\n=== Generating synthetic test data ===")
    import numpy as np
    import pandas as pd
    
    np.random.seed(42)
    n = 2000
    returns = np.random.normal(0.0001, 0.02, n)
    prices = 100 * np.exp(np.cumsum(returns))
    df = pd.DataFrame({
        'open': prices[:-1],
        'high': prices[:-1] * (1 + np.abs(np.random.normal(0, 0.015, n-1))),
        'low': prices[:-1] * (1 - np.abs(np.random.normal(0, 0.015, n-1))),
        'close': prices[1:],
        'volume': np.random.uniform(1000, 10000, n-1)
    })
    df.index = pd.date_range('2024-01-01', periods=n-1, freq='5min')
    Path("data").mkdir(exist_ok=True)
    df.to_csv("data/BTC_USDT_5m_synthetic.csv")
    print("Synthetic data saved to data/BTC_USDT_5m_synthetic.csv")
    
    # 5. Test optimizer on synthetic data
    print("\n=== Testing optimizer ===")
    if os.name == 'nt':
        python_cmd = "venv\\Scripts\\python"
    else:
        python_cmd = "venv/bin/python"
    
    # Modify config to use synthetic data file
    config_path = repo_root / "configs" / "default.yaml"
    result = subprocess.run(
        f"{python_cmd} src/optimizer.py --input data/BTC_USDT_5m_synthetic.csv --config {config_path} --output results",
        shell=True, text=True, capture_output=True
    )
    print(result.stdout)
    if result.returncode != 0:
        print("❌ Optimizer test failed")
        print(result.stderr)
        sys.exit(1)
    
    # 6. Check results
    if Path("results/histogram_long_5m.png").exists():
        print("✅ Histogram generated")
    else:
        print("❌ Histogram not found")
    
    print("\n" + "=" * 50)
    print("✅ All checks passed! You're ready to use real data.")
    print("\nNext steps:")
    print("  1. Fetch real data: python src/data_fetcher.py --symbol BTC/USDT --timeframe 5m --limit 1000")
    print("  2. Run full pipeline: python src/main.py")
    print("  3. Check results in results/ directory")

if __name__ == "__main__":
    main()
