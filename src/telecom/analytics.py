"""Validate sessions, aggregate user metrics, and fit reproducible segments."""

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

MEASURES = (
    "duration_ms",
    "traffic_bytes",
    "rtt_ms",
    "retransmit_bytes",
    "throughput_kbps",
)
REQUIRED = ("user_id", *MEASURES, "handset")
ENGAGEMENT = ("sessions", "duration_seconds", "traffic_bytes")
EXPERIENCE = ("mean_rtt_ms", "mean_retransmit_bytes", "mean_throughput_kbps")

ORIGINAL_COLUMNS = {
    "user_id": ("MSISDN/Number",),
    "duration_ms": ("Dur. (ms)",),
    "traffic_bytes": ("Total UL (Bytes)", "Total DL (Bytes)"),
    "rtt_ms": ("Avg RTT UL (ms)", "Avg RTT DL (ms)"),
    "retransmit_bytes": ("TCP UL Retrans. Vol (Bytes)", "TCP DL Retrans. Vol (Bytes)"),
    "throughput_kbps": ("Avg Bearer TP UL (kbps)", "Avg Bearer TP DL (kbps)"),
    "handset": ("Handset Type",),
}


def normalize_extract(frame: pd.DataFrame) -> pd.DataFrame:
    """Map the original provider extract to the canonical session schema."""
    if "MSISDN/Number" not in frame:
        return frame
    missing = set().union(*ORIGINAL_COLUMNS.values()) - set(frame.columns)
    if missing:
        raise ValueError(f"missing columns: {', '.join(sorted(missing))}")
    columns = {}
    for name, source in ORIGINAL_COLUMNS.items():
        if len(source) == 1:
            columns[name] = frame[source[0]]
        else:
            pair = frame[list(source)].apply(pd.to_numeric, errors="coerce")
            columns[name] = pair.where(pair.ge(0)).sum(axis=1, min_count=len(source))
    return pd.DataFrame(columns)


def clean(frame: pd.DataFrame, *, clip_quantile: float = 0.99) -> pd.DataFrame:
    """Drop unidentified sessions, fill missing metrics, and cap extreme values."""
    if not 0 < clip_quantile <= 1:
        raise ValueError("clip_quantile must be in (0, 1]")
    frame = normalize_extract(frame)
    missing = set(REQUIRED) - set(frame.columns)
    if missing:
        raise ValueError(f"missing columns: {', '.join(sorted(missing))}")
    data = frame.loc[:, list(REQUIRED)].copy()
    data["user_id"] = data["user_id"].astype("string").str.strip()
    data = data.loc[data["user_id"].fillna("").ne("")].copy()
    if data.empty:
        raise ValueError("no identified sessions")
    for name in MEASURES:
        values = (
            pd.to_numeric(data[name], errors="coerce")
            .astype(float)
            .replace([np.inf, -np.inf], np.nan)
        )
        values = values.where(values.ge(0))
        if values.notna().sum() == 0:
            raise ValueError(f"no valid observations for {name}")
        data[name] = values.fillna(values.median()).clip(
            upper=values.quantile(clip_quantile)
        )
    handset = data["handset"].astype("string").str.strip().fillna("")
    data["handset"] = handset.replace("", "Unknown")
    return data


def _handset(values: pd.Series) -> str:
    known = values[values != "Unknown"]
    return str(known.mode().iloc[0]) if not known.empty else "Unknown"


def aggregate(sessions: pd.DataFrame) -> pd.DataFrame:
    """Produce one row per identified user."""
    users = sessions.groupby("user_id", sort=True).agg(
        sessions=("duration_ms", "size"),
        duration_seconds=("duration_ms", "sum"),
        traffic_bytes=("traffic_bytes", "sum"),
        mean_rtt_ms=("rtt_ms", "mean"),
        mean_retransmit_bytes=("retransmit_bytes", "mean"),
        mean_throughput_kbps=("throughput_kbps", "mean"),
        handset=("handset", _handset),
    )
    users["duration_seconds"] /= 1000
    return users.reset_index()


def _cluster(frame: pd.DataFrame, fields: tuple[str, ...], directions: list[int]):
    features = StandardScaler().fit_transform(frame[list(fields)]) * directions
    count = min(3, len(np.unique(features, axis=0)))
    model = KMeans(n_clusters=count, n_init=10, random_state=42).fit(features)
    centers = model.cluster_centers_
    order = np.lexsort(
        tuple(centers[:, i] for i in reversed(range(3))) + (centers.mean(axis=1),)
    )
    rank = np.empty(count, dtype=int)
    rank[order] = np.arange(count)
    distance = np.linalg.norm(features - centers[order[0]], axis=1)
    return rank[model.labels_], distance


def segment(users: pd.DataFrame) -> pd.DataFrame:
    """Rank engagement and experience clusters from weakest to strongest."""
    ordered = users.sort_values("user_id").reset_index(drop=True).copy()
    ordered["engagement_segment"], ordered["engagement_distance"] = _cluster(
        ordered, ENGAGEMENT, [1, 1, 1]
    )
    ordered["experience_segment"], ordered["experience_distance"] = _cluster(
        ordered, EXPERIENCE, [-1, -1, 1]
    )
    ordered["satisfaction_proxy"] = (
        ordered["engagement_distance"] + ordered["experience_distance"]
    ) / 2
    return ordered
