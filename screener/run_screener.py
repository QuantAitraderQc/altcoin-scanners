import os
from pathlib import Path  # CTO fix: required for symbol inference
import glob

# =========================================================
# CCXT recursive scan (CANONICAL)
# =========================================================
DATA_DIR = "datasets/raw/ccxt"

FILES = glob.glob(os.path.join(DATA_DIR, "**", "1m.parquet"), recursive=True)

import pandas as pd
import numpy as np

from engine.features.regime_shift import compute_regime_shift

# =========================================================
# CONFIG (CANONICAL)
# =========================================================
DATA_DIR = "datasets/raw/ccxt"          # where OHLC FILES live
OUT_DIR  = "datasets/screener"
TOP_N    = 20

os.makedirs(OUT_DIR, exist_ok=True)

# =========================================================
# Load ONE symbol (Parquet or CSV)
# =========================================================
def load_symbol(path: str) -> pd.DataFrame:
    if path.endswith(".parquet"):
        df = pd.read_parquet(path)
    elif path.endswith(".csv"):
        df = pd.read_csv(path)
    else:
        raise ValueError(f"Unsupported file: {path}")

    # infer symbol from filename
    symbol = Path(path).parent.name  # inferred from ccxt folder
    df["symbol"] = symbol
    return df

# =========================================================
# Main screener
# =========================================================
def run_screener():
    rows = []

#

    if not FILES:
        raise RuntimeError(f"No data FILES found in {DATA_DIR}")

    for path in FILES:
        try:
            df = load_symbol(path)
            df = compute_regime_shift(df)

            last = df.iloc[-1]

            rows.append({
                "symbol": last["symbol"],
                "timestamp": last["timestamp"],
                "S_comp": last["S_comp"],
                "S_comp_v1": last.get("S_comp_v1", 0.0),
                "S_ign": last["S_ign"],
                "S_ign_v1": last.get("S_ign_v1", 0.0),
                "S_opp": last["S_opp"],
                "Score": last["Score"],
                "persist": last["persist"],
                "event_flag": last["event_flag"],
                "eventscore_v1": last.get("eventscore_v1", 0.0),
            })

        except Exception as e:
            print(f"[SKIP] {path} → {e}")

    result = pd.DataFrame(rows)

    # --- EventScore v1 (runner-level, canonical)
    score_cols = [c for c in ['S_comp_v1','S_ign_v1','S_opp','persist'] if c in result.columns]
    if score_cols:
        # z-score cross-symbol (robust, no thresholds)
        zs = []
        for c in score_cols:
            mu = result[c].mean()
            sd = result[c].std()
            if sd > 0:
                zs.append((result[c] - mu) / sd)
        if zs:
            z = sum(zs) / len(zs)
            # squash to [0..100] via tanh (continuous, non-binary)
            result['eventscore_v1'] = ((np.tanh(z) + 1) * 50).clip(0,100)
        else:
            result['eventscore_v1'] = 0.0
    else:
        result['eventscore_v1'] = 0.0

    # --- EventScore v1 cross-symbol normalization (canonical)
    if 'eventscore_v1' in result.columns and len(result) > 1:
        lo = result['eventscore_v1'].quantile(0.05)
        hi = result['eventscore_v1'].quantile(0.95)
        if hi > lo:
            result['eventscore_v1'] = (result['eventscore_v1'] - lo) / (hi - lo)
            result['eventscore_v1'] = (result['eventscore_v1'] * 100).clip(0, 100)
        else:
            result['eventscore_v1'] = 0.0

    if result.empty:
        raise RuntimeError('No symbols processed by screener (rows empty)')

    # Rank by Score
    result = result.sort_values("Score", ascending=False)

    # Save full scan
    out_all = os.path.join(OUT_DIR, "scan_latest.parquet")
    result.to_parquet(out_all, index=False)
    # --- Top-N by EventScore v1 (non-destructive)
    if "eventscore_v1" in result.columns:
        out_es = os.path.join(OUT_DIR, "top_20_eventscore.parquet")
        result.sort_values("eventscore_v1", ascending=False).head(TOP_N).to_parquet(out_es, index=False)

    # Save Top-N
    out_top = os.path.join(OUT_DIR, f"top_{TOP_N}.parquet")
    result.head(TOP_N).to_parquet(out_top, index=False)

    print(f"Saved: {out_all}")
    print(f"Saved: {out_top}")

    print("\nTop regimes:")
    print(result.head(TOP_N).to_string(index=False))


if __name__ == "__main__":
    run_screener()