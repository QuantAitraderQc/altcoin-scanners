#!/usr/bin/env python3
"""
Scanner en direct pour altcoins - V3
- Scanne toutes les 1 minute
- Calcule le score pour chaque paire
- Affiche le top 30
- Utilise la liste pré-générée pairs_list.txt
"""
import ccxt
import pandas as pd
import time
from datetime import datetime
import os
from altcoin_scorer_v3 import PumpScorer

class AltcoinScanner:
    def __init__(self, max_pairs=250):
        self.scorer = PumpScorer()
        self.max_pairs = max_pairs
        self.pairs = []
        self.scores = {}
        
    def load_pairs_from_file(self, filename='pairs_list.txt'):
        """Charge les paires depuis le fichier généré"""
        try:
            with open(filename, 'r') as f:
                self.pairs = [line.strip() for line in f if line.strip()]
            print(f"📂 Chargé {len(self.pairs)} paires depuis {filename}")
            print(f"🎯 Premières: {self.pairs[:5]}")
            return True
        except FileNotFoundError:
            print(f"❌ Fichier {filename} non trouvé")
            return False
    
    def scan_once(self):
        """Un cycle de scan"""
        print(f"\n{'='*50}")
        print(f"🔍 SCAN {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print('='*50)
        
        exchange = ccxt.bybit()
        scores = []
        
        for i, pair in enumerate(self.pairs):
            if i % 50 == 0:
                print(f"Progression: {i}/{len(self.pairs)}")
            
            try:
                # Récupérer les 100 dernières bougies 1m
                ohlcv = exchange.fetch_ohlcv(pair, '1m', limit=100)
                if len(ohlcv) < 60:
                    continue
                
                # Convertir en DataFrame
                df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                
                # Calculer le score
                score, details = self.scorer.calculate_score(df)
                current_price = df['close'].iloc[-1]
                volume = df['volume'].iloc[-1]
                
                scores.append({
                    'pair': pair,
                    'score': score,
                    'price': current_price,
                    'volume': volume,
                    'details': details,
                    'alert': score >= self.scorer.alert_threshold
                })
                
                # Petite pause pour éviter rate limit
                time.sleep(0.1)
                
            except Exception as e:
                print(f"❌ Erreur sur {pair}: {e}")
                continue
        
        # Trier par score décroissant
        scores.sort(key=lambda x: x['score'], reverse=True)
        self.scores = scores
        
        return scores
    
    def display_top(self, n=30):
        """Affiche le top N"""
        print(f"\n{'='*60}")
        print(f"🏆 TOP {n} ALTCoins - SCORE P&D (max 90)")
        print(f"{'='*60}")
        print(f"{'Rang':<5} {'Paire':<15} {'Score':<8} {'Prix':<12} {'Volume(M)':<10}")
        print(f"{'-'*50}")
        
        for i, s in enumerate(self.scores[:n]):
            print(f"{i+1:<5} {s['pair']:<15} {s['score']:<8} {s['price']:<12.4f} {s['volume']/1e6:<10.2f}")
        
        # Alertes
        alerts = [s for s in self.scores if s['alert']]
        if alerts:
            print(f"\n🚨 ALERTES ({len(alerts)}):")
            for s in alerts[:5]:
                print(f"   {s['pair']} - Score {s['score']} - Prix {s['price']:.4f} - Vol {s['volume']/1e6:.1f}M")

def main():
    scanner = AltcoinScanner(max_pairs=250)
    
    if not scanner.load_pairs_from_file():
        print("❌ Impossible de charger les paires")
        return
    
    print("\n🚀 Démarrage du scan en continu (Ctrl+C pour arrêter)")
    print("Premier scan dans 3 secondes...")
    time.sleep(3)
    
    try:
        while True:
            scanner.scan_once()
            scanner.display_top(30)
            print(f"\n⏳ Prochain scan dans 60 secondes...")
            time.sleep(60)
    except KeyboardInterrupt:
        print("\n👋 Arrêt du scanner")

if __name__ == "__main__":
    main()
