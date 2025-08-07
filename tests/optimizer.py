import pandas as pd
import os
import sys
from functools import partial
import itertools

# Add 'src' to the Python path
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.append(os.path.join(PROJECT_ROOT, 'src'))

from backtest import Backtest
from strategy import breakout_strategy # Import our new breakout strategy

if __name__ == "__main__":
    # --- Portfolio Definition ---
    asset_portfolio = [
        'BTC-INR', 'ETH-INR', 'SOL-INR', 'DOGE-INR', 'SHIB-INR'
    ]
    INTERVAL = '1h'
    
    # --- Breakout Strategy Parameter Grid ---
    param_grid = {
        'atr_period': range(10, 21, 5),          # Test ATR periods: 10, 15, 20
        'atr_multiplier': [1.5, 2.0, 2.5],       # Test ATR multipliers for breakout threshold
        'volume_multiplier': [1.5, 2.0, 2.5]     # Test volume multipliers for confirmation
    }
    keys, values = zip(*param_grid.items())
    param_combinations = [dict(zip(keys, v)) for v in itertools.product(*values)]

    print(f"--- Starting Portfolio-Wide Optimization for Breakout Strategy ---")
    print(f"Testing {len(param_combinations)} combinations on {len(asset_portfolio)} assets.")

    # --- Master Loop: Iterate through each asset in the portfolio ---
    for asset in asset_portfolio:
        print(f"\n--- Optimizing for: {asset} ---")
        
        data_path = os.path.join(PROJECT_ROOT, 'data', f'{asset}_{INTERVAL}.csv')
        if not os.path.exists(data_path):
            print(f"Data for {asset} not found. Skipping.")
            continue
        
        column_names = ['Datetime', 'Close', 'High', 'Low', 'Open', 'Volume']
        data = pd.read_csv(data_path, header=None, names=column_names, skiprows=4, index_col='Datetime', parse_dates=True)
        # Drop rows with no volume as they can skew indicators
        data = data[data['Volume'] > 0]

        best_return = -100.0
        best_params = None

        # --- Inner Loop: Optimization for the current asset ---
        for i, params in enumerate(param_combinations):
            print(f"Testing {asset} -> {i+1}/{len(param_combinations)}: {params}", end='\r')
            
            strategy = partial(breakout_strategy, **params)
            
            # Note: A breakout strategy relies heavily on SL/TP for exits.
            backtest = Backtest(data, strategy, 
                                initial_capital=1000.0, 
                                leverage=1.0, 
                                stop_loss=0.02, # Tight stop-loss for breakouts
                                take_profit=0.05) # Aim for a good risk/reward
            portfolio = backtest.run()
            
            final_value = portfolio['total'].iloc[-1]
            total_return = (final_value / backtest.initial_capital) - 1

            if total_return > best_return:
                best_return = total_return
                best_params = params

        # --- Report Results for the current asset ---
        if best_params:
            print(f"\nBest result for {asset}: {best_return:.2%}")
            print(f"Optimal parameters: {best_params}")
        else:
            print(f"\nNo profitable parameters found for {asset}.")

    print("\n--- Portfolio Optimization Finished ---")
