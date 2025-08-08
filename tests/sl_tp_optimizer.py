import pandas as pd
import os
import numpy as np
import itertools

# --- Configuration ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(PROJECT_ROOT, 'data')

# --- Strategy and Simulation Parameters ---
INITIAL_CAPITAL = 10000.00
COMMISSION_FEE = 0.005

# Using the exact same portfolio configuration as the live bot
TRADING_PORTFOLIO = {
    "DOGE-INR": {"interval": "5m", "params": {'lookback_period': 48, 'dip_percentage': 0.015}},
    "ADA-INR":  {"interval": "5m", "params": {'lookback_period': 12, 'dip_percentage': 0.015}},
    "SHIB-INR": {"interval": "5m", "params": {'lookback_period': 12, 'dip_percentage': 0.015}},
    "SOL-INR":  {"interval": "5m", "params": {'lookback_period': 12, 'dip_percentage': 0.010}},
}
ASSET_LIST = list(TRADING_PORTFOLIO.keys())

# --- Optimization Ranges ---
# We will test a range of values for TP and SL
TAKE_PROFIT_RANGE = np.arange(0.02, 0.11, 0.01) # 2% to 10%
STOP_LOSS_RANGE = np.arange(0.01, 0.06, 0.01)  # 1% to 5%


# --- Strategy Logic (Identical to live bot) ---
def buy_the_dip_strategy(data, lookback_period, dip_percentage):
    signals = pd.DataFrame(index=data.index)
    signals['signal'] = 0.0
    signals['mavg'] = data['Close'].rolling(window=lookback_period, min_periods=1).mean()
    dip_threshold = signals['mavg'] * (1 - dip_percentage)
    signals['signal'] = np.where(data['Close'] < dip_threshold, 1.0, 0.0)
    signals['positions'] = signals['signal'].diff()
    return signals

# --- Backtesting Engine ---
def run_backtest(data, initial_capital, params, take_profit_pct, stop_loss_pct):
    if data.empty:
        return initial_capital

    signals = buy_the_dip_strategy(data, **params)
    
    capital = initial_capital
    positions = 0.0
    entry_price = 0.0

    for i in range(len(signals)):
        current_price = data['Close'].iloc[i]
        
        if positions > 0:
            if current_price >= entry_price * (1 + take_profit_pct):
                capital = positions * current_price * (1 - COMMISSION_FEE)
                positions = 0.0
            elif current_price <= entry_price * (1 - stop_loss_pct):
                capital = positions * current_price * (1 - COMMISSION_FEE)
                positions = 0.0
        elif signals['positions'].iloc[i] == 1:
            positions = (capital / current_price) * (1 - COMMISSION_FEE)
            entry_price = current_price
            capital = 0.0

    if positions > 0:
        capital = positions * data['Close'].iloc[-1]
        
    return capital

if __name__ == "__main__":
    print("--- Starting Stop-Loss / Take-Profit Optimization ---")
    
    best_profit = -np.inf
    best_params = {}
    
    # Pre-load all data to avoid reading from disk repeatedly
    asset_data = {}
    for asset, config in TRADING_PORTFOLIO.items():
        file_path = os.path.join(DATA_DIR, f"{asset}_{config['interval']}.csv")
        if os.path.exists(file_path):
            asset_data[asset] = pd.read_csv(file_path, index_col='datetime', parse_dates=True)
        else:
            print(f"Warning: Data file not found for {asset}. It will be excluded from optimization.")

    # Create all combinations of TP and SL
    param_grid = list(itertools.product(TAKE_PROFIT_RANGE, STOP_LOSS_RANGE))
    print(f"Testing {len(param_grid)} combinations of Take-Profit and Stop-Loss...")

    for tp, sl in param_grid:
        overall_final_capital = 0
        capital_per_asset = INITIAL_CAPITAL / len(asset_data)
        
        for asset, df in asset_data.items():
            params = TRADING_PORTFOLIO[asset]['params']
            final_capital = run_backtest(df, capital_per_asset, params, tp, sl)
            overall_final_capital += final_capital
            
        total_profit = overall_final_capital - INITIAL_CAPITAL
        
        if total_profit > best_profit:
            best_profit = total_profit
            best_params = {'take_profit': tp, 'stop_loss': sl}
            print(f"  New Best! Profit: {total_profit:10.2f} | TP: {tp:.2f}, SL: {sl:.2f}")

    print("\n\n" + "="*40)
    print("--- Optimization Complete ---")
    if best_profit > -np.inf:
        print("Best Parameters Found:")
        print(f"  Take-Profit: {best_params['take_profit']*100:.2f}%")
        print(f"  Stop-Loss:   {best_params['stop_loss']*100:.2f}%")
        print(f"  Best Net Profit: {best_profit:.2f} ({best_profit/INITIAL_CAPITAL*100:.2f}%)")
    else:
        print("Could not find a profitable combination in the tested ranges.")
    print("="*40)

