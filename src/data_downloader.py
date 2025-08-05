import requests
import pandas as pd
import os
import configparser
import time
from datetime import datetime, timedelta

# --- Configuration ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(PROJECT_ROOT, 'data')

config = configparser.ConfigParser()
config.read(os.path.join(PROJECT_ROOT, 'config.ini'))
API_KEY = config['coindcx']['api_key']
API_SECRET = config['coindcx']['api_secret']

BASE_URL = "https://public.coindcx.com/market_data/candles"

def get_coindcx_pair_symbol(inr_pair):
    return f"I-{inr_pair.replace('-', '_')}"

def download_coindcx_data(ticker, interval, file_path):
    if os.path.exists(file_path):
        print(f"Data for {ticker} ({interval}) already exists. Skipping.")
        return True

    print(f"Downloading {ticker} data ({interval})...")
    
    pair_symbol = get_coindcx_pair_symbol(ticker)
    params = {'pair': pair_symbol, 'interval': interval, 'limit': 1000}

    try:
        response = requests.get(BASE_URL, params=params)
        response.raise_for_status()
        data = response.json()

        if not data:
            print(f"No data returned for {ticker}.")
            return False

        df = pd.DataFrame(data)
        df['datetime'] = pd.to_datetime(df['time'], unit='ms')
        df = df.set_index('datetime')
        df = df[['open', 'high', 'low', 'close', 'volume']]
        df.columns = ['Open', 'High', 'Low', 'Close', 'Volume']
        
        df.to_csv(file_path)
        print(f"Successfully saved data for {ticker} to {file_path}")
        return True

    except requests.exceptions.HTTPError as http_err:
        print(f"HTTP error for {ticker}: {http_err} - Response: {response.text}")
        return False
    except Exception as e:
        print(f"An error occurred during download for {ticker}: {e}")
        return False

if __name__ == '__main__':
    asset_portfolio = ['BTC-INR', 'ETH-INR', 'SOL-INR', 'ADA-INR', 'DOGE-INR', 'SHIB-INR']
    # --- Switched to a standard 5-minute interval ---
    INTERVAL = '5m'
    
    os.makedirs(DATA_DIR, exist_ok=True)
    
    print(f"--- Starting CoinDCX Data Download ({INTERVAL}) for {len(asset_portfolio)} Assets ---")
    
    successful_downloads = []
    failed_downloads = []

    for ticker in asset_portfolio:
        FILENAME = f'{ticker}_{INTERVAL}.csv'
        DATA_PATH = os.path.join(DATA_DIR, FILENAME)
        
        if download_coindcx_data(ticker, INTERVAL, DATA_PATH):
            successful_downloads.append(ticker)
        else:
            failed_downloads.append(ticker)
        
        time.sleep(1) 

    print("\n--- Download Report ---")
    print(f"Successfully downloaded: {', '.join(successful_downloads)}")
    if failed_downloads:
        print(f"Failed to download: {', '.join(failed_downloads)}")
    print("-------------------------")
