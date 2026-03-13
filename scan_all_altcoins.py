#!/usr/bin/env python3
"""
Script pour scanner TOUS les altcoins disponibles
Sans biais alphabétique
"""

import os
import glob
from collections import defaultdict

# Majeures à exclure
MAJORS = {
    'BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT', 'XRPUSDT',
    'ADAUSDT', 'DOGEUSDT', 'TRXUSDT', 'LINKUSDT', 'AVAXUSDT',
    'DOTUSDT', 'MATICUSDT', 'UNIUSDT', 'LTCUSDT', 'BCHUSDT'
}

def is_meme_coin(symbol):
    """Détecte si c'est un memecoin (commence par un chiffre)"""
    return symbol[0].isdigit()

def scan_all_altcoins():
    """Scanne tous les dossiers de symboles disponibles sans biais"""
    
    base_paths = [
        "/root/quant-engine/datasets/raw/ccxt",
        "/root/quant-engine/datasets/raw/ccxt__bak",
        "/root/quant-engine/datasets/raw/ccxt__bak_linear_72h",
    ]
    
    altcoins_by_letter = defaultdict(list)
    
    print("🔍 Scan de TOUS les altcoins disponibles...\n")
    
    for base_path in base_paths:
        if not os.path.exists(base_path):
            continue
        
        # Chercher les dossiers de symboles
        pattern = os.path.join(base_path, "*USDT:USDT")
        for dir_path in glob.glob(pattern):
            symbol = os.path.basename(dir_path)
            symbol_name = symbol.replace(':USDT', '')
            
            # Exclure les majeures
            if symbol_name in MAJORS:
                continue
            
            # Exclure les memecoins
            if is_meme_coin(symbol_name):
                continue
            
            # Vérifier que le fichier 1m.parquet existe
            data_file = os.path.join(dir_path, "1m.parquet")
            if os.path.exists(data_file):
                first_letter = symbol_name[0].upper()
                altcoins_by_letter[first_letter].append(symbol)
    
    # Afficher les résultats par lettre
    total = 0
    for letter in sorted(altcoins_by_letter.keys()):
        coins = sorted(altcoins_by_letter[letter])
        count = len(coins)
        total += count
        print(f"\n📌 Lettre {letter} ({count} altcoins):")
        # Afficher seulement les 5 premiers pour ne pas surcharger
        for coin in coins[:5]:
            print(f"    - {coin}")
        if count > 5:
            print(f"    ... et {count-5} autres")
    
    print(f"\n📊 TOTAL: {total} altcoins disponibles")
    
    # Générer une config représentative (max 3 par lettre)
    print("\n\n📝 Configuration représentative (max 3 par lettre):")
    print("symbols:")
    for letter in sorted(altcoins_by_letter.keys()):
        coins = sorted(altcoins_by_letter[letter])
        for coin in coins[:3]:  # Max 3 par lettre
            print(f'  - "{coin}"')
    
    return altcoins_by_letter

if __name__ == "__main__":
    scan_all_altcoins()
