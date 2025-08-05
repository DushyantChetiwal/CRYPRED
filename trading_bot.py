import requests
import pandas as pd
import numpy as np
import time
import os
import configparser
from functools import partial

# --- Strategy Logic (copied from src/strategy.py for a self-contained bot) ---
def buy_the_dip_strategy(data, lookback_period, dip_percentage):
    signals = pd.DataFrame(index=data.index)
    signals['signal'] = 0.0
    signals['mavg'] = data['Close'].rolling(window=lookback_period, min_periods=1).mean()
    dip_threshold = signals['mavg'] * (1 - dip_percentage)
    buy_conditions = (data['Close'] < dip_threshold)
    signals.loc[buy_conditions, 'signal'] = 1.0
    signals['positions'] = signals['signal'].diff().clip(lower=0)
    return signals

# --- Data Fetching ---
def get_latest_data(ticker, interval):
    try:
        pair_symbol = f"I-{ticker.replace('-', '_')}"
        url = f"https://public.coindcx.com/market_data/candles?pair={pair_symbol}&interval={interval}&limit=500"
        response = requests.get(url)
        response.raise_for_status()
        data = response.json()
        if not data: return None

        df = pd.DataFrame(data)
        df['datetime'] = pd.to_datetime(df['time'], unit='ms')
        df = df.set_index('datetime')
        df = df[['open', 'high', 'low', 'close', 'volume']]
        df.columns = ['Open', 'High', 'Low', 'Close', 'Volume']
        return df[df['Volume'] > 0].copy()
    except Exception as e:
        print(f"  [ERROR] Could not fetch data for {ticker}: {e}")
        return None

# --- Main Bot Logic ---
if __name__ == "__main__":
    # --- The Final, Hyper-Optimized Trading Bot Configuration ---
    trading_portfolio = {
        "DOGE-INR": {"interval": "15m", "params": {'lookback_period': 48, 'dip_percentage': 0.015}},
        "ADA-INR":  {"interval": "15m", "params": {'lookback_period': 12, 'dip_percentage': 0.015}},
        "SHIB-INR": {"interval": "15m", "params": {'lookback_period': 12, 'dip_percentage': 0.015}},
        "SOL-INR":  {"interval": "15m", "params": {'lookback_period': 12, 'dip_percentage': 0.010}},
    }
    
    # --- Portfolio State Management ---
    initial_capital_per_asset = 1000.0
    take_profit_target = 0.03
    effective_commission = 0.005 * (1 + 0.18)
    
    portfolio_state = {}
    for ticker in trading_portfolio:
        portfolio_state[ticker] = {
            "cash": initial_capital_per_asset,
            "units": 0.0,
            "entry_price": 0.0,
            "status": "IDLE" # Can be IDLE or HOLDING
        }
        
    total_initial_capital = initial_capital_per_asset * len(trading_portfolio)

    print("--- Starting Crypto Trading Bot with Portfolio Management ---")
    
    while True:
        print("\n" + "="*60)
        print(f"Cycle Start: {pd.to_datetime('now', utc=True).strftime('%Y-%m-%d %H:%M:%S UTC')}")
        print("="*60)
        
        current_total_value = 0

        for ticker, config in trading_portfolio.items():
            state = portfolio_state[ticker]
            data = get_latest_data(ticker, config['interval'])
            if data is None:
                # If we can't get data, value of holding is based on last known entry price
                current_total_value += state['cash'] + (state['units'] * state['entry_price'])
                continue

            current_price = data['Close'].iloc[-1]
            
            # --- Check for SELL condition (Take-Profit) ---
            if state['status'] == 'HOLDING':
                profit_price = state['entry_price'] * (1 + take_profit_target)
                if current_price >= profit_price:
                    proceeds = state['units'] * profit_price
                    commission = proceeds * effective_commission
                    state['cash'] = state['cash'] + proceeds - commission
                    state['units'] = 0
                    state['entry_price'] = 0
                    state['status'] = 'IDLE'
                    print(f"  [SELL] {ticker} at ~₹{profit_price:.4f}. New cash balance: ₹{state['cash']:.2f}")
            
            # --- Check for BUY condition ---
            if state['status'] == 'IDLE':
                strategy = partial(buy_the_dip_strategy, **config['params'])
                signals = strategy(data)
                if signals['positions'].iloc[-1] == 1.0:
                    entry_price = current_price
                    cash_to_invest = state['cash']
                    commission = cash_to_invest * effective_commission
                    investable_amount = cash_to_invest - commission
                    units_bought = investable_amount / entry_price
                    
                    state['units'] = units_bought
                    state['entry_price'] = entry_price
                    state['cash'] = 0
                    state['status'] = 'HOLDING'
                    print(f"  [BUY] {ticker} at ₹{entry_price:.4f}. Holding {units_bought:.4f} units.")

            # Update current total value
            asset_value = state['cash'] + (state['units'] * current_price)
            current_total_value += asset_value

        # --- Display Portfolio Summary ---
        total_gains = current_total_value - total_initial_capital
        total_gains_pct = (total_gains / total_initial_capital) * 100
        
        print("\n--- Portfolio Summary ---")
        for ticker, state in portfolio_state.items():
            value = state['cash'] + (state['units'] * (get_latest_data(ticker, trading_portfolio[ticker]['interval'])['Close'].iloc[-1] if state['status'] == 'HOLDING' else 0))
            print(f"  {ticker:<10}: ₹{value:10.2f} | Status: {state['status']:<10} | Units: {state['units']:.4f}")
        
        print("-" * 30)
        print(f"  Total Initial Capital: ₹{total_initial_capital:,.2f}")
        print(f"  Current Portfolio Value: ₹{current_total_value:,.2f}")
        print(f"  Total Gains: ₹{total_gains:,.2f} ({total_gains_pct:.2f}%)")
        
        print("\n--- Waiting for next 5-minute candle... ---")
        time.sleep(300)
