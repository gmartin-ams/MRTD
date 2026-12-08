"""Strict import and polarity pairing; descriptive comparisons only."""
import numpy as np
import pandas as pd

THRESHOLD_COLUMNS = ["run_id", "observer_id", "repeat", "slot", "bar_width_in", "orientation",
                     "spatial_frequency_cyc_mrad", "background_temp_c", "delta_k", "data_source", "config_id"]
PAIR_KEYS = [k for k in THRESHOLD_COLUMNS if k != "delta_k"]


def import_thresholds(file):
    df = pd.read_csv(file)
    missing = set(THRESHOLD_COLUMNS)-set(df.columns)
    if missing:
        raise ValueError("Missing columns: " + ", ".join(sorted(missing)))
    if df.empty:
        raise ValueError("The template has no observations yet.")
    df = df[THRESHOLD_COLUMNS].copy()
    if df.isna().any().any():
        raise ValueError("Threshold records cannot contain missing values.")
    for key in ["repeat", "slot", "bar_width_in", "spatial_frequency_cyc_mrad", "background_temp_c", "delta_k"]:
        df[key] = pd.to_numeric(df[key], errors="raise")
        if not np.isfinite(df[key]).all():
            raise ValueError(f"{key} must be finite.")
    if not ((df["slot"].between(1, 12)) & (df["slot"] % 1 == 0)).all():
        raise ValueError("Slots must be integers 1–12.")
    if not ((df["repeat"] >= 1) & (df["repeat"] % 1 == 0)).all():
        raise ValueError("Repeats must be positive integers.")
    if not df["orientation"].isin(["Vertical", "Horizontal"]).all():
        raise ValueError("Orientation must be Vertical or Horizontal.")
    if not df["data_source"].isin(["measured", "screen demonstration", "synthetic"]).all():
        raise ValueError("data_source must be measured, screen demonstration, or synthetic.")
    if not df["bar_width_in"].between(.0016, .2724).all() or not (df["spatial_frequency_cyc_mrad"] > 0).all():
        raise ValueError("Bar widths or spatial frequencies are outside allowed ranges.")
    if (df["delta_k"] == 0).any():
        raise ValueError("A threshold must have a nonzero signed contrast.")
    for key in ["run_id", "observer_id", "config_id"]:
        df[key] = df[key].astype(str).str.strip()
        if (df[key] == "").any():
            raise ValueError(f"{key} cannot be empty.")
    df["polarity"] = np.where(df.delta_k > 0, "positive_k", "negative_k")
    if df.duplicated(PAIR_KEYS + ["polarity"]).any():
        raise ValueError("Duplicate threshold for the same run/observer/repeat/slot/polarity. Increment repeat or run_id.")
    return df.drop(columns="polarity")


def pair_thresholds(df):
    if df.empty:
        return pd.DataFrame()
    rows = df.copy()
    rows["polarity"] = np.where(rows.delta_k > 0, "positive_k", "negative_k")
    if rows.duplicated(PAIR_KEYS + ["polarity"]).any():
        raise ValueError("Duplicate thresholds cannot be silently averaged.")
    out = rows.pivot(index=PAIR_KEYS, columns="polarity", values="delta_k").reset_index()
    for key in ["positive_k", "negative_k"]:
        if key not in out:
            out[key] = np.nan
    out["complete_pair"] = out[["positive_k", "negative_k"]].notna().all(axis=1)
    out["mrtd_k"] = ((out.positive_k.abs() + out.negative_k.abs()) / 2).where(out.complete_pair)
    return out


def timing_summary(df):
    rows = []
    for key in ["indexing_s", "presentation_s", "cycle_s", "trial_s", "thermal_s", "blind_hold_s", "response_time_s", "main_position_error_mm"]:
        if key in df:
            x = pd.to_numeric(df[key], errors="coerce").dropna()
            if len(x):
                rows.append(dict(metric=key, n=len(x), mean=x.mean(), sample_sd=x.std(), median=x.median(), p95=x.quantile(.95)))
    return pd.DataFrame(rows)


def import_atlas(file):
    df = pd.read_csv(file)
    required = ["indexing_s", "presentation_s", "cycle_s"]
    if df.empty or not set(required).issubset(df.columns):
        raise ValueError("Upload an ATLAS trial CSV with indexing_s, presentation_s, and cycle_s.")
    for key in required:
        df[key] = pd.to_numeric(df[key], errors="raise")
        if not np.isfinite(df[key]).all() or (df[key] < 0).any():
            raise ValueError(f"{key} must contain finite nonnegative durations.")
    if (df.cycle_s + 1e-7 < df.indexing_s + df.presentation_s).any():
        raise ValueError("cycle_s must include indexing_s and presentation_s.")
    return df


def sequence_stats(df):
    def entropy(values):
        p = values.value_counts(normalize=True)
        return float(-(p*np.log2(p)).sum())
    rows=[]
    for key in ["slot","orientation"]:
        v=df[key]
        transitions=pd.DataFrame({"previous":v.shift().iloc[1:],"next":v.iloc[1:]})
        conditional=sum(len(g)*entropy(g["next"]) for _,g in transitions.groupby("previous"))/len(transitions) if len(transitions) else np.nan
        rows.append(dict(variable=key,entropy_bits=entropy(v),next_given_previous_bits=conditional,
                         repeat_rate=float(v.iloc[1:].eq(v.shift().iloc[1:]).mean()) if len(v)>1 else np.nan,
                         majority_guess_rate=float(v.value_counts(normalize=True).max())))
    return pd.DataFrame(rows)
