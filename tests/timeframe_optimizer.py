import yfinance as yf
import requests
import pandas as pd
import os
import sys
from functools import partial
import itertools
import numpy as np
import time
import warnings

warnings.simplefilter(action='ignore', category=FutureWarning)

# --- Setup ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.append(os.path.join(PROJECT_ROOT, 'src'))
from backtest import Backtest
from strategy import buy_the_dip_strategy

DATA_DIR = os.path.join(PROJECT_ROOT, 'data')

# --- Data Handling ---
def get_data(ticker, interval):
    """
    Intelligently fetches data from the best source based on the requested interval.
    Downloads the data if it doesn't exist.
    """
    is_hft = interval in ['5m', '15m', '30m']
    source = "CoinDCX" if is_hft else "YahooFinance"
    period = "7d" if is_hft else "2y" # CoinDCX has limited history, yfinance has long history
    
    filename = f"{ticker}_{period}_{interval}.csv"
    filepath = os.path.join(DATA_DIR, filename)

    if not os.path.exists(filepath):
        print(f"Data for {ticker} ({interval}) not found. Downloading from {source}...")
        if is_hft:
            pair_symbol = f"I-{ticker.replace('-', '_')}"
            url = f"https://public.coindcx.com/market_data/candles?pair={pair_symbol}&interval={interval}&limit=1000"
            response = requests.get(url)
            if response.status_code != 200 or not response.json(): return None
            df = pd.DataFrame(response.json())
            df['datetime'] = pd.to_datetime(df['time'], unit='ms')
            df = df.set_index('datetime')
            df = df[['open', 'high', 'low', 'close', 'volume']]
            df.columns = ['Open', 'High', 'Low', 'Close', 'Volume']
        else: # Yahoo Finance
            df = yf.download(ticker, period=period, interval=interval, auto_adjust=True, progress=False)
            if df.empty: return None
        df.to_csv(filepath)
        time.sleep(1)

    # Load and clean the data
    try:
        if is_hft:
            df = pd.read_csv(filepath, index_col='datetime', parse_dates=True)
        else:
            df = pd.read_csv(filepath, index_col='Datetime', parse_dates=True)
        return df[df['Volume'] > 0].copy()
    except Exception:
        return None

# --- Optimization ---
def run_optimization_for_timeframe(asset, timeframe, data):
    """Runs a full hyper-parameter optimization for a given asset and timeframe."""
    if timeframe in ['5m', '15m', '30m']:
        # High-frequency parameters
        param_grid = {'lookback_period': [12, 24, 48, 72], 'dip_percentage': np.arange(0.01, 0.04, 0.005)}
    else:
        # Low-frequency parameters
        param_grid = {'lookback_period': [24*3, 24*7, 24*14], 'dip_percentage': np.arange(0.03, 0.11, 0.01)}

    keys, values = zip(*param_grid.items())
    param_combinations = [dict(zip(keys, v)) for v in itertools.product(*values)]
    
    best_return = -100.0
    best_params = None

    for i, params in enumerate(param_combinations):
        print(f"-> Testing {asset} @ {timeframe} -> Combo {i+1}/{len(param_combinations)}", end='\r')
        strategy = partial(buy_the_dip_strategy, **params)
        backtest = Backtest(data, strategy, initial_capital=1000.0, take_profit=0.03)
        portfolio = backtest.run()
        total_return = (portfolio['total'].iloc[-1] / 1000.0) - 1
        if total_return > best_return:
            best_return = total_return
            best_params = params
            
    return {'timeframe': timeframe, 'params': best_params, 'return': best_return}

# --- Main Execution ---
if __name__ == "__main__":
    asset_portfolio = ['BTC-INR', 'ETH-INR', 'SOL-INR', 'ADA-INR', 'DOGE-INR', 'SHIB-INR']
    timeframes_to_test = ['5m', '15m', '30m', '1h', '4h']
    
    os.makedirs(DATA_DIR, exist_ok=True)
    final_report = {}

    for asset in asset_portfolio:
        print(f"\n--- Hyper-Optimizing for: {asset} ---")
        best_overall_return = -100.0
        best_overall_result = None

        for timeframe in timeframes_to_test:
            data = get_data(asset, timeframe)
            if data is None or data.empty:
                print(f"Could not get data for {asset} at {timeframe}. Skipping.")
                continue
            
            # The lookback period in the strategy is based on the number of candles.
            # So for a 1-hour lookback on 5m data, we need 12 periods.
            # For a 3-day lookback on 1h data, we need 72 periods.
            # This logic needs to be inside the optimization function.
            
            result = run_optimization_for_timeframe(asset, timeframe, data)
            
            if result['return'] > best_overall_return:
                best_overall_return = result['return']
                best_overall_result = result
        
        final_report[asset] = best_overall_result
        if best_overall_result:
            print(f"\n==> Best Timeframe for {asset}: {best_overall_result['timeframe']} | Return: {best_overall_result['return']:.2%} | Params: {best_overall_result['params']}" + " "*10)
        else:
            print(f"\n==> Could not find a profitable strategy for {asset} on any timeframe.")

    print("\n\n--- FINAL TIMEFRAME & STRATEGY OPTIMIZATION REPORT ---")
    for asset, result in final_report.items():
        if result:
            print(f"{asset}: Best timeframe is {result['timeframe']} with params {result['params']} -> Return = {result['return']:.2%}")
        else:
            print(f"{asset}: No profitable configuration found.")
    print("-------------------------------------------------------")
