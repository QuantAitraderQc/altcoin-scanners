import pandas as pd
import os
from pathlib import Path

print("🔍 DIAGNOSTIC ALTCOINS")
print("=" * 50)

# 1. Vérifier les paires sélectionnées par le screener
print("\n1. Top paires du screener:")
screener_file = "datasets/screener/top_20_eventscore.parquet"
if os.path.exists(screener_file):
    df_top = pd.read_parquet(screener_file)
    print(f"   Fichier trouvé: {screener_file}")
    print(f"   Nombre de paires: {len(df_top)}")
    print(f"   Premières paires: {df_top['symbol'].head(5).tolist()}")
else:
    print("   ❌ Fichier screener non trouvé")

# 2. Vérifier les données pour une paire exemple
print("\n2. Test sur une paire exemple (AIOZUSDT:USDT):")
pair = "AIOZUSDT:USDT"
file_path = f"datasets/raw/ccxt/{pair}/1m.parquet"

if os.path.exists(file_path):
    df = pd.read_parquet(file_path)
    print(f"   ✅ Fichier trouvé: {file_path}")
    print(f"   Nombre de lignes: {len(df)}")
    print(f"   Période: {df.index[0]} → {df.index[-1]}")
    print(f"   Colonnes: {df.columns.tolist()}")
    
    # Tester le resampling
    print("\n3. Test resampling 15min:")
    df_15min = df.resample('15min').agg({
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last',
        'volume': 'sum'
    }).dropna()
    print(f"   ✅ Resampling réussi: {len(df_15min)} bougies")
    
    # Calculer quelques features
    print("\n4. Test calcul features:")
    df['returns'] = df['close'].pct_change()
    df['range'] = (df['high'] - df['low']) / df['close']
    df['volume_ma'] = df['volume'].rolling(20).mean()
    
    print(f"   Returns: min={df['returns'].min():.4f}, max={df['returns'].max():.4f}")
    print(f"   Range: min={df['range'].min():.4f}, max={df['range'].max():.4f}")
    print(f"   Volume MA: {df['volume_ma'].mean():.2f}")
    
    # Simuler des signaux avec des paramètres relaxés
    print("\n5. Test signaux avec paramètres relaxés:")
    compression = df['range'] / df['range'].rolling(20).mean()
    ignition = abs(df['returns'].rolling(10).mean()) / df['returns'].rolling(20).std()
    volume_ratio = df['volume'] / df['volume'].rolling(20).mean()
    
    long_signals = (compression < 0.5) & (ignition > 1.0) & (volume_ratio > 1.2)
    print(f"   Signaux LONG: {long_signals.sum()} sur {len(df)}")
    
else:
    print(f"   ❌ Fichier non trouvé: {file_path}")

# 3. Lister toutes les paires disponibles
print("\n5. Paires disponibles dans datasets/raw/ccxt/:")
ccxt_path = Path("datasets/raw/ccxt")
if ccxt_path.exists():
    pairs = [d.name for d in ccxt_path.iterdir() if d.is_dir()]
    print(f"   Total: {len(pairs)} dossiers")
    print(f"   Exemples: {pairs[:5]}")
else:
    print("   ❌ Dossier ccxt non trouvé")

