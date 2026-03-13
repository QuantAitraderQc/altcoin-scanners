#!/usr/bin/env python3
"""
Scanner PERP V3 - Version ALTERNATIVE
- Mêmes fonctionnalités que V3 mais poids différents
- Base de données séparée: perp_alerts_v3_alt.db
- Poids modifiés pour comparaison
"""
import ccxt
import pandas as pd
import time
import sqlite3
from datetime import datetime, timedelta
import numpy as np
import os
import hashlib
from altcoin_scorer_v3 import PumpScorer

class PerpScannerV3Alt:
    def __init__(self):
        # Version avec poids modifiés
        self.scorer = PumpScorer()
        
        # === MODIFICATION : Nouveaux poids pour la version alternative ===
        self.scorer.phases = {
            'P1_compression': 10,
            'P2_volume_calm': 5,
            'P3_test_breakout': 5,      # Moins important
            'P4_shakeout': 10,           # Moins important
            'P5_volume_accel': 40,        # Plus important
            'P6_ema_alignment': 5,        # Moins important
            'P7_rwap_proximity': 5        # Moins important
        }
        self.scorer.alert_threshold = 65  # Seuil plus haut
        # === FIN MODIFICATION ===
        
        self.fixed_pairs = []
        self.pair_history = {}
        self.scan_count = 0
        self.fingerprint = ""
        
        self.init_database()
        self.load_frozen_pairs()
        
    def init_database(self):
        """Initialise la base avec toutes les colonnes (nom différent)"""
        self.conn = sqlite3.connect('perp_alerts_v3_alt.db')  # ← Base différente
        
        # Table des alertes
        self.conn.execute('''
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                pair TEXT,
                score INTEGER,
                direction TEXT,
                price REAL,
                volume_24h REAL,
                market_regime TEXT,
                p1_score INTEGER,
                p2_score INTEGER,
                p3_score INTEGER,
                p4_score INTEGER,
                p5_score INTEGER,
                p6_score INTEGER,
                p7_score INTEGER,
                bb_width REAL,
                volume_spike REAL,
                ema_aligned BOOLEAN,
                status TEXT DEFAULT 'active'
            )
        ''')
        
        # Table de suivi temporel
        self.conn.execute('''
            CREATE TABLE IF NOT EXISTS price_followup (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_id INTEGER,
                check_time TEXT,
                price REAL,
                price_change_1h REAL,
                price_change_4h REAL,
                price_change_24h REAL,
                high_since_alert REAL,
                low_since_alert REAL,
                max_pnl REAL,
                min_pnl REAL,
                FOREIGN KEY(alert_id) REFERENCES alerts(id)
            )
        ''')
        
        self.conn.commit()
        print("✅ Base de données alternative initialisée")
        
    def load_frozen_pairs(self):
        """Charge UNE FOIS la liste FROZEN des paires (identique)"""
        try:
            filename = 'perp_pairs_frozen.txt'
            
            if not os.path.exists(filename):
                print(f"📁 Création du fichier frozen depuis perp_pairs.txt...")
                if os.path.exists('perp_pairs.txt'):
                    with open('perp_pairs.txt', 'r') as source:
                        pairs = [line.strip() for line in source if line.strip()]
                    with open(filename, 'w') as dest:
                        for pair in pairs[:250]:
                            dest.write(f"{pair}\n")
                    os.chmod(filename, 0o444)
                else:
                    print("❌ Fichier perp_pairs.txt non trouvé")
                    return False
            
            with open(filename, 'r') as f:
                self.fixed_pairs = [line.strip() for line in f if line.strip()]
            
            self.fixed_pairs = self.fixed_pairs[:250]
            content = ''.join(self.fixed_pairs)
            self.fingerprint = hashlib.md5(content.encode()).hexdigest()[:8]
            
            print(f"\n{'='*60}")
            print(f"📋 LISTE FROZEN CHARGÉE - {len(self.fixed_pairs)} paires")
            print(f"🔒 Empreinte: {self.fingerprint}")
            print(f"{'='*60}")
            print(f"🎯 Premières 10 paires:")
            for i, pair in enumerate(self.fixed_pairs[:10]):
                print(f"   {i+1:2d}. {pair}")
            print(f"{'='*60}\n")
            
            return True
        except Exception as e:
            print(f"❌ Erreur chargement: {e}")
            return False
    
    def get_market_regime(self, exchange):
        """Détecte le régime de marché (identique)"""
        try:
            btc_ohlcv = exchange.fetch_ohlcv('BTC/USDT', '5m', limit=14)
            if len(btc_ohlcv) < 14:
                return "UNKNOWN"
            
            df = pd.DataFrame(btc_ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            
            high_low = df['high'] - df['low']
            high_close = abs(df['high'] - df['close'].shift())
            low_close = abs(df['low'] - df['close'].shift())
            tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
            atr = tr.rolling(window=14).mean().iloc[-1]
            
            btc_price = df['close'].iloc[-1]
            atr_pct = (atr / btc_price) * 100
            
            if atr_pct > 2.0:
                return "HIGH_VOL"
            elif atr_pct < 1.0:
                return "LOW_VOL"
            else:
                return "NORMAL_VOL"
                
        except Exception as e:
            return "UNKNOWN"
    
    def get_direction_from_score(self, details, df):
        """Détermine la direction probable (identique)"""
        last_close = df['close'].iloc[-1]
        ema9 = df['close'].ewm(span=9).mean().iloc[-1]
        ema21 = df['close'].ewm(span=21).mean().iloc[-1]
        
        high_20 = df['high'].iloc[-20:].max()
        low_20 = df['low'].iloc[-20:].min()
        pos_in_range = (last_close - low_20) / (high_20 - low_20) if high_20 > low_20 else 0.5
        
        p5_score = details.get('P5', 0)
        
        if p5_score >= 20:
            if last_close > ema9 and pos_in_range > 0.7:
                return "LONG"
            elif last_close < ema9 and pos_in_range < 0.3:
                return "SHORT"
        
        price_change_5min = (df['close'].iloc[-1] - df['close'].iloc[-5]) / df['close'].iloc[-5]
        return "LONG" if price_change_5min > 0 else "SHORT"
    
    def get_ticker_info(self, exchange, pair):
        """Récupère les infos ticker (identique)"""
        try:
            ticker = exchange.fetch_ticker(pair)
            return {
                'price': ticker['last'],
                'volume_24h': ticker['quoteVolume'] if ticker['quoteVolume'] else 0,
                'high_24h': ticker['high'],
                'low_24h': ticker['low'],
                'change_24h': ticker['percentage']
            }
        except:
            return None
    
    def scan_once(self):
        """Un cycle de scan (identique mais utilise les nouveaux poids)"""
        self.scan_count += 1
        current_first = self.fixed_pairs[0] if self.fixed_pairs else "None"
        
        print(f"\n{'='*60}")
        print(f"🔍 SCAN ALTERNATIF #{self.scan_count} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"📋 Liste FROZEN - Empreinte: {self.fingerprint}")
        print(f"📋 Première paire: {current_first}")
        print(f"⚙️  Poids: P5=40, Seuil=65")
        print(f"{'='*60}")
        
        exchange = ccxt.bybit({
            'options': {'defaultType': 'linear'},
            'enableRateLimit': True
        })
        
        current_regime = self.get_market_regime(exchange)
        print(f"📊 Régime marché: {current_regime}")
        
        scores = []
        new_alerts = 0
        
        for i, pair in enumerate(self.fixed_pairs):
            if i % 50 == 0:
                print(f"Progression: {i}/{len(self.fixed_pairs)}")
            
            try:
                ohlcv = exchange.fetch_ohlcv(pair, '1m', limit=100)
                if len(ohlcv) < 60:
                    continue
                
                ticker_info = self.get_ticker_info(exchange, pair)
                if not ticker_info:
                    continue
                
                df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                
                score, details = self.scorer.calculate_score(df)
                direction = self.get_direction_from_score(details, df)
                current_price = ticker_info['price']
                volume_24h = ticker_info['volume_24h']
                
                bb_width = self.scorer.bb_width(df)
                volume_spike = self.scorer.volume_spike(df)
                
                ema9 = df['close'].ewm(span=9).mean().iloc[-1]
                ema21 = df['close'].ewm(span=21).mean().iloc[-1]
                ema50 = df['close'].ewm(span=50).mean().iloc[-1]
                ema_aligned = ema9 > ema21 > ema50 if direction == "LONG" else ema9 < ema21 < ema50
                
                pair_data = {
                    'pair': pair,
                    'score': score,
                    'direction': direction,
                    'price': current_price,
                    'volume_24h': volume_24h,
                    'market_regime': current_regime,
                    'details': details,
                    'bb_width': bb_width,
                    'volume_spike': volume_spike,
                    'ema_aligned': ema_aligned,
                    'alert': score >= self.scorer.alert_threshold,
                    'change_24h': ticker_info.get('change_24h', 0)
                }
                
                scores.append(pair_data)
                
                if pair_data['alert']:
                    alert_id = self.save_alert(pair_data)
                    new_alerts += 1
                    print(f"🚨 ALERTE ALT {pair} - Score {score} - {direction} - Vol: {volume_24h/1e6:.1f}M$")
                
                time.sleep(0.05)
                
            except Exception as e:
                continue
        
        scores.sort(key=lambda x: x['score'], reverse=True)
        self.scores = scores
        
        self.check_previous_alerts(exchange)
        
        print(f"\n📊 RÉSUMÉ SCAN ALTERNATIF #{self.scan_count}:")
        print(f"   - Alertes: {new_alerts}")
        print(f"   - Score max: {scores[0]['score'] if scores else 0}")
        print(f"   - Top pair: {scores[0]['pair'] if scores else 'None'}")
        print(f"   - Régime: {current_regime}")
        
        return scores
    
    def save_alert(self, alert_data):
        """Sauvegarde une alerte (identique)"""
        cursor = self.conn.cursor()
        d = alert_data['details']
        
        cursor.execute('''
            INSERT INTO alerts (
                timestamp, pair, score, direction, price, volume_24h, market_regime,
                p1_score, p2_score, p3_score, p4_score, p5_score, p6_score, p7_score,
                bb_width, volume_spike, ema_aligned
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            datetime.now().isoformat(),
            alert_data['pair'],
            alert_data['score'],
            alert_data['direction'],
            alert_data['price'],
            alert_data['volume_24h'],
            alert_data['market_regime'],
            d.get('P1', 0),
            d.get('P2', 0),
            d.get('P3', 0),
            d.get('P4', 0),
            d.get('P5', 0),
            d.get('P6', 0),
            d.get('P7', 0),
            alert_data['bb_width'],
            alert_data['volume_spike'],
            alert_data['ema_aligned']
        ))
        
        self.conn.commit()
        return cursor.lastrowid
    
    def check_previous_alerts(self, exchange):
        """Suivi temporel des alertes (identique)"""
        cursor = self.conn.cursor()
        
        cursor.execute('''
            SELECT id, pair, price, timestamp FROM alerts 
            WHERE status = 'active' 
            AND datetime(timestamp) > datetime('now', '-24 hours')
        ''')
        
        now = datetime.now()
        
        for alert_id, pair, entry_price, alert_time in cursor.fetchall():
            try:
                alert_time = datetime.fromisoformat(alert_time)
                hours_since = (now - alert_time).total_seconds() / 3600
                
                ticker = exchange.fetch_ticker(pair)
                current_price = ticker['last']
                
                # Récupérer les extrêmes précédents
                prev = self.conn.execute('''
                    SELECT high_since_alert, low_since_alert 
                    FROM price_followup 
                    WHERE alert_id = ? 
                    ORDER BY check_time DESC LIMIT 1
                ''', (alert_id,)).fetchone()
                
                high_since = prev[0] if prev and prev[0] else entry_price
                low_since = prev[1] if prev and prev[1] else entry_price
                
                # Mettre à jour les extrêmes
                if current_price > high_since:
                    high_since = current_price
                if current_price < low_since:
                    low_since = current_price
                
                # Calculer les P&L extrêmes
                max_pnl = (high_since - entry_price) / entry_price * 100
                min_pnl = (low_since - entry_price) / entry_price * 100
                current_pnl = (current_price - entry_price) / entry_price * 100
                
                # Colonnes pour les différents horizons
                price_change_1h = current_pnl if hours_since >= 1 else None
                price_change_4h = current_pnl if hours_since >= 4 else None
                price_change_24h = current_pnl if hours_since >= 24 else None
                
                # Insérer le suivi avec les extrêmes
                self.conn.execute('''
                    INSERT INTO price_followup 
                    (alert_id, check_time, price, 
                     price_change_1h, price_change_4h, price_change_24h,
                     high_since_alert, low_since_alert, max_pnl, min_pnl)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (alert_id, now.isoformat(), current_price, 
                      price_change_1h, price_change_4h, price_change_24h,
                      high_since, low_since, max_pnl, min_pnl))
                
                self.conn.commit()
                
            except Exception as e:
                continue
    
    def display_top(self, n=30):
        """Affiche le top N (identique)"""
        if not self.scores:
            return
            
        print(f"\n{'='*80}")
        print(f"🏆 TOP {n} PERP ALT - SCORE P&D (max 90)")
        print(f"{'='*80}")
        print(f"{'Rang':<5} {'Paire':<15} {'Score':<8} {'Dir':<6} {'Prix':<10} {'Vol24h(M)':<10} {'Régime':<10} {'P1':<4} {'P5':<4}")
        print(f"{'-'*75}")
        
        for i, s in enumerate(self.scores[:n]):
            d = s['details']
            dir_symbol = "🟢L" if s['direction'] == "LONG" else "🔴S"
            regime = s.get('market_regime', 'UNKNOWN')[:8]
            print(f"{i+1:<5} {s['pair']:<15} {s['score']:<8} {dir_symbol:<6} "
                  f"{s['price']:<10.4f} {s['volume_24h']/1e6:<10.2f} {regime:<10} "
                  f"{d.get('P1',0):<4} {d.get('P5',0):<4}")
    
    def close(self):
        """Ferme la connexion DB"""
        self.conn.close()

def main():
    print("\n🚀 PERP SCANNER V3 - VERSION ALTERNATIVE")
    print("="*50)
    print("⚙️  Configuration différente:")
    print("   - P5 = 40 (au lieu de 30)")
    print("   - P3/P4/P6/P7 réduits")
    print("   - Seuil d'alerte = 65 (au lieu de 60)")
    print("="*50)
    
    scanner = PerpScannerV3Alt()
    
    if not scanner.fixed_pairs:
        print("❌ Impossible de charger les paires")
        return
    
    print("\n✅ Scanner alternatif prêt - Démarrage dans 3 secondes...")
    time.sleep(3)
    
    try:
        while True:
            scanner.scan_once()
            scanner.display_top(30)
            print(f"\n⏳ Prochain scan dans 60 secondes...")
            time.sleep(60)
    except KeyboardInterrupt:
        print("\n👋 Arrêt du scanner alternatif")
        scanner.close()

if __name__ == "__main__":
    main()
