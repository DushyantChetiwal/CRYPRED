import requests
import pandas as pd
import time
import hmac
import hashlib
import json
import configparser
from datetime import datetime, timedelta

# --- CoinDCX API Configuration ---
BASE_URL = 'https://api.coindcx.com/exchange/v1'
PUBLIC_URL = 'https://public.coindcx.com'

# ... (Authentication and helper functions remain the same) ...
def get_coindcx_signature(secret, body):
    return hmac.new(secret.encode('utf-8'), body.encode('utf-8'), hashlib.sha256).hexdigest()

def make_authenticated_request(method, path, api_key, api_secret, body=None):
    url = BASE_URL + path
    timestamp = int(time.time() * 1000)
    if body is None: body = {}
    body['timestamp'] = timestamp
    body_json = json.dumps(body, separators=(',', ':'))
    headers = {
        'Content-Type': 'application/json',
        'X-AUTH-APIKEY': api_key,
        'X-AUTH-SIGNATURE': get_coindcx_signature(api_secret, body_json)
    }
    try:
        if method.upper() == 'POST':
            response = requests.post(url, headers=headers, data=body_json)
        else:
            response = requests.get(url, headers=headers, data=body_json)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"  [API ERROR] {e}")
        return None

def get_market_details():
    try:
        response = requests.get(BASE_URL.replace('/exchange/v1', '') + '/exchange/v1/markets_details')
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"  [ERROR] Could not fetch market details: {e}")
        return None

# --- Strategy and Data Functions ---
def buy_the_dip_strategy(data, lookback_period, dip_percentage):
    signals = pd.DataFrame(index=data.index)
    signals['signal'] = 0.0
    signals['mavg'] = data['Close'].rolling(window=lookback_period, min_periods=1).mean()
    dip_threshold = signals['mavg'] * (1 - dip_percentage)
    signals.loc[data['Close'] < dip_threshold, 'signal'] = 1.0
    signals['positions'] = signals['signal'].diff().clip(lower=0)
    return signals

def get_latest_data(ticker, interval):
    try:
        pair_symbol = f"I-{ticker.replace('-', '_')}"
        url = f"{PUBLIC_URL}/market_data/candles?pair={pair_symbol}&interval={interval}&limit=500"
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

def execute_trade(api_key, api_secret, ticker, side, quantity):
    market_id = ticker.replace('-', '')
    path = '/orders/create'
    body = { "side": side, "order_type": "market_order", "market": market_id, "total_quantity": quantity }
    return make_authenticated_request('POST', path, api_key, api_secret, body)

# --- Main Bot Logic ---
if __name__ == "__main__":
    CANDLE_INTERVAL_MINUTES = 5
    
    # --- Final, Optimized Portfolio Configuration ---
    trading_portfolio = {
        "DOGE-INR": {"interval": "5m", "params": {'lookback_period': 48, 'dip_percentage': 0.015}, "risk_params": {'take_profit': 0.06, 'stop_loss': 0.04}},
        "ADA-INR":  {"interval": "5m", "params": {'lookback_period': 12, 'dip_percentage': 0.015}, "risk_params": {'take_profit': 0.02, 'stop_loss': 0.01}},
        "SHIB-INR": {"interval": "5m", "params": {'lookback_period': 12, 'dip_percentage': 0.015}, "risk_params": {'take_profit': 0.03, 'stop_loss': 0.02}},
        "SOL-INR":  {"interval": "5m", "params": {'lookback_period': 12, 'dip_percentage': 0.010}, "risk_params": {'take_profit': 0.03, 'stop_loss': 0.03}},
    }

    config = configparser.ConfigParser()
    config.read('config.ini')
    api_key = config['coindcx']['api_key']
    api_secret = config['coindcx']['api_secret']

    print("--- Starting Live Crypto Trading Bot (Optimized) ---")
    
    print("  Fetching market details...")
    market_details = get_market_details()
    if not market_details:
        print("  [FATAL] Could not fetch market details. Exiting.")
        exit()

    print("  Allocating initial capital...")
    # ... (capital allocation logic remains the same) ...

    portfolio_state = {}
    for ticker in trading_portfolio:
        market_id = ticker.replace('-', '')
        details = next((item for item in market_details if item['symbol'] == market_id), None)
        portfolio_state[ticker] = {
            "holding": False,
            "entry_price": 0.0,
            "quantity": 0.0,
            "precision": details['base_currency_precision'] if details else 8
        }
        print(f"  {ticker} precision set to {portfolio_state[ticker]['precision']}")

    while True:
        print(f"\n{'='*60}\nCycle Start: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}\n{'='*60}")
        
        balance_data = make_authenticated_request('POST', '/users/balances', api_key, api_secret)
        if not balance_data:
            print("  [WARNING] Could not fetch balances this cycle.")
            continue

        for ticker, config in trading_portfolio.items():
            state = portfolio_state[ticker]
            data = get_latest_data(ticker, config['interval'])
            if data is None: continue
            current_price = data['Close'].iloc[-1]
            asset_name = ticker.split('-')[0]

            # --- SELL LOGIC ---
            if state['holding']:
                tp_price = state['entry_price'] * (1 + config['risk_params']['take_profit'])
                sl_price = state['entry_price'] * (1 - config['risk_params']['stop_loss'])
                
                if current_price >= tp_price:
                    print(f"  [TAKE PROFIT] for {ticker} at {current_price:.4f}")
                    execute_trade(api_key, api_secret, ticker, "sell", state['quantity'])
                    state['holding'] = False
                elif current_price <= sl_price:
                    print(f"  [STOP LOSS] for {ticker} at {current_price:.4f}")
                    execute_trade(api_key, api_secret, ticker, "sell", state['quantity'])
                    state['holding'] = False
                else:
                    print(f"  Holding {ticker}. Current Price: {current_price:.4f}, TP: {tp_price:.4f}, SL: {sl_price:.4f}")

            # --- BUY LOGIC ---
            else:
                signals = buy_the_dip_strategy(data, **config['params'])
                if signals['positions'].iloc[-1] == 1.0:
                    asset_balance = next((item for item in balance_data if item['currency'] == asset_name), {'balance': '0.0'})
                    if float(asset_balance['balance']) > 0:
                        print(f"  [INFO] Buy signal for {ticker}, but already holding {asset_name}. Updating state.")
                        state['holding'] = True
                        state['quantity'] = float(asset_balance['balance'])
                        # We don't know the real entry price, so we use current as an estimate
                        state['entry_price'] = current_price 
                        continue

                    # Find available INR to decide buy quantity - Simplified for this example
                    inr_balance = next((item for item in balance_data if item['currency'] == 'INR'), {'balance': '0.0'})
                    capital_to_invest = float(inr_balance['balance']) / (len(trading_portfolio) - sum(s['holding'] for s in portfolio_state.values()))
                    
                    quantity_to_buy = round(capital_to_invest / current_price, state['precision'])
                    print(f"  [BUY SIGNAL] for {ticker}. Attempting to buy {quantity_to_buy} units.")
                    order_result = execute_trade(api_key, api_secret, ticker, "buy", quantity_to_buy)
                    
                    if order_result and order_result.get('orders'):
                        print(f"  [SUCCESS] Buy order for {ticker} placed.")
                        state['holding'] = True
                        state['entry_price'] = current_price
                        state['quantity'] = quantity_to_buy
                    else:
                        print(f"  [FAILURE] Buy order for {ticker} could not be placed.")

        # --- Dynamic Sleep Calculation ---
        now = datetime.utcnow()
        next_candle_time = (now + timedelta(minutes=CANDLE_INTERVAL_MINUTES)) - timedelta(minutes=now.minute % CANDLE_INTERVAL_MINUTES, seconds=now.second, microseconds=now.microsecond)
        sleep_seconds = (next_candle_time - now).total_seconds() + 5
        print(f"\n--- Waiting for {sleep_seconds:.2f} seconds until the next 5-minute candle... ---")
        time.sleep(sleep_seconds)
