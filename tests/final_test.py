import pandas as pd
import os
import sys
from functools import partial

# Add 'src' to the Python path
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.append(os.path.join(PROJECT_ROOT, 'src'))

from backtest import Backtest
from strategy import breakout_strategy

if __name__ == "__main__":
    # --- The Winning Asset ---
    ASSET = 'SHIB-INR'
    INTERVAL = '1h'
    
    data_path = os.path.join(PROJECT_ROOT, 'data', f'{ASSET}_{INTERVAL}.csv')
    if not os.path.exists(data_path):
        print(f"Data for {ASSET} not found. Please run the data downloader.")
        sys.exit()

    column_names = ['Datetime', 'Close', 'High', 'Low', 'Open', 'Volume']
    data = pd.read_csv(data_path, header=None, names=column_names, skiprows=4, index_col='Datetime', parse_dates=True)
    data = data[data['Volume'] > 0]

    # --- The Winning Parameters ---
    optimised_params = {
        'atr_period': 15,
        'atr_multiplier': 2.5,
        'volume_multiplier': 1.5
    }
    strategy = partial(breakout_strategy, **optimised_params)

    # --- Final Test with 2x Leverage ---
    backtest = Backtest(data, strategy, 
                        initial_capital=1000.0, 
                        leverage=2.0,       # Re-introducing leverage
                        stop_loss=0.02,     
                        take_profit=0.05)

    portfolio = backtest.run()

    # --- Final Report ---
    final_value = portfolio['total'].iloc[-1]
    returns = (final_value / backtest.initial_capital) - 1
    
    portfolio['daily_return'] = portfolio['total'].pct_change(24)
    avg_daily_profit = portfolio['daily_return'].mean()

    print(f"--- Final Test: Profitable Breakout Strategy ---")
    print(f"Asset: {ASSET}")
    print(f"Parameters: {optimised_params}")
    print(f"Leverage: {backtest.leverage}x")
    print(f"Initial Portfolio Value: ₹{backtest.initial_capital:,.2f}")
    print(f"Final Portfolio Value: ₹{final_value:,.2f}")
    print(f"Total Return over ~60 days: {returns:.2%}")
    print(f"Average Daily Profit: {avg_daily_profit:.4%}")

    backtest.plot(portfolio, filename=f"{ASSET}_final_results.png")
