import pandas as pd
import numpy as np

# ... (Previous strategies remain for reference and comparison)
def sma_crossover_strategy(data, short_window=40, long_window=100):
    signals = pd.DataFrame(index=data.index)
    signals['signal'] = 0.0
    signals['short_mavg'] = data['Close'].rolling(window=short_window, min_periods=1, center=False).mean()
    signals['long_mavg'] = data['Close'].rolling(window=long_window, min_periods=1, center=False).mean()
    signals.loc[signals.index[short_window:], 'signal'] = np.where(
        signals['short_mavg'][short_window:] > signals['long_mavg'][short_window:], 1.0, 0.0
    )   
    signals['positions'] = signals['signal'].diff()
    return signals

def rsi_strategy(data, rsi_period=14, rsi_overbought=70, rsi_oversold=30, trend_filter_period=200):
    signals = pd.DataFrame(index=data.index)
    signals['signal'] = 0.0
    signals['long_mavg'] = data['Close'].rolling(window=trend_filter_period, min_periods=1).mean()
    delta = data['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=rsi_period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=rsi_period).mean()
    rs = gain / loss
    signals['rsi'] = 100 - (100 / (1 + rs))
    is_uptrend = data['Close'] > signals['long_mavg']
    is_oversold = signals['rsi'] < rsi_oversold
    signals.loc[is_uptrend & is_oversold, 'signal'] = 1.0
    is_overbought = signals['rsi'] > rsi_overbought
    signals.loc[is_overbought, 'signal'] = -1.0
    signals['positions'] = signals['signal'].diff()
    signals['positions'] = signals['positions'].replace(-2.0, -1.0)
    return signals

def rsi_bollinger_strategy(data, rsi_period=14, rsi_overbought=70, rsi_oversold=30, 
                           trend_filter_period=200, bb_period=20, bb_std_dev=2.0):
    signals = pd.DataFrame(index=data.index)
    signals['signal'] = 0.0
    signals['long_mavg'] = data['Close'].rolling(window=trend_filter_period, min_periods=1).mean()
    delta = data['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=rsi_period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=rsi_period).mean()
    rs = gain / loss
    signals['rsi'] = 100 - (100 / (1 + rs))
    signals['bb_mavg'] = data['Close'].rolling(window=bb_period).mean()
    signals['bb_upper'] = signals['bb_mavg'] + (data['Close'].rolling(window=bb_period).std() * bb_std_dev)
    signals['bb_lower'] = signals['bb_mavg'] - (data['Close'].rolling(window=bb_period).std() * bb_std_dev)
    buy_conditions = (
        (data['Close'] > signals['long_mavg']) &
        (signals['rsi'] < rsi_oversold) &
        (data['Close'] < signals['bb_lower'])
    )
    signals.loc[buy_conditions, 'signal'] = 1.0
    sell_conditions = (
        (signals['rsi'] > rsi_overbought) |
        (data['Close'] > signals['bb_upper'])
    )
    signals.loc[sell_conditions, 'signal'] = -1.0
    signals['positions'] = signals['signal'].diff()
    signals['positions'] = signals['positions'].replace(-2.0, -1.0)
    return signals

def breakout_strategy(data, atr_period=14, atr_multiplier=2.0, volume_multiplier=2.0):
    signals = pd.DataFrame(index=data.index)
    signals['signal'] = 0.0
    high_low = data['High'] - data['Low']
    high_close = np.abs(data['High'] - data['Close'].shift())
    low_close = np.abs(data['Low'] - data['Close'].shift())
    tr = pd.DataFrame({'hl': high_low, 'hc': high_close, 'lc': low_close}).max(axis=1)
    signals['atr'] = tr.rolling(window=atr_period).mean()
    signals['avg_volume'] = data['Volume'].rolling(window=atr_period).mean()
    price_change = data['Close'].diff()
    signals['breakout_threshold'] = signals['atr'].shift() * atr_multiplier
    signals['volume_threshold'] = signals['avg_volume'].shift() * volume_multiplier
    buy_conditions = (
        (price_change > signals['breakout_threshold']) &
        (data['Volume'] > signals['volume_threshold'])
    )
    signals.loc[buy_conditions, 'signal'] = 1.0
    signals['positions'] = signals['signal'].diff()
    return signals

def buy_the_dip_strategy(data, lookback_period=168, dip_percentage=0.05):
    signals = pd.DataFrame(index=data.index)
    signals['signal'] = 0.0
    signals['mavg'] = data['Close'].rolling(window=lookback_period, min_periods=1).mean()
    dip_threshold = signals['mavg'] * (1 - dip_percentage)
    buy_conditions = (data['Close'] < dip_threshold)
    signals.loc[buy_conditions, 'signal'] = 1.0
    signals['positions'] = signals['signal'].diff().clip(lower=0)
    return signals

def hf_mean_reversion_strategy(data, lookback_period=20, std_dev_multiplier=2.0):
    """
    A true high-frequency mean reversion strategy using standard deviation bands.
    """
    signals = pd.DataFrame(index=data.index)
    signals['signal'] = 0.0

    # --- Indicators ---
    # Calculate a short-term moving average
    signals['mavg'] = data['Close'].rolling(window=lookback_period, min_periods=1).mean()
    # Calculate the standard deviation over the same period
    signals['std_dev'] = data['Close'].rolling(window=lookback_period, min_periods=1).std()
    # Calculate the lower band
    signals['lower_band'] = signals['mavg'] - (signals['std_dev'] * std_dev_multiplier)

    # --- Signal Generation ---
    # Buy when the price crosses below the lower band
    buy_conditions = (data['Close'] < signals['lower_band'])
    signals.loc[buy_conditions, 'signal'] = 1.0
    
    # Sell when the price reverts and crosses back above the moving average
    sell_conditions = (data['Close'] > signals['mavg'])
    signals.loc[sell_conditions, 'signal'] = -1.0
    
    # Generate trading events (1 for buy, -1 for sell)
    signals['positions'] = signals['signal'].diff().clip(lower=-1, upper=1)

    return signals
