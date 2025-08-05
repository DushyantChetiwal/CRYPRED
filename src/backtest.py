import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

class Backtest:
    def __init__(self, data, strategy, initial_capital=1000.0, commission=0.005, tax=0.18, leverage=1.0, stop_loss=None, take_profit=None):
        self.data = data
        self.strategy = strategy
        self.initial_capital = float(initial_capital)
        self.effective_commission = commission * (1 + tax)
        self.leverage = leverage
        self.stop_loss = stop_loss
        self.take_profit = take_profit
        self.signals = None

    def run(self):
        self.signals = self.strategy(self.data)
        
        portfolio = pd.DataFrame(index=self.data.index)
        portfolio['total'] = self.initial_capital
        
        cash = self.initial_capital
        position = None # {'entry_price', 'units', 'margin'}

        for i in range(len(self.data)):
            # --- Exit Conditions ---
            if position:
                high_price = self.data['High'].iloc[i]
                low_price = self.data['Low'].iloc[i]
                entry_price = position['entry_price']
                exit_price = None

                if self.take_profit and (high_price - entry_price) / entry_price >= self.take_profit:
                    exit_price = entry_price * (1 + self.take_profit)
                elif self.stop_loss and (low_price - entry_price) / entry_price < -self.stop_loss:
                    exit_price = entry_price * (1 - self.stop_loss)
                elif self.leverage > 1 and ((low_price - entry_price) / entry_price) * self.leverage < -1:
                    cash -= position['margin']
                    position = None
                    print(f"--- LIQUIDATION at {self.data.index[i]} ---")

                if exit_price:
                    pnl = (exit_price - entry_price) * position['units']
                    commission_cost = (position['units'] * entry_price + position['units'] * exit_price) * self.effective_commission
                    cash += position['margin'] + pnl - commission_cost
                    position = None

            # --- Entry Condition ---
            if self.signals['positions'].iloc[i] == 1.0 and not position and cash > 0:
                entry_price = self.data['Close'].iloc[i]
                margin_to_use = cash
                leveraged_value = margin_to_use * self.leverage
                commission_cost = leveraged_value * self.effective_commission
                value_for_purchase = leveraged_value - commission_cost
                units_bought = value_for_purchase / entry_price
                position = {'entry_price': entry_price, 'units': units_bought, 'margin': margin_to_use}
                cash = 0

            # --- Signal-based Exit (if strategy provides one) ---
            elif 'positions' in self.signals.columns and self.signals['positions'].iloc[i] == -1.0 and position:
                exit_price = self.data['Close'].iloc[i]
                pnl = (exit_price - position['entry_price']) * position['units']
                commission_cost = (position['units'] * position['entry_price'] + position['units'] * exit_price) * self.effective_commission
                cash += position['margin'] + pnl - commission_cost
                position = None
            
            # --- Update Portfolio Total ---
            if position:
                pnl = (self.data['Close'].iloc[i] - position['entry_price']) * position['units']
                portfolio.loc[self.data.index[i], 'total'] = position['margin'] + pnl
            else:
                portfolio.loc[self.data.index[i], 'total'] = cash

        return portfolio

    def plot(self, portfolio, filename='backtest_results.png'):
        fig = plt.figure(figsize=(12, 8))
        ax1 = fig.add_subplot(111, ylabel='Portfolio value in INR')
        portfolio['total'].plot(ax=ax1, lw=2.)
        ax1.plot(portfolio.loc[self.signals['positions'] == 1.0].index, portfolio.total[self.signals['positions'] == 1.0], '^', markersize=10, color='g', label='Buy')
        ax1.plot(portfolio.loc[self.signals['positions'] == -1.0].index, portfolio.total[self.signals['positions'] == -1.0], 'v', markersize=10, color='r', label='Sell')
        plt.legend()
        plt.title('Portfolio Value Over Time')
        plt.savefig(filename)
        plt.close(fig)
        print(f"Chart saved to {filename}")
