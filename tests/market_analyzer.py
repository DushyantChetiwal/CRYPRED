import yfinance as yf
import pandas as pd
import numpy as np

def analyze_asset(ticker, period='1y', interval='1h'):
    print(f"\n--- Analyzing {ticker} (Period: {period}) ---")
    try:
        # Note: yfinance may only return up to ~730 days of hourly data
        data = yf.download(ticker, period=period, interval=interval, auto_adjust=True, progress=False)
        if data.empty:
            print("No data found.")
            return

        # Handle potential multi-index columns from yfinance
        close_prices = data['Close'] if 'Close' in data.columns else data.get(('Close', ''))
        if close_prices is None:
            print("Could not find 'Close' price data.")
            return

        hourly_returns = close_prices.pct_change()
        volatility = hourly_returns.std() * 100
        
        start_price = close_prices.iloc[0]
        end_price = close_prices.iloc[-1]
        trend = np.abs((end_price - start_price) / start_price) * 100
        
        suitability_score = volatility / (trend + 0.01)
        
        print(f"Volatility: {float(volatility):.4f}%")
        print(f"Trend:      {float(trend):.4f}%")
        print(f"Score:      {float(suitability_score):.4f}")

    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    asset_portfolio = ['BTC-INR', 'ETH-INR', 'SOL-INR', 'ADA-INR', 'DOGE-INR', 'SHIB-INR']
    
    print("--- Market Analysis (Last 1 Year) ---")
    for asset in asset_portfolio:
        analyze_asset(asset)
    print("\n--- End of Report ---")
    print("The asset with the highest 'Score' is the best candidate for a sideways, volatile strategy.")
