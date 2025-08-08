import pandas as pd
import os
import numpy as np

# --- Configuration ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(PROJECT_ROOT, 'data')

# --- Strategy and Simulation Parameters ---
INITIAL_CAPITAL = 10000.00
TAKE_PROFIT_PCT = 0.05  # 5%
STOP_LOSS_PCT = 0.02   # 2%
COMMISSION_FEE = 0.005 # Example commission fee

# Using the exact same portfolio configuration as the live bot
TRADING_PORTFOLIO = {
    "DOGE-INR": {"interval": "5m", "params": {'lookback_period': 48, 'dip_percentage': 0.015}},
    "ADA-INR":  {"interval": "5m", "params": {'lookback_period': 12, 'dip_percentage': 0.015}},
    "SHIB-INR": {"interval": "5m", "params": {'lookback_period': 12, 'dip_percentage': 0.015}},
    "SOL-INR":  {"interval": "5m", "params": {'lookback_period': 12, 'dip_percentage': 0.010}},
}
ASSET_LIST = list(TRADING_PORTFOLIO.keys())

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
def run_backtest(data, initial_capital, params):
    print(f"Running backtest with params: {params}, TP: {TAKE_PROFIT_PCT*100}%, SL: {STOP_LOSS_PCT*100}%...")
    if data.empty:
        print("  Data is empty. Skipping backtest.")
        return initial_capital, 0

    signals = buy_the_dip_strategy(data, **params)
    
    capital = initial_capital
    positions = 0.0
    entry_price = 0.0
    trade_count = 0

    for i in range(len(signals)):
        current_price = data['Close'].iloc[i]
        current_time = data.index[i]

        # --- SELL LOGIC ---
        if positions > 0:
            if current_price >= entry_price * (1 + TAKE_PROFIT_PCT):
                capital = positions * current_price * (1 - COMMISSION_FEE)
                # print(f"  {current_time} | TAKE PROFIT @ {current_price:.4f}")
                positions = 0.0
                trade_count += 1
            elif current_price <= entry_price * (1 - STOP_LOSS_PCT):
                capital = positions * current_price * (1 - COMMISSION_FEE)
                # print(f"  {current_time} | STOP LOSS @ {current_price:.4f}")
                positions = 0.0
                trade_count += 1

        # --- BUY LOGIC ---
        elif signals['positions'].iloc[i] == 1:
            positions = (capital / current_price) * (1 - COMMISSION_FEE)
            entry_price = current_price
            capital = 0.0
            # print(f"  {current_time} | BUY SIGNAL @ {entry_price:.4f}")

    if positions > 0:
        capital = positions * data['Close'].iloc[-1]
        
    return capital, trade_count

if __name__ == "__main__":
    print("--- Starting Backtest ---")
    
    overall_final_capital = 0
    total_trades = 0
    capital_per_asset = INITIAL_CAPITAL / len(ASSET_LIST)
    
    for asset, config in TRADING_PORTFOLIO.items():
        file_path = os.path.join(DATA_DIR, f"{asset}_{config['interval']}.csv")
        if not os.path.exists(file_path):
            print(f"Data file not found for {asset}. Skipping.")
            continue
            
        print(f"\n--- Backtesting for {asset} ---")
        df = pd.read_csv(file_path, index_col='datetime', parse_dates=True)
        
        final_capital, trades = run_backtest(df, capital_per_asset, config['params'])
        
        profit = final_capital - capital_per_asset
        profit_pct = (profit / capital_per_asset) * 100
        
        print(f"  Initial Capital: {capital_per_asset:.2f}")
        print(f"  Final Capital:   {final_capital:.2f}")
        print(f"  Profit:          {profit:.2f} ({profit_pct:.2f}%)")
        print(f"  Trades Executed: {trades}")
        
        overall_final_capital += final_capital
        total_trades += trades

    print("\n\n" + "="*40)
    print("--- Overall Backtest Summary ---")
    total_profit = overall_final_capital - INITIAL_CAPITAL
    total_profit_pct = (total_profit / INITIAL_CAPITAL) * 100
    print(f"Initial Portfolio Value: {INITIAL_CAPITAL:.2f}")
    print(f"Final Portfolio Value:   {overall_final_capital:.2f}")
    print(f"Total Net Profit:        {total_profit:.2f} ({total_profit_pct:.2f}%)")
    print(f"Total Trades Executed:   {total_trades}")
    print("="*40)
