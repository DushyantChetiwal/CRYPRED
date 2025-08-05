import pandas as pd
import os
import sys
from functools import partial
import warnings

warnings.simplefilter(action='ignore', category=FutureWarning)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.append(os.path.join(PROJECT_ROOT, 'src'))

from portfolio_backtest import PortfolioBacktest
from strategy import buy_the_dip_strategy

if __name__ == "__main__":
    print("--- Starting Final Hybrid-Timeframe Portfolio Backtest ---")

    hourly_assets = ['BTC-INR', 'ETH-INR']
    hft_assets = ['SOL-INR', 'ADA-INR', 'DOGE-INR', 'SHIB-INR']

    data_dict = {}
    
    for asset in hourly_assets:
        data_path = os.path.join(PROJECT_ROOT, 'data', f'{asset}_2y_1h.csv')
        if not os.path.exists(data_path): continue
        column_names = ['Datetime', 'Close', 'High', 'Low', 'Open', 'Volume']
        df = pd.read_csv(data_path, header=None, names=column_names, skiprows=4, index_col='Datetime', parse_dates=True)
        # --- FIX: Standardize timezone to UTC ---
        if df.index.tz is not None:
            df.index = df.index.tz_convert('UTC')
        else:
            df.index = df.index.tz_localize('UTC')
        data_dict[asset] = df[df['Volume'] > 0].copy()

    for asset in hft_assets:
        data_path = os.path.join(PROJECT_ROOT, 'data', f'{asset}_5m.csv')
        if not os.path.exists(data_path): continue
        df = pd.read_csv(data_path, index_col='datetime', parse_dates=True)
        # --- FIX: Standardize timezone to UTC ---
        if df.index.tz is not None:
            df.index = df.index.tz_convert('UTC')
        else:
            df.index = df.index.tz_localize('UTC')
        data_dict[asset] = df[df['Volume'] > 0].copy()

    optimized_strategies = {
        'BTC-INR': partial(buy_the_dip_strategy, lookback_period=168, dip_percentage=0.04),
        'ETH-INR': partial(buy_the_dip_strategy, lookback_period=168, dip_percentage=0.11),
        'SOL-INR': partial(buy_the_dip_strategy, lookback_period=24, dip_percentage=0.01),
        'ADA-INR': partial(buy_the_dip_strategy, lookback_period=24, dip_percentage=0.015),
        'DOGE-INR': partial(buy_the_dip_strategy, lookback_period=60, dip_percentage=0.015),
        'SHIB-INR': partial(buy_the_dip_strategy, lookback_period=60, dip_percentage=0.01),
    }

    valid_strategies = {k: v for k, v in optimized_strategies.items() if k in data_dict}

    portfolio_backtest = PortfolioBacktest(data_dict, valid_strategies,
                                           initial_capital=6000.0,
                                           take_profit=0.03)
    
    portfolio = portfolio_backtest.run()

    final_value = portfolio['total'].iloc[-1]
    initial_capital = portfolio_backtest.initial_capital
    returns = (final_value / initial_capital) - 1
    
    print("\n\n--- Final Hybrid Timeframe Portfolio Report ---")
    print(f"Assets (Hourly): {', '.join(hourly_assets)}")
    print(f"Assets (5-Minute): {', '.join(hft_assets)}")
    print(f"Initial Portfolio Value: ₹{initial_capital:,.2f}")
    print(f"Final Portfolio Value: ₹{final_value:,.2f}")
    print(f"OVERALL PORTFOLIO RETURN: {returns:.2%}")
    print("---------------------------------------------")

    portfolio_backtest.plot(portfolio, filename="final_hybrid_portfolio_results.png")
