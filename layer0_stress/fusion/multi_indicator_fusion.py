import pandas as pd

# ===============================
# CONFIG
# ===============================

TAU_S = 2          # persistence window
MIN_EVIDENCE = 2  # number of indicators required


# ===============================
# STEP 1: ALIGN INDICATORS
# ===============================

def align_indicators(indicator_outputs):
    """
    indicator_outputs: dict
        key   -> indicator name
        value -> DataFrame with columns:
                 ['date', 'stress_flag']

    Returns:
        DataFrame indexed by date with one column per indicator
    """

    dfs = []

    for name, df in indicator_outputs.items():
        tmp = df[["date", "stress_flag"]].copy()
        tmp = tmp.rename(columns={"stress_flag": name})
        tmp = tmp.set_index("date")
        dfs.append(tmp)

    aligned = pd.concat(dfs, axis=1)
    aligned = aligned.fillna(0)

    return aligned


# ===============================
# STEP 2: FUSE STRESS EVIDENCE
# ===============================

def fuse_stress(aligned_df):
    """
    Adds:
    - stress_evidence
    - confirmed_stress
    """

    df = aligned_df.copy()

    df["stress_evidence"] = df.sum(axis=1)
    df["confirmed_stress"] = (df["stress_evidence"] >= MIN_EVIDENCE).astype(int)

    return df


# ===============================
# STEP 3: APPLY PERSISTENCE
# ===============================

def apply_persistence(df):
    """
    Adds:
    - stress_state (final Layer 0 output)
    """

    df = df.copy()

    rolling = (
        df["confirmed_stress"]
        .rolling(window=TAU_S, min_periods=TAU_S)
        .sum()
    )

    df["stress_state"] = (rolling >= TAU_S).astype(int)

    return df


# ===============================
# FULL PIPELINE
# ===============================

def run_layer0_fusion(indicator_outputs):
    """
    indicator_outputs: dict of DataFrames
    """

    aligned = align_indicators(indicator_outputs)
    fused = fuse_stress(aligned)
    final = apply_persistence(fused)

    return final
