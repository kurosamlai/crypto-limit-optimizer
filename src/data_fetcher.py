"""
Data fetcher for cryptocurrency OHLCV data using ccxt.
"""

import ccxt
import pandas as pd
from datetime import datetime, timedelta
import time
from typing import Optional
import yaml
import os

class CryptoDataFetcher:
    def __init__(self, config_path: str = "configs/default.yaml"):
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        exchange_name = self.config['exchange']['name']
        self.exchange = getattr(ccxt, exchange_name)({
            'enableRateLimit': self.config['exchange']['enable_rate_limit'],
            'timeout': self.config['exchange']['timeout'],
        })
    
    def fetch_ohlcv(self, symbol: str, timeframe: str, limit: int) -> pd.DataFrame:
        """Fetch OHLCV data from exchange."""
        since = self.exchange.parse8601(
            (datetime.utcnow() - timedelta(minutes=limit * self._timeframe_to_minutes(timeframe))).isoformat()
        )
        ohlcv = self.exchange.fetch_ohlcv(symbol, timeframe, since=since, limit=limit)
        
        df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        df.set_index('timestamp', inplace=True)
        
        # Add percentage change columns
        df['pct_change'] = df['close'].pct_change()
        df['high_open_pct'] = (df['high'] - df['open']) / df['open']
        df['low_open_pct'] = (df['low'] - df['open']) / df['open']
        
        return df
    
    def _timeframe_to_minutes(self, timeframe: str) -> int:
        """Convert timeframe string to minutes."""
        unit = timeframe[-1]
        value = int(timeframe[:-1])
        if unit == 'm':
            return value
        elif unit == 'h':
            return value * 60
        elif unit == 'd':
            return value * 1440
        else:
            raise ValueError(f"Unknown timeframe unit: {unit}")
    
    def save_to_csv(self, df: pd.DataFrame, symbol: str, timeframe: str, output_dir: str = "data"):
        """Save DataFrame to CSV."""
        os.makedirs(output_dir, exist_ok=True)
        filename = f"{output_dir}/{symbol.replace('/', '_')}_{timeframe}.csv"
        df.to_csv(filename)
        print(f"Saved {len(df)} candles to {filename}")
        return filename

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--symbol', default='BTC/USDT', help='Trading pair')
    parser.add_argument('--timeframe', default='5m', help='Candle timeframe')
    parser.add_argument('--limit', type=int, default=1000, help='Number of candles')
    parser.add_argument('--output', default='data', help='Output directory')
    args = parser.parse_args()
    
    fetcher = CryptoDataFetcher()
    df = fetcher.fetch_ohlcv(args.symbol, args.timeframe, args.limit)
    fetcher.save_to_csv(df, args.symbol, args.timeframe, args.output)
    print(df.tail())

if __name__ == "__main__":
    main()
