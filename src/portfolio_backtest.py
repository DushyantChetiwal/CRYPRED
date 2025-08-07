import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

class PortfolioBacktest:
    def __init__(self, data_dict, strategies, initial_capital=1000.0, commission=0.005, tax=0.18, stop_loss=None, take_profit=None):
        self.data_dict = data_dict
        self.strategies = strategies
        self.initial_capital = float(initial_capital)
        self.effective_commission = commission * (1 + tax)
        self.stop_loss = stop_loss
        self.take_profit = take_profit
        self.master_df = self._create_master_dataframe()

    def _create_master_dataframe(self):
        for asset, df in self.data_dict.items():
            df['asset'] = asset
        combined_df = pd.concat(self.data_dict.values())
        return combined_df.sort_index()

    def run(self):
        all_signals = {asset: strategy(self.data_dict[asset]) for asset, strategy in self.strategies.items()}
        
        portfolio_log = pd.DataFrame(index=self.master_df.index.unique())
        portfolio_log['total'] = self.initial_capital
        
        cash = self.initial_capital
        current_holding = None
        last_total = self.initial_capital

        for timestamp, row in self.master_df.iterrows():
            asset_now = row['asset']
            
            # --- 1. Check Exit Conditions for Current Holding ---
            if current_holding and current_holding['asset'] == asset_now:
                entry_price = current_holding['entry_price']
                high_price = row['High']
                low_price = row['Low']
                exit_price = None

                if self.take_profit and (high_price - entry_price) / entry_price >= self.take_profit:
                    exit_price = entry_price * (1 + self.take_profit)
                elif self.stop_loss and (low_price - entry_price) / entry_price < -self.stop_loss:
                    exit_price = entry_price * (1 - self.stop_loss)
                elif all_signals[asset_now].loc[timestamp]['positions'] == -1.0:
                    exit_price = row['Close']

                if exit_price:
                    pnl = (exit_price - entry_price) * current_holding['units']
                    commission_cost = (current_holding['units'] * entry_price + current_holding['units'] * exit_price) * self.effective_commission
                    cash += current_holding['units'] * entry_price + pnl - commission_cost
                    current_holding = None
            
            # --- 2. If we are in cash, scan for new opportunities ---
            if not current_holding:
                buy_signals_now = [asset for asset, signals in all_signals.items() if timestamp in signals.index and signals.loc[timestamp]['positions'] == 1.0]
                
                if buy_signals_now and cash > 0:
                    asset_to_buy = buy_signals_now[0]
                    entry_price = self.data_dict[asset_to_buy].loc[timestamp]['Close']
                    
                    commission_cost = cash * self.effective_commission
                    value_for_purchase = cash - commission_cost
                    units_bought = value_for_purchase / entry_price
                    
                    current_holding = {'asset': asset_to_buy, 'entry_price': entry_price, 'units': units_bought}
                    cash = 0

            # --- 3. Update Total Portfolio Value ---
            if current_holding:
                # Check if the current timestamp exists for the asset we are holding
                if timestamp in self.data_dict[current_holding['asset']].index:
                    current_price = self.data_dict[current_holding['asset']].loc[timestamp]['Close']
                    pnl = (current_price - current_holding['entry_price']) * current_holding['units']
                    last_total = (current_holding['entry_price'] * current_holding['units']) + pnl
            else:
                last_total = cash
            
            portfolio_log.loc[timestamp, 'total'] = last_total
        
        return portfolio_log.groupby(portfolio_log.index).last()

    def plot(self, portfolio, filename='portfolio_results.png'):
        fig = plt.figure(figsize=(12, 8))
        ax1 = fig.add_subplot(111, ylabel='Portfolio value in INR')
        portfolio['total'].plot(ax=ax1, lw=2.)
        plt.title('Rotational Strategy Portfolio Value')
        plt.savefig(filename)
        plt.close(fig)
        print(f"Chart saved to {filename}")
