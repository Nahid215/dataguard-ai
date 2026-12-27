"""Reproducible synthetic transaction-like dataset. No personal or proprietary data."""
from __future__ import annotations
import numpy as np
import pandas as pd

RULES = {"columns": {
    "transaction_id": {"required": True, "unique": True},
    "amount": {"required": True, "type": "number", "min": 0, "max": 5000},
    "processing_ms": {"type": "number", "min": 0, "max": 3000},
    "quantity": {"type": "integer", "min": 1, "max": 100},
    "region": {"required": True, "allowed": ["NA", "EU", "APAC", "MEA"]},
}}


def make_sample(n: int = 600, seed: int = 42, inject: bool = True) -> pd.DataFrame:
    if n < 100:
        raise ValueError("Synthetic dataset requires at least 100 rows.")
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"transaction_id": [f"TX-{i+1:06d}" for i in range(n)],
                       "amount": rng.lognormal(4.6, .55, n).round(2),
                       "processing_ms": rng.normal(240, 45, n).clip(15).round(1),
                       "quantity": rng.integers(1, 12, n).astype(float),
                       "region": rng.choice(["NA", "EU", "APAC", "MEA"], n)})
    if inject:
        df.loc[[4, 15, 26, 37], "amount"] = np.nan
        df.loc[[48, 59], "region"] = ""
        df.loc[[70, 71], "amount"] = [-20, 9000]
        df.loc[[72, 73], "processing_ms"] = [6000, -5]
        df.loc[[74, 75], "quantity"] = [2.5, 0]
        df.loc[76, "region"] = "UNKNOWN"
        df.loc[[80, 81, 82], ["amount", "processing_ms"]] = [[1800, 2200], [2100, 2650], [2400, 2700]]
        df = pd.concat([df, df.iloc[[2, 8, 15]]], ignore_index=True)
    return df
