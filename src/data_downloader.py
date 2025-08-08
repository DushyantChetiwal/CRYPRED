import requests
import pandas as pd
import os
import time
from datetime import datetime, timedelta

# --- Configuration ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(PROJECT_ROOT, 'data')
BASE_URL = "https://public.coindcx.com/market_data/candles"

def get_coindcx_pair_symbol(inr_pair):
    return f"I-{inr_pair.replace('-', '_')}"

def download_coindcx_data(ticker, interval, start_dt, end_dt):
    """
    Fetches historical candlestick data from CoinDCX for a given ticker and date range.
    It loops to get all data if the range is large.
    """
    print(f"Downloading {ticker} data from {start_dt.date()} to {end_dt.date()}...")
    
    pair_symbol = get_coindcx_pair_symbol(ticker)
    all_data = []
    
    current_start_dt = start_dt
    
    while current_start_dt < end_dt:
        params = {
            'pair': pair_symbol,
            'interval': interval,
            'startTime': int(current_start_dt.timestamp() * 1000),
            'limit': 1000 # Max limit
        }
        
        try:
            response = requests.get(BASE_URL, params=params)
            response.raise_for_status()
            data = response.json()
            
            if not data:
                print(f"  No more data returned for {ticker}. Ending download.")
                break
                
            all_data.extend(data)
            
            last_timestamp_ms = data[-1]['time']
            new_start_dt = datetime.fromtimestamp(last_timestamp_ms / 1000) + timedelta(seconds=1)

            # Break if we're not getting new data or have gone past the end date
            if new_start_dt <= current_start_dt or new_start_dt > end_dt:
                break
            
            current_start_dt = new_start_dt
            time.sleep(0.5) # Be respectful to the API

        except requests.exceptions.HTTPError as http_err:
            print(f"  HTTP error for {ticker}: {http_err} - Response: {response.text}")
            return None
        except Exception as e:
            print(f"  An error occurred during download for {ticker}: {e}")
            return None
            
    if not all_data:
        print(f"  No data was fetched for {ticker}.")
        return None
        
    df = pd.DataFrame(all_data)
    df['datetime'] = pd.to_datetime(df['time'], unit='ms')
    df = df.set_index('datetime')
    df = df[['open', 'high', 'low', 'close', 'volume']]
    df.columns = ['Open', 'High', 'Low', 'Close', 'Volume']
    df = df[~df.index.duplicated(keep='first')] # Remove any duplicates
    return df.sort_index()

if __name__ == '__main__':
    asset_portfolio = ["DOGE-INR", "ADA-INR", "SHIB-INR", "SOL-INR"]
    INTERVAL = '5m'
    
    # Set the date range for the last month
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=30)
    
    os.makedirs(DATA_DIR, exist_ok=True)
    
    print(f"--- Starting CoinDCX Data Download for the Last 30 Days ---")
    
    for ticker in asset_portfolio:
        df = download_coindcx_data(ticker, INTERVAL, start_date, end_date)
        if df is not None and not df.empty:
            file_path = os.path.join(DATA_DIR, f'{ticker}_{INTERVAL}.csv')
            df.to_csv(file_path)
            print(f"  Successfully saved data for {ticker} to {file_path}")
        print("-" * 20)
        time.sleep(1) 

    print("\n--- Download Complete ---")
