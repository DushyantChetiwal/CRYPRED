import pandas as pd
import os
import sys
from functools import partial
import numpy as np
import warnings

warnings.simplefilter(action='ignore', category=FutureWarning)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.append(os.path.join(PROJECT_ROOT, 'src'))

from backtest import Backtest
from strategy import buy_the_dip_strategy

def optimize_dip_percentage(data_chunk):
    """Finds the best dip percentage for a given chunk of data."""
    best_return = -100.0
    best_dip = None
    dip_percentages = np.arange(0.03, 0.15, 0.01)

    for dip in dip_percentages:
        strategy = partial(buy_the_dip_strategy, dip_percentage=dip)
        backtest = Backtest(data_chunk, strategy, initial_capital=1000.0, take_profit=0.03)
        portfolio = backtest.run()
        total_return = (portfolio['total'].iloc[-1] / 1000.0) - 1
        if total_return > best_return:
            best_return = total_return
            best_dip = dip
    return best_dip

if __name__ == "__main__":
    asset_portfolio = ['BTC-INR', 'ETH-INR', 'SOL-INR', 'ADA-INR', 'DOGE-INR', 'SHIB-INR']
    PERIOD = '2y'
    INTERVAL = '1h'

    print("--- Starting Walk-Forward Analysis for 'Buy the Dip' Strategy (2-Year Hourly Data) ---")

    overall_portfolio_results = []

    for asset in asset_portfolio:
        print(f"\n--- Processing Asset: {asset} ---")
        
        data_path = os.path.join(PROJECT_ROOT, 'data', f'{asset}_{PERIOD}_{INTERVAL}.csv')
        if not os.path.exists(data_path):
            continue

        column_names = ['Datetime', 'Close', 'High', 'Low', 'Open', 'Volume']
        data = pd.read_csv(data_path, header=None, names=column_names, skiprows=4, index_col='Datetime', parse_dates=True)
        data = data[data['Volume'] > 0].copy()
        if data.empty:
            continue

        # Define Walk-Forward parameters
        opt_len = pd.DateOffset(months=3) # Optimization window
        test_len = pd.DateOffset(months=1)  # Testing (out-of-sample) window
        
        start_date = data.index.min()
        end_date = data.index.max()
        
        asset_equity_curve = []
        current_capital = 1000.0

        while start_date + opt_len + test_len <= end_date:
            opt_start = start_date
            opt_end = start_date + opt_len
            test_start = opt_end
            test_end = test_start + test_len

            print(f"Optimizing for {asset} from {opt_start.date()} to {opt_end.date()}...", end=' ')
            
            # 1. Optimize on the training data chunk
            opt_data = data.loc[opt_start:opt_end]
            best_dip = optimize_dip_percentage(opt_data)
            
            if best_dip is None:
                print("No optimal param found. Holding cash.")
                # If no good parameter found, hold cash for the next period
                asset_equity_curve.extend([current_capital] * len(data.loc[test_start:test_end]))
                start_date += test_len
                continue

            print(f"Best Dip: {best_dip:.2%}. Testing from {test_start.date()} to {test_end.date()}.")

            # 2. Test on the out-of-sample data chunk
            test_data = data.loc[test_start:test_end]
            strategy = partial(buy_the_dip_strategy, dip_percentage=best_dip)
            backtest = Backtest(test_data, strategy, initial_capital=current_capital, take_profit=0.03)
            portfolio = backtest.run()
            
            # Append the equity curve for this period and update the capital
            asset_equity_curve.extend(portfolio['total'].tolist())
            current_capital = portfolio['total'].iloc[-1]
            
            # 3. Slide the window forward
            start_date += test_len
        
        final_return = (current_capital / 1000.0) - 1
        overall_portfolio_results.append({'asset': asset, 'return': final_return})
        print(f"Final Return for {asset}: {final_return:.2%}")

    print("\n\n--- Final Walk-Forward Analysis Report ---")
    total_initial_capital = 0
    total_final_value = 0
    for result in overall_portfolio_results:
        initial = 1000.0
        final = initial * (1 + result['return'])
        total_initial_capital += initial
        total_final_value += final
        print(f"{result['asset']}: Return = {result['return']:.2%}")

    overall_return = (total_final_value / total_initial_capital) - 1 if total_initial_capital != 0 else 0
    print("\n--- Projected 2-Year Walk-Forward Portfolio Performance ---")
    print(f"Total Initial Capital: ₹{total_initial_capital:,.2f}")
    print(f"Total Final Value: ₹{total_final_value:,.2f}")
    print(f"PROJECTED OVERALL PORTFOLIO RETURN: {overall_return:.2%}")
    print("-------------------------------------------------------")
