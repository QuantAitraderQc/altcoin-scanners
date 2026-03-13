#!/usr/bin/env python3
"""
Optimisation Altcoins sur tous les timeframes (1m,5m,15m,1h)
"""
import json
import pandas as pd
import numpy as np
from datetime import datetime
import os
from pathlib import Path

def json_serializable(obj):
    if isinstance(obj, (np.int_, np.int64, np.int32)):
        return int(obj)
    elif isinstance(obj, (np.float_, np.float64, np.float32)):
        return float(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

print("="*70)
print("🚀 OPTIMISATION ALTCOINS - TOUS TIMEFRAMES")
print("="*70)

data_path = Path("datasets/raw/ccxt")
available_pairs = [d.name for d in data_path.iterdir() if d.is_dir()][:20]  # 20 paires pour test
print(f"\n📊 {len(available_pairs)} paires analysées")

# Timeframes à tester
TIMEFRAMES = ['1m', '5m', '15m', '1h']
RULE_MAP = {'5m': '5min', '15m': '15min', '1h': '1h'}

# Meilleurs seuils trouvés en 1m
BEST_THRESHOLDS = {
    'compression': 0.8,
    'ignition': 0.3,
    'volume': 1.2
}

def load_pair_data(symbol, timeframe):
    """Charge et resample les données pour un timeframe donné"""
    file_path = data_path / symbol / "1m.parquet"
    if not file_path.exists():
        return None
    
    df = pd.read_parquet(file_path)
    
    # Mettre l'index au bon format
    if not isinstance(df.index, pd.DatetimeIndex):
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df.set_index('timestamp', inplace=True)
    
    # Resampler si nécessaire
    if timeframe != '1m':
        rule = RULE_MAP.get(timeframe, timeframe)
        df = df.resample(rule).agg({
            'open': 'first',
            'high': 'max',
            'low': 'min',
            'close': 'last',
            'volume': 'sum'
        }).dropna()
    
    return df

def analyze_timeframe(timeframe, pairs):
    """Analyse un timeframe spécifique"""
    print(f"\n📊 TIMEFRAME: {timeframe}")
    print("-" * 40)
    
    all_results = []
    
    for symbol in pairs:
        try:
            df = load_pair_data(symbol, timeframe)
            if df is None or len(df) < 100:
                continue
            
            # Features
            df['returns'] = df['close'].pct_change()
            df['range'] = (df['high'] - df['low']) / df['close']
            df['range_ma'] = df['range'].rolling(20).mean()
            df['compression'] = df['range'] / df['range_ma']
            
            df['momentum'] = df['returns'].rolling(10).mean()
            df['momentum_vol'] = df['returns'].rolling(20).std() + 1e-9
            df['ignition'] = abs(df['momentum']) / df['momentum_vol']
            
            df['volume_ma'] = df['volume'].rolling(20).mean()
            df['volume_ratio'] = df['volume'] / (df['volume_ma'] + 1e-9)
            
            # Pump adapté au timeframe (5 périodes = 5*timeframe)
            periods_map = {'1m': 5, '5m': 5, '15m': 5, '1h': 5}
            n_periods = periods_map[timeframe]
            
            df['future_return'] = df['close'].pct_change(n_periods).shift(-n_periods)
            df['real_pump'] = df['future_return'] > 0.007  # 0.7%
            
            # Prédiction avec les meilleurs seuils
            df['prediction'] = (
                (df['compression'] < BEST_THRESHOLDS['compression']) &
                (df['ignition'] > BEST_THRESHOLDS['ignition']) &
                (df['volume_ratio'] > BEST_THRESHOLDS['volume'])
            )
            
            df = df.dropna()
            
            if len(df) < 100:
                continue
            
            true_pos = ((df['prediction'] == 1) & (df['real_pump'] == 1)).sum()
            false_pos = ((df['prediction'] == 1) & (df['real_pump'] == 0)).sum()
            false_neg = ((df['prediction'] == 0) & (df['real_pump'] == 1)).sum()
            
            precision = true_pos / (true_pos + false_pos) if (true_pos + false_pos) > 0 else 0
            recall = true_pos / (true_pos + false_neg) if (true_pos + false_neg) > 0 else 0
            f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
            
            all_results.append({
                'symbol': symbol,
                'precision': precision,
                'recall': recall,
                'f1': f1,
                'true_pos': true_pos,
                'false_pos': false_pos,
                'false_neg': false_neg,
                'total_pumps': true_pos + false_neg,
                'total_candles': len(df)
            })
            
        except Exception as e:
            continue
    
    if all_results:
        df_res = pd.DataFrame(all_results)
        
        print(f"\n✅ {len(all_results)} paires valides")
        print(f"\n📈 RÉSULTATS MOYENS:")
        print(f"  F1 Score: {df_res['f1'].mean():.4f}")
        print(f"  Precision: {df_res['precision'].mean():.4f}")
        print(f"  Recall: {df_res['recall'].mean():.4f}")
        print(f"\n📊 TOTAL:")
        print(f"  Pumps détectés: {df_res['true_pos'].sum()}")
        print(f"  Fausses alertes: {df_res['false_pos'].sum()}")
        print(f"  Pumps manqués: {df_res['false_neg'].sum()}")
        print(f"  Bougies totales: {df_res['total_candles'].sum()}")
        
        return {
            'timeframe': timeframe,
            'n_pairs': len(all_results),
            'avg_f1': float(df_res['f1'].mean()),
            'avg_precision': float(df_res['precision'].mean()),
            'avg_recall': float(df_res['recall'].mean()),
            'total_true_pos': int(df_res['true_pos'].sum()),
            'total_false_pos': int(df_res['false_pos'].sum()),
            'total_false_neg': int(df_res['false_neg'].sum()),
            'total_candles': int(df_res['total_candles'].sum()),
            'pairs_results': all_results
        }
    else:
        print(f"❌ Aucune paire valide pour {timeframe}")
        return None

# Analyser chaque timeframe
all_results = {}

for tf in TIMEFRAMES:
    result = analyze_timeframe(tf, available_pairs)
    if result:
        all_results[tf] = result

# Rapport final
print("\n" + "="*70)
print("🏆 RAPPORT FINAL - COMPARAISON TIMEFRAMES")
print("="*70)

print("\n{:<8} {:<10} {:<10} {:<10} {:<12} {:<12}".format(
    'TF', 'F1', 'Precision', 'Recall', 'Pumps OK', 'Fausses'))
print("-" * 70)

best_tf = None
best_f1 = -1

for tf, res in all_results.items():
    print("{:<8} {:<10.4f} {:<10.4f} {:<10.4f} {:<12} {:<12}".format(
        tf,
        res['avg_f1'],
        res['avg_precision'],
        res['avg_recall'],
        res['total_true_pos'],
        res['total_false_pos']
    ))
    
    if res['avg_f1'] > best_f1:
        best_f1 = res['avg_f1']
        best_tf = tf

print("\n" + "="*70)
print(f"🎯 MEILLEUR TIMEFRAME: {best_tf} (F1 = {best_f1:.4f})")
print("="*70)

# Sauvegarder
output = {
    'timestamp': datetime.now().isoformat(),
    'thresholds_used': BEST_THRESHOLDS,
    'best_timeframe': best_tf,
    'results': all_results
}

os.makedirs('reports', exist_ok=True)
with open('reports/altcoins_all_tf_comparison.json', 'w') as f:
    json.dump(output, f, indent=2, default=json_serializable)

print(f"\n✅ Résultats sauvegardés: reports/altcoins_all_tf_comparison.json")
