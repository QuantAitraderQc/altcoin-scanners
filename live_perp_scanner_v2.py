#!/usr/bin/env python3
"""
Scanner PERP avec suivi des alertes
- Score P&D
- Volume 24h
- Historique des alertes
- Performance tracking
"""
import ccxt
import pandas as pd
import time
import sqlite3
from datetime import datetime
from altcoin_scorer_v3 import PumpScorer

class PerpScannerV2:
    def __init__(self, max_pairs=250):
        self.scorer = PumpScorer()
        self.max_pairs = max_pairs
        self.pairs = []
        self.scores = {}
        self.alerts_history = []
        
        # Base de données pour les alertes
        self.init_database()
        
    def init_database(self):
        """Initialise la base de données des alertes"""
        self.conn = sqlite3.connect('perp_alerts.db')
        self.conn.execute('''
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                pair TEXT,
                score INTEGER,
                price REAL,
                volume_24h REAL,
                status TEXT DEFAULT 'active'
            )
        ''')
        self.conn.execute('''
            CREATE TABLE IF NOT EXISTS alert_followup (
                alert_id INTEGER,
                check_time TEXT,
                price REAL,
                price_change REAL,
                FOREIGN KEY(alert_id) REFERENCES alerts(id)
            )
        ''')
        self.conn.commit()
        
    def load_pairs_from_file(self, filename='perp_pairs.txt'):
        """Charge les paires depuis le fichier généré"""
        try:
            with open(filename, 'r') as f:
                self.pairs = [line.strip() for line in f if line.strip()]
            print(f"📂 Chargé {len(self.pairs)} paires PERP depuis {filename}")
            return True
        except FileNotFoundError:
            print(f"❌ Fichier {filename} non trouvé")
            return False
    
    def get_ticker_info(self, exchange, pair):
        """Récupère les infos ticker (prix, volume 24h)"""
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
        """Un cycle de scan"""
        print(f"\n{'='*60}")
        print(f"🔍 SCAN PERP {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print('='*60)
        
        exchange = ccxt.bybit({
            'options': {'defaultType': 'linear'},
            'enableRateLimit': True
        })
        
        scores = []
        new_alerts = []
        
        for i, pair in enumerate(self.pairs):
            if i % 50 == 0:
                print(f"Progression: {i}/{len(self.pairs)}")
            
            try:
                # Récupérer les bougies pour le score
                ohlcv = exchange.fetch_ohlcv(pair, '1m', limit=100)
                if len(ohlcv) < 60:
                    continue
                
                # Récupérer le ticker pour volume 24h
                ticker_info = self.get_ticker_info(exchange, pair)
                if not ticker_info:
                    continue
                
                # DataFrame pour le scoring
                df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                
                # Calculer le score
                score, details = self.scorer.calculate_score(df)
                current_price = ticker_info['price']
                volume_24h = ticker_info['volume_24h']
                
                pair_data = {
                    'pair': pair,
                    'score': score,
                    'price': current_price,
                    'volume_24h': volume_24h,
                    'details': details,
                    'alert': score >= self.scorer.alert_threshold,
                    'change_24h': ticker_info.get('change_24h', 0)
                }
                
                scores.append(pair_data)
                
                # Si alerte, enregistrer
                if pair_data['alert']:
                    new_alerts.append(pair_data)
                    self.save_alert(pair_data)
                
                time.sleep(0.05)  # Pause réduite
                
            except Exception as e:
                print(f"⚠️ {pair}: {str(e)[:50]}")
                continue
        
        # Trier par score
        scores.sort(key=lambda x: x['score'], reverse=True)
        self.scores = scores
        
        # Vérifier les alertes précédentes
        self.check_previous_alerts(exchange)
        
        return scores, new_alerts
    
    def save_alert(self, alert_data):
        """Sauvegarde une alerte dans la base"""
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO alerts (timestamp, pair, score, price, volume_24h)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            datetime.now().isoformat(),
            alert_data['pair'],
            alert_data['score'],
            alert_data['price'],
            alert_data['volume_24h']
        ))
        self.conn.commit()
        return cursor.lastrowid
    
    def check_previous_alerts(self, exchange):
        """Vérifie l'évolution des alertes précédentes"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT id, pair, price FROM alerts 
            WHERE status = 'active' 
            AND datetime(timestamp) > datetime('now', '-1 hour')
        ''')
        
        for alert_id, pair, entry_price in cursor.fetchall():
            try:
                ticker = exchange.fetch_ticker(pair)
                current_price = ticker['last']
                price_change = (current_price - entry_price) / entry_price * 100
                
                # Enregistrer le suivi
                self.conn.execute('''
                    INSERT INTO alert_followup (alert_id, check_time, price, price_change)
                    VALUES (?, ?, ?, ?)
                ''', (alert_id, datetime.now().isoformat(), current_price, price_change))
                
                # Si le prix a bougé de plus de 5%, on désactive l'alerte
                if abs(price_change) > 5:
                    self.conn.execute('''
                        UPDATE alerts SET status = 'triggered' WHERE id = ?
                    ''', (alert_id,))
                
                self.conn.commit()
                
            except:
                continue
    
    def display_top(self, n=30):
        """Affiche le top N avec plus d'infos"""
        print(f"\n{'='*80}")
        print(f"🏆 TOP {n} PERP - SCORE P&D (max 90)")
        print(f"{'='*80}")
        print(f"{'Rang':<5} {'Paire':<15} {'Score':<8} {'Prix':<10} {'Vol24h(M)':<10} {'Change24h':<8} {'P1':<4} {'P5':<4}")
        print(f"{'-'*70}")
        
        for i, s in enumerate(self.scores[:n]):
            d = s['details']
            change = s.get('change_24h', 0)
            change_str = f"{change:+.1f}%" if change else "N/A"
            print(f"{i+1:<5} {s['pair']:<15} {s['score']:<8} {s['price']:<10.4f} "
                  f"{s['volume_24h']/1e6:<10.2f} {change_str:<8} "
                  f"{d.get('P1',0):<4} {d.get('P5',0):<4}")
        
        # Alertes récentes
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT pair, score, price, timestamp FROM alerts 
            WHERE status = 'active' 
            ORDER BY timestamp DESC LIMIT 5
        ''')
        recent = cursor.fetchall()
        
        if recent:
            print(f"\n🚨 ALERTES ACTIVES (5 dernières):")
            for pair, score, price, ts in recent:
                print(f"   {pair} - Score {score} - Prix {price:.4f} - {ts[11:16]}")
    
    def close(self):
        """Ferme la connexion DB"""
        self.conn.close()

def main():
    scanner = PerpScannerV2(max_pairs=250)
    
    if not scanner.load_pairs_from_file():
        print("❌ Impossible de charger les paires")
        return
    
    print("\n🚀 Démarrage du scan PERP V2 (Ctrl+C pour arrêter)")
    print("Premier scan dans 3 secondes...")
    time.sleep(3)
    
    try:
        while True:
            scores, new_alerts = scanner.scan_once()
            scanner.display_top(30)
            print(f"\n⏳ Prochain scan dans 60 secondes...")
            time.sleep(60)
    except KeyboardInterrupt:
        print("\n👋 Arrêt du scanner")
        scanner.close()

if __name__ == "__main__":
    main()
