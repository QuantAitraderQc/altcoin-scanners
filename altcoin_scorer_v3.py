#!/usr/bin/env python3
"""
Module de scoring pour détection de pumps
Version V3 - 7 phases (max 90 points)
"""
import numpy as np
import pandas as pd

class PumpScorer:
    def __init__(self):
        self.phases = {
            'P1_compression': 10,
            'P2_volume_calm': 5,
            'P3_test_breakout': 10,
            'P4_shakeout': 15,
            'P5_volume_accel': 30,
            'P6_ema_alignment': 10,
            'P7_rwap_proximity': 10
        }
        self.alert_threshold = 60
        
    def bb_width(self, df):
        """Largeur des Bandes de Bollinger"""
        if len(df) < 20:
            return 1.0
        sma = df['close'].rolling(20).mean()
        std = df['close'].rolling(20).std()
        bb_width = ((sma + 2*std) - (sma - 2*std)) / sma
        return bb_width.iloc[-1]
    
    def volume_ratio_20min(self, df):
        """Ratio volume 20min / MA volume 1h"""
        if len(df) < 60:
            return 1.0
        vol_20min = df['volume'].iloc[-20:].mean()
        vol_1h = df['volume'].iloc[-60:].mean()
        return vol_20min / vol_1h if vol_1h > 0 else 1.0
    
    def position_in_range(self, df):
        """Position du prix dans le range 20 périodes"""
        if len(df) < 20:
            return 0.5
        high_20 = df['high'].iloc[-20:].max()
        low_20 = df['low'].iloc[-20:].min()
        current = df['close'].iloc[-1]
        if high_20 == low_20:
            return 0.5
        return (current - low_20) / (high_20 - low_20)
    
    def wick_ratio(self, df):
        """Ratio mèche / corps de bougie"""
        last = df.iloc[-1]
        body = abs(last['close'] - last['open'])
        if body == 0:
            return 0
        wick = last['high'] - max(last['close'], last['open'])
        return wick / body
    
    def volume_spike(self, df):
        """Spike de volume (volume actuel / MA volume 20)"""
        if len(df) < 20:
            return 1.0
        current_vol = df['volume'].iloc[-1]
        avg_vol = df['volume'].iloc[-20:-1].mean()
        return current_vol / avg_vol if avg_vol > 0 else 1.0
    
    def ema_alignment(self, df):
        """Alignement des EMA 9, 21, 50"""
        if len(df) < 50:
            return 0
        
        # Calcul des EMA
        ema9 = df['close'].ewm(span=9, adjust=False).mean()
        ema21 = df['close'].ewm(span=21, adjust=False).mean()
        ema50 = df['close'].ewm(span=50, adjust=False).mean()
        
        # Vérifier alignement (croissant pour uptrend)
        if ema9.iloc[-1] > ema21.iloc[-1] > ema50.iloc[-1]:
            return 10
        elif ema9.iloc[-1] > ema21.iloc[-1] or ema21.iloc[-1] > ema50.iloc[-1]:
            return 5
        return 0
    
    def rwap_proximity(self, df):
        """Proximité avec le RWAP (prix moyen pondéré par le volume)"""
        if len(df) < 20:
            return 0
        
        # Calcul RWAP simplifié
        vol_price = (df['close'] * df['volume']).rolling(20).sum()
        vol_sum = df['volume'].rolling(20).sum()
        rwap = vol_price / vol_sum
        
        current_price = df['close'].iloc[-1]
        current_rwap = rwap.iloc[-1]
        
        if current_rwap == 0:
            return 0
        
        dist = abs(current_price - current_rwap) / current_rwap
        
        if dist < 0.01:
            return 10
        elif dist < 0.02:
            return 5
        return 0
    
    def calculate_score(self, df):
        """Calcule le score complet (0-90)"""
        score = 0
        details = {}
        
        # P1 - Compression
        bbw = self.bb_width(df)
        if bbw < 0.15:
            score += 10
            details['P1'] = 10
        elif bbw < 0.25:
            score += 5
            details['P1'] = 5
        else:
            details['P1'] = 0
        
        # P2 - Volume calme
        vol_ratio = self.volume_ratio_20min(df)
        if vol_ratio < 0.7:
            score += 5
            details['P2'] = 5
        elif vol_ratio < 0.9:
            score += 2
            details['P2'] = 2
        else:
            details['P2'] = 0
        
        # P3 - Test breakout
        pos = self.position_in_range(df)
        if pos > 0.8:
            score += 10
            details['P3'] = 10
        elif pos > 0.6:
            score += 5
            details['P3'] = 5
        else:
            details['P3'] = 0
        
        # P4 - Shakeout
        wick = self.wick_ratio(df)
        if wick > 1.5:
            score += 15
            details['P4'] = 15
        elif wick > 1.0:
            score += 8
            details['P4'] = 8
        else:
            details['P4'] = 0
        
        # P5 - Accélération volume (le plus important)
        spike = self.volume_spike(df)
        if spike > 5:
            score += 30
            details['P5'] = 30
        elif spike > 3:
            score += 20
            details['P5'] = 20
        elif spike > 2:
            score += 10
            details['P5'] = 10
        else:
            details['P5'] = 0
        
        # P6 - EMA Alignment
        ema = self.ema_alignment(df)
        score += ema
        details['P6'] = ema
        
        # P7 - RWAP Proximity
        rwap = self.rwap_proximity(df)
        score += rwap
        details['P7'] = rwap
        
        return score, details
    
    def is_alert(self, score):
        """Vérifie si le score dépasse le seuil d'alerte"""
        return score >= self.alert_threshold

# Test unitaire
if __name__ == "__main__":
    # Créer des données de test
    dates = pd.date_range('2026-03-11', periods=100, freq='1min')
    df = pd.DataFrame({
        'timestamp': dates,
        'open': np.random.randn(100) * 0.001 + 1.0,
        'high': np.random.randn(100) * 0.001 + 1.01,
        'low': np.random.randn(100) * 0.001 + 0.99,
        'close': np.random.randn(100) * 0.001 + 1.0,
        'volume': np.random.rand(100) * 1000000
    })
    
    scorer = PumpScorer()
    score, details = scorer.calculate_score(df)
    print(f"Score test: {score}/90")
    print(f"Détails: {details}")
    print(f"Alerte: {scorer.is_alert(score)}")
