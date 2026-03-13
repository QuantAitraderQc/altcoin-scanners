import pandas as pd
import numpy as np

WINDOW = 40
EPS = 1e-9

SEQ_LOOKBACK = 20   # compression max avant ignition
SEQ_LOOKFWD  = 10   # expansion max après ignition

def zscore(x: pd.Series, window: int):
    mu = x.rolling(window).mean()
    sd = x.rolling(window).std()
    return (x - mu) / (sd + EPS)

def compute_screener_features(df: pd.DataFrame) -> pd.DataFrame:

    # --- Ignition v1 (range acceleration, non-directional)
    if {'high','low'}.issubset(df.columns):
        rng = (df['high'] - df['low']).abs()
        fast = rng.rolling(5).mean()
        slow = rng.rolling(50).mean()
        df['S_ign_v1'] = (fast / (slow + 1e-9)).clip(0, 5)
    else:
        df['S_ign_v1'] = 0.0

    # --- Compression v1 (non-directional, LTF)
    if {'high','low'}.issubset(df.columns):
        rng = (df['high'] - df['low']).abs()
        short = rng.rolling(20).mean()
        long  = rng.rolling(120).mean()
        df['S_comp_v1'] = (short / (long + 1e-9)).clip(0, 3)
    else:
        df['S_comp_v1'] = 0.0

    # --- Bootstrap signal (volatility proxy, non-directional)
    if 'high' in df and 'low' in df and 'close' in df:
        rng = (df['high'] - df['low']).abs()
        base = df['close'].abs().replace(0, 1e-9)
        df['S_volboot'] = (rng / base).rolling(20).mean()
    else:
        df['S_volboot'] = 0.0

    # --- EventScore v1 inputs (normalization)
    # normalize S_comp to [0..1] using robust percentiles
    if 'S_comp' in df:
        lo = df['S_comp'].quantile(0.05)
        hi = df['S_comp'].quantile(0.95)
        if hi > lo:
            df['S_comp_n'] = (df['S_comp'] - lo) / (hi - lo)
        else:
            df['S_comp_n'] = 0.0
        df['S_comp_n'] = df['S_comp_n'].clip(0, 1)
    # normalize S_ign to [0..1] using robust percentiles
    if 'S_ign' in df:
        lo = df['S_ign'].quantile(0.05)
        hi = df['S_ign'].quantile(0.95)
        if hi > lo:
            df['S_ign_n'] = (df['S_ign'] - lo) / (hi - lo)
        else:
            df['S_ign_n'] = 0.0
        df['S_ign_n'] = df['S_ign_n'].clip(0, 1)
    # normalize S_opp to [0..1] using robust percentiles
    if 'S_opp' in df:
        lo = df['S_opp'].quantile(0.05)
        hi = df['S_opp'].quantile(0.95)
        if hi > lo:
            df['S_opp_n'] = (df['S_opp'] - lo) / (hi - lo)
        else:
            df['S_opp_n'] = 0.0
        df['S_opp_n'] = df['S_opp_n'].clip(0, 1)
    # normalize persist to [0..1] using robust percentiles
    if 'persist' in df:
        lo = df['persist'].quantile(0.05)
        hi = df['persist'].quantile(0.95)
        if hi > lo:
            df['persist_n'] = (df['persist'] - lo) / (hi - lo)
        else:
            df['persist_n'] = 0.0
        df['persist_n'] = df['persist_n'].clip(0, 1)
    df = df.sort_values("timestamp").copy()

    df["range"] = (df["high"] - df["low"]) / (df["close"] + EPS)
    df["range_pct"] = df["range"].rolling(WINDOW).rank(pct=True)

    df["ret"] = df["close"].pct_change()
    df["velocity"] = df["ret"].rolling(3).sum()

    df["vol_z"] = zscore(df["volume"], WINDOW)

    df["range_expand"] = df["range"] / (df["range"].rolling(WINDOW).mean() + EPS)

    # ---- EventScore v1 (continuous, non-blocking)
    try:
        from engine.features.event_score_v1 import compute_eventscore_v1
        _es = compute_eventscore_v1(
            df,
            S_comp=df.get('S_comp_n', df.get('S_comp', 0.0)).iloc[-1],
            S_ign=df.get('S_ign_n', df.get('S_ign', 0.0)).iloc[-1],
            S_opp=df.get('S_opp_n', df.get('S_opp', 0.0)).iloc[-1],
            S_pers=df.get('persist_n', df.get('persist', 0.0)).iloc[-1],
            S_volacc=df.get('S_volboot', 0.0).iloc[-1],
            S_ema=None,
            htf_trend=None,
        )
        df['eventscore_v1'] = _es['eventscore']
    except Exception:
        df['eventscore_v1'] = 0.0
    return df

def score_regime_shift(df: pd.DataFrame) -> pd.DataFrame:
    df = compute_screener_features(df)

    # --- primitives ---
    is_compression = (df["range_pct"] < 0.2)
    is_ignition = (
        (df["velocity"].abs() > 0.01) &
        (df["vol_z"] > 2.0)
    )
    is_expansion = (df["range_expand"] > 2.0)

    # --- sequential logic ---
    comp_recent = (
        is_compression
        .rolling(SEQ_LOOKBACK)
        .max()
        .shift(1)
        .fillna(0)
        .astype(bool)
    )

    exp_future = (
        is_expansion
        .rolling(SEQ_LOOKFWD)
        .max()
        .shift(-SEQ_LOOKFWD)
        .fillna(0)
        .astype(bool)
    )

    df["S_comp"] = comp_recent.astype(int)
    df["S_ign"] = is_ignition.astype(int)
    df["S_exp"] = exp_future.astype(int)

    df["Score"] = (
        0.3 * df["S_comp"] +
        0.4 * df["S_ign"] +
        0.3 * df["S_exp"]
    )

    df["event_flag"] = (
        (df["S_comp"] == 1) &
        (df["S_ign"] == 1) &
        (df["S_exp"] == 1)
    ).astype(int)

    return df