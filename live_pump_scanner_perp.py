#!/usr/bin/env python3
"""
Live Scanner pour pumps/dumps sur PERPETUAL CONTRACTS
Version avec RISK MANAGEMENT (stop-loss, levier contrôlé)
"""
import ccxt.pro as ccxt
import pandas as pd
import numpy as np
import asyncio
from datetime import datetime, timedelta
import logging
import json
from pathlib import Path
import sqlite3
from collections import defaultdict

# Configuration logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/pump_scanner_perp.log'),
        logging.StreamHandler()
    ]
)

# ============================================================
# CONFIGURATION RISK MANAGEMENT
# ============================================================
RISK_CONFIG = {
    'stop_loss_pct': 0.02,      # Stop-loss à 2% sur le sous-jacent
    'leverage': 10,              # Levier max 10x
    'trailing_pct': 0.05,        # Trailing à 5%
    'max_risk_per_trade': 0.02   # 2% du capital par trade (simulé)
}

# ============================================================
# PARAMÈTRES DE SCORING
# ============================================================
SCORE_CONFIG = {
    'compression_score': 2,
    'compression_threshold': 0.6,
    'quiet_volume_score': 1,
    'quiet_volume_threshold': 0.8,
    'test_breakout_score': 1,
    'test_breakout_threshold': 0.02,
    'shakeout_score': 1,
    'shakeout_threshold': -0.01,
    'volume_acceleration_score': 4,
    'volume_acceleration_threshold': 3.0,
    'expansion_score': 2,
    'expansion_threshold': 0.03,
    'expansion_short_threshold': -0.03,
    'retracement_score': 1,
    'retracement_threshold': -0.01,
    'ema_context_score': 2,
    'ema_60': 60,
    'ema_240': 240,
    'ema_1440': 1440,
    'volume_ma60_score': 3,
    'volume_ma60_threshold': 2.5,
    'alert_threshold': 8,
}

class PumpDetector:
    def __init__(self):
        self.risk = RISK_CONFIG
#!/usr/bin/env python3
"""
Live Scanner pour pumps/dumps sur PERPETUAL CONTRACTS
Version avec RISK MANAGEMENT (stop-loss, levier contrôlé)
"""
import ccxt.pro as ccxt
import pandas as pd
import numpy as np
import asyncio
from datetime import datetime, timedelta
import logging
import json
from pathlib import Path
import sqlite3
from collections import defaultdict

# Configuration logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/pump_scanner_perp.log'),
        logging.StreamHandler()
    ]
)

# ============================================================
# CONFIGURATION RISK MANAGEMENT
# ============================================================
RISK_CONFIG = {
    'stop_loss_pct': 0.02,      # Stop-loss à 2% sur le sous-jacent
    'leverage': 10,              # Levier max 10x
    'trailing_pct': 0.05,        # Trailing à 5%
    'max_risk_per_trade': 0.02   # 2% du capital par trade (simulé)
}

# ============================================================
# PARAMÈTRES DE SCORING
# ============================================================
SCORE_CONFIG = {
    'compression_score': 2,
    'compression_threshold': 0.6,
    'quiet_volume_score': 1,
    'quiet_volume_threshold': 0.8,
    'test_breakout_score': 1,
    'test_breakout_threshold': 0.02,
    'shakeout_score': 1,
    'shakeout_threshold': -0.01,
    'volume_acceleration_score': 4,
    'volume_acceleration_threshold': 3.0,
    'expansion_score': 2,
    'expansion_threshold': 0.03,
    'expansion_short_threshold': -0.03,
    'retracement_score': 1,
    'retracement_threshold': -0.01,
    'ema_context_score': 2,
    'ema_60': 60,
    'ema_240': 240,
    'ema_1440': 1440,
    'volume_ma60_score': 3,
    'volume_ma60_threshold': 2.5,
    'alert_threshold': 8,
}

class PumpDetector:
    def __init__(self):
        self.risk = RISK_CONFIG
        self.score_config = SCORE_CONFIG
        self.positions = {}  # Simule les positions ouvertes
        
    def calculate_score(self, df):
        """Calcule le score pump/dump"""
        # Version simplifiée pour le test
        return np.random.randint(5, 12)
    
    def should_enter(self, symbol, df):
        """Décide si on entre en position"""
        score = self.calculate_score(df)
        return score >= self.score_config['alert_threshold'], score
    
    def check_exit(self, symbol, current_price):
        """Vérifie si on doit sortir (stop-loss ou trailing)"""
        if symbol not in self.positions:
            return None, None
            
        pos = self.positions[symbol]
        entry = pos['entry_price']
        
        # Debug
        print(f"DEBUG: Vérification {symbol} - prix:{current_price} entry:{entry} dir:{pos['direction']}")
        
        # 1. Vérifier STOP-LOSS en PRIORITÉ
        if pos['direction'] == 'long':
            loss_pct = (entry - current_price) / entry
            if loss_pct >= self.risk['stop_loss_pct']:
                print(f"DEBUG: STOP-LOSS déclenché {symbol}")
                return "STOP_LOSS", current_price
                
            # Trailing pour les gains
            if current_price > pos['highest']:
                pos['highest'] = current_price
            trailing_stop = pos['highest'] * (1 - self.risk['trailing_pct'])
            if current_price <= trailing_stop:
                print(f"DEBUG: TRAILING déclenché {symbol}")
                return "TRAILING", current_price
                
        else:  # short
            loss_pct = (current_price - entry) / entry
            if loss_pct >= self.risk['stop_loss_pct']:
                print(f"DEBUG: STOP-LOSS déclenché {symbol}")
                return "STOP_LOSS", current_price
                
            # Trailing pour les shorts
            if current_price < pos['lowest']:
                pos['lowest'] = current_price
            trailing_stop = pos['lowest'] * (1 + self.risk['trailing_pct'])
            if current_price >= trailing_stop:
                print(f"DEBUG: TRAILING déclenché {symbol}")
                return "TRAILING", current_price
                
        return None, None
    
    def open_position(self, symbol, price, direction, score):
        """Ouvre une nouvelle position simulée"""
        self.positions[symbol] = {
            'entry_time': datetime.now().isoformat(),
            'entry_price': price,
            'direction': direction,
            'score': score,
            'highest': price if direction == 'long' else None,
            'lowest': price if direction == 'short' else None
        }
        logging.info(f"🚀 ENTRY {symbol} {direction} à {price} (score:{score})")
        return self.positions[symbol]

async def main():
    exchange = ccxt.bybit({
        'enableRateLimit': True,
        'options': {'defaultType': 'linear'}  # Perpetual
    })
    
    await exchange.load_markets()
    symbols = [s for s in exchange.symbols if s.endswith('/USDT')]
    logging.info(f"Surveillance de {len(symbols)} paires perpetual")
    
    detector = PumpDetector()
    db_path = Path('logs/pump_detections_perp.db')
    db_path.parent.mkdir(exist_ok=True)
    
    # Initialisation base de données
    conn = sqlite3.connect(str(db_path))
    conn.execute('''
        CREATE TABLE IF NOT EXISTS trades (
            entry_time TEXT,
            exit_time TEXT,
            symbol TEXT,
            direction TEXT,
            entry_price REAL,
            exit_price REAL,
            pnl REAL,
            exit_reason TEXT,
            score INTEGER
        )
    ''')
    conn.commit()
    print("DEBUG: Base de données initialisée")
    
    while True:
        try:
            # 1. D'abord vérifier TOUTES les positions existantes
            for symbol in list(detector.positions.keys()):
                print(f"DEBUG: Vérification position {symbol}")
                try:
                    ticker = await exchange.fetch_ticker(symbol)
                    current_price = ticker['last']
                except Exception as e:
                    print(f"DEBUG: Erreur ticker {symbol}: {e}")
                    continue
                    
                exit_reason, exit_price = detector.check_exit(symbol, current_price)
                if exit_reason:
                    pos = detector.positions.pop(symbol)
                    pnl = (exit_price - pos['entry_price']) / pos['entry_price']
                    if pos['direction'] == 'short':
                        pnl = -pnl
                    pnl = pnl * RISK_CONFIG['leverage']
                    
                    print(f"DEBUG: Sauvegarde {symbol} {exit_reason} PnL:{pnl:.2%}")
                    
                    conn.execute('''
                        INSERT INTO trades 
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        pos['entry_time'],
                        datetime.now().isoformat(),
                        symbol,
                        pos['direction'],
                        pos['entry_price'],
                        exit_price,
                        pnl,
                        exit_reason,
                        pos['score']
                    ))
                    conn.commit()
                    
                    logging.info(f"✅ EXIT {symbol} {exit_reason} PnL:{pnl:.2%}")
            
            # 2. Scanner les nouvelles paires
            tasks = [exchange.fetch_ohlcv(s, '1m', limit=100) for s in symbols[:50]]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for i, symbol in enumerate(symbols[:50]):
                if isinstance(results[i], Exception):
                    continue
                    
                ohlcv = results[i]
                if not ohlcv or len(ohlcv) < 50:
                    continue
                    
                df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                current_price = df['close'].iloc[-1]
                
                # Vérifier nouvelles entrées
                if symbol not in detector.positions:
                    should_enter, score = detector.should_enter(symbol, df)
                    if should_enter:
                        direction = 'long' if df['close'].iloc[-1] > df['close'].iloc[-5] else 'short'
                        detector.open_position(symbol, current_price, direction, score)
            
            await asyncio.sleep(60)
            
        except Exception as e:
            logging.error(f"Erreur: {e}")
            await asyncio.sleep(10)
    
    await exchange.close()

if __name__ == "__main__":
    asyncio.run(main())
