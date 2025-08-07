import pandas as pd
import os
import sys
from functools import partial
import itertools
import numpy as np
import warnings

# Suppress FutureWarning from pandas
warnings.simplefilter(action='ignore', category=FutureWarning)

# Add 'src' to the Python path
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.append(os.path.join(PROJECT_ROOT, 'src'))

from backtest import Backtest
from strategy import buy_the_dip_strategy

if __name__ == "__main__":
    asset_portfolio = ['BTC-INR', 'ETH-INR', 'SOL-INR', 'ADA-INR', 'DOGE-INR', 'SHIB-INR']
    INTERVAL = '5m'
    
    # --- High-Frequency Parameter Grid ---
    # We test short lookback periods (in 5-min candles) and small dip percentages.
    param_grid = {
        'lookback_period': [12, 24, 36, 48, 60, 72], # 1 hour to 6 hours
        'dip_percentage': np.arange(0.01, 0.05, 0.005) # 1% to 4.5%
    }
    keys, values = zip(*param_grid.items())
    param_combinations = [dict(zip(keys, v)) for v in itertools.product(*values)]

    print(f"--- Starting 5-Minute 'Buy the Dip' HFT Optimization ---")
    
    final_results = {}

    for asset in asset_portfolio:
        print(f"\n--- Optimizing for: {asset} ({INTERVAL}) ---")
        
        data_path = os.path.join(PROJECT_ROOT, 'data', f'{asset}_{INTERVAL}.csv')
        if not os.path.exists(data_path):
            print(f"Data not found. Skipping.")
            continue
        
        try:
            data = pd.read_csv(data_path, index_col='datetime', parse_dates=True)
        except Exception as e:
            print(f"Could not parse data: {e}. Skipping.")
            continue

        data = data[data['Volume'] > 0].copy()
        if data.empty:
            print(f"No valid data. Skipping.")
            continue

        best_return = -100.0
        best_params = None

        for i, params in enumerate(param_combinations):
            print(f"Testing {asset} -> Combo {i+1}/{len(param_combinations)}: {params}", end='\r')
            
            strategy = partial(buy_the_dip_strategy, **params)
            
            backtest = Backtest(data, strategy, 
                                initial_capital=1000.0,
                                take_profit=0.03) # 3% take-profit remains constant
            
            portfolio = backtest.run()
            
            final_value = portfolio['total'].iloc[-1]
            total_return = (final_value / backtest.initial_capital) - 1

            if total_return > best_return:
                best_return = total_return
                best_params = params

        final_results[asset] = {'params': best_params, 'return': best_return}
        print(f"Optimal parameters for {asset}: {best_params} -> Return: {best_return:.2%}" + " "*40)

    print("\n\n--- Final HFT 'Buy the Dip' Optimization Report ---")
    total_initial_capital = 0
    total_final_value = 0
    for asset, result in final_results.items():
        initial = 1000.0
        final = initial * (1 + result['return'])
        total_initial_capital += initial
        total_final_value += final
        print(f"{asset}: {result['params']} -> Return = {result['return']:.2%}")

    overall_return = (total_final_value / total_initial_capital) - 1 if total_initial_capital != 0 else 0
    print("\n--- Projected 5-Minute Portfolio Performance ---")
    print(f"Total Initial Capital: ₹{total_initial_capital:,.2f}")
    print(f"Total Final Value: ₹{total_final_value:,.2f}")
    print(f"PROJECTED OVERALL PORTFOLIO RETURN: {overall_return:.2%}")
    print("---------------------------------------------")
