"""Evaluate injected data-quality defects and anomaly candidates on deterministic synthetic data."""
import json
import sys
from pathlib import Path
from time import perf_counter

# Permit execution from a fresh checkout without installation.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dataguard import analyze, compare_drift
from dataguard.sample import make_sample, RULES

df = make_sample()
start = perf_counter()
report = analyze(df, RULES)
runtime = perf_counter() - start
expected_quality = {4,15,26,37,48,59,70,71,72,73,74,75,76,600,601,602}
expected_anomaly = {80,81,82}
observed_quality = {item["row"] for item in report["flagged_rows"]}
observed_anomaly = {item["row"] for item in report["anomalies"]}
drift = compare_drift(make_sample(inject=False), df)
quality_tp = len(expected_quality & observed_quality)
results = {
    "dataset": "synthetic transactions (seed 42)",
    "rows": len(df),
    "quality_score": report["quality_score"],
    "metrics": report["metrics"],
    "known_quality_defects": len(expected_quality),
    "known_quality_detected": quality_tp,
    "quality_precision": quality_tp / max(1,len(observed_quality)),
    "quality_recall": quality_tp / len(expected_quality),
    "injected_plausible_anomaly_rows": sorted(expected_anomaly),
    "injected_anomaly_rows_flagged": sorted(expected_anomaly & observed_anomaly),
    "anomaly_flag_count": len(observed_anomaly),
    "runtime_seconds": round(runtime,3),
    "drift_diagnostics": drift,
    "limitations": "Synthetic fixture, not representative of real-world accuracy. Other anomaly flags are unlabelled; anomaly precision is not estimated."
}
print(json.dumps(results,indent=2,allow_nan=False))
