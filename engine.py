"""Deterministic quality checks, unsupervised anomaly detection, and drift diagnostics."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


def _number(value: Any) -> float | None:
    try:
        value = float(value)
        return round(value, 6) if math.isfinite(value) else None
    except (ValueError, TypeError):
        return None


def _numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)


def _issue(kind: str, severity: str, column: str | None, count: int, description: str) -> dict:
    return dict(type=kind, severity=severity, column=column, count=int(count), description=description)


def analyze(frame: pd.DataFrame, rules: dict | None = None, contamination: float = 0.03) -> dict:
    """Return aggregate metrics and zero-based row positions; never mutate input data.

    Quality score is a documented heuristic, not a probability or compliance certification.
    Anomaly flags are exploratory: they do not establish that a record is incorrect.
    """
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise ValueError("Supply a nonempty table with at least one row and column.")
    if frame.columns.duplicated().any():
        raise ValueError("Column names must be unique.")
    if not 0 < contamination <= 0.5:
        raise ValueError("contamination must be greater than zero and at most 0.5.")
    rules = {} if rules is None else rules
    if not isinstance(rules, dict) or not isinstance(rules.get("columns", {}), dict):
        raise ValueError("Rules must be an object with an optional 'columns' object.")
    df = frame.copy().reset_index(drop=True)
    df.columns = [str(c) for c in df.columns]
    df = df.replace(r"^\s*$", np.nan, regex=True).replace([np.inf, -np.inf], np.nan)
    n, p = df.shape
    missing = df.isna()
    dup = df.duplicated(keep="first")
    violations = pd.DataFrame(False, index=df.index, columns=df.columns)
    row_reasons: dict[int, list[str]] = {}
    issues: list[dict] = []
    columns: list[dict] = []
    schema = rules.get("columns", {})
    for col, rule in schema.items():
        if not isinstance(rule, dict):
            raise ValueError(f"Rules for {col!r} must be an object.")
        if "type" in rule and rule["type"] not in {"number", "integer"}:
            raise ValueError(f"Unsupported rule type for {col!r}. Use number or integer.")
        if "min" in rule and "max" in rule and float(rule["min"]) > float(rule["max"]):
            raise ValueError(f"Minimum exceeds maximum for {col!r}.")
        if "allowed" in rule and not isinstance(rule["allowed"], list):
            raise ValueError(f"Allowed values for {col!r} must be a list.")
        if col not in df:
            issues.append(_issue("missing_column", "high", col, n, "Configured column is absent."))
    for col in df.columns:
        s = df[col]
        rule = schema.get(col, {})
        miss_count = int(s.isna().sum())
        if miss_count:
            issues.append(_issue("missing", "high" if rule.get("required") else "medium", col, miss_count, "Missing or blank values."))
        nonnull = s.notna()
        numeric = _numeric(s)
        numeric_like = pd.api.types.is_numeric_dtype(s) or rule.get("type") in {"number", "integer"}
        cmask = pd.Series(False, index=df.index)
        checks: list[tuple[str, pd.Series, str]] = []
        if rule.get("required"):
            checks.append(("required", s.isna(), "Required value is missing."))
        if rule.get("type") in {"number", "integer"}:
            invalid = nonnull & numeric.isna()
            if rule["type"] == "integer":
                invalid |= numeric.notna() & (numeric % 1 != 0)
            checks.append(("type", invalid, f"Expected {rule['type']} value."))
        if "min" in rule or "max" in rule:
            invalid = nonnull & numeric.isna()
            if "min" in rule:
                invalid |= numeric < float(rule["min"])
            if "max" in rule:
                invalid |= numeric > float(rule["max"])
            checks.append(("range", invalid, "Value falls outside configured numeric bounds."))
        if "allowed" in rule:
            if not isinstance(rule["allowed"], list):
                raise ValueError(f"Allowed values for {col!r} must be a list.")
            checks.append(("allowed", nonnull & ~s.isin(rule["allowed"]), "Value is not in the allowed set."))
        if rule.get("unique"):
            checks.append(("unique", nonnull & s.duplicated(keep="first"), "Repeated value in a unique column."))
        for name, mask, desc in checks:
            mask = mask.fillna(False)
            cmask |= mask
            count = int(mask.sum())
            if count:
                issues.append(_issue(name, "high", col, count, desc))
                for i in np.flatnonzero(mask.to_numpy(dtype=bool)):
                    row_reasons.setdefault(int(i), []).append(f"{col}: {name}")
        violations[col] = cmask
        columns.append({
            "name": col, "dtype": str(s.dtype), "missing": miss_count,
            "missing_rate": round(miss_count / n, 4), "unique": int(s.nunique(dropna=True)),
            "invalid": int(cmask.sum()), "mean": _number(numeric.mean()) if numeric_like else None,
            "min": _number(numeric.min()) if numeric_like else None, "max": _number(numeric.max()) if numeric_like else None,
        })
    duplicate_count = int(dup.sum())
    if duplicate_count:
        issues.append(_issue("duplicate", "medium", None, duplicate_count, "Exact duplicate rows after the first occurrence."))
    for i in np.flatnonzero(dup.to_numpy()):
        row_reasons.setdefault(int(i), []).append("Duplicate row")
    quality_issue_rows = (missing.any(axis=1) | violations.any(axis=1) | dup)
    for i in np.flatnonzero(missing.any(axis=1).to_numpy()):
        row_reasons.setdefault(int(i), []).extend(f"{c}: missing" for c in df.columns if missing.at[i, c])
    # Avoid IDs (unique rule or name convention), constants, and columns with little numeric data.
    features = {}
    for c in df.columns:
        if schema.get(c, {}).get("unique") or c.lower() == "id" or c.lower().endswith("_id"):
            continue
        x = _numeric(df[c])
        if x.notna().mean() >= 0.8 and x.nunique() >= 2:
            features[c] = x
    anomaly_rows: list[dict] = []
    if n >= 20 and features:
        numeric_df = pd.DataFrame(features)
        matrix = numeric_df.fillna(numeric_df.median()).to_numpy(dtype=float)
        detector = IsolationForest(n_estimators=150, contamination=contamination, random_state=42, n_jobs=1)
        flags = detector.fit_predict(matrix)
        scores = -detector.decision_function(matrix)
        medians = numeric_df.median()
        robust_scale = (numeric_df - medians).abs().median() * 1.4826
        robust_scale = robust_scale.where(robust_scale > 1e-12, numeric_df.std()).replace(0, np.nan)
        deviation = ((numeric_df - medians).abs() / robust_scale).replace([np.inf, -np.inf], np.nan)
        for idx in np.flatnonzero(flags == -1):
            top = deviation.iloc[idx].dropna().sort_values(ascending=False).head(3)
            anomaly_rows.append({"row": int(idx), "score": _number(scores[idx]),
                                 "signals": [{"column": str(c), "robust_deviation": _number(v)} for c, v in top.items()]})
        anomaly_rows.sort(key=lambda r: r["score"], reverse=True)
        anomaly_status = "completed"
        if anomaly_rows:
            issues.append(_issue("anomaly", "review", None, len(anomaly_rows), "Unusual numeric patterns; review before treating them as errors."))
    else:
        anomaly_status = "skipped: requires at least 20 rows and a varying numeric feature"
    missing_rate = float(missing.to_numpy().mean())
    violation_rate = float(violations.to_numpy().mean())
    dup_rate = duplicate_count / n
    absent_fraction = sum(c not in df for c in schema) / max(len(schema), 1)
    score = round(max(0.0, 100 * (1 - 0.35 * missing_rate - 0.20 * dup_rate - 0.35 * violation_rate - 0.10 * absent_fraction)), 2)
    return {
        "version": "0.1.0", "rows": n, "column_count": p, "quality_score": score,
        "metrics": {"missing_cells": int(missing.to_numpy().sum()), "missing_rate": round(missing_rate, 6),
                    "duplicates": duplicate_count, "duplicate_rate": round(dup_rate, 6),
                    "invalid_cells": int(violations.to_numpy().sum()), "invalid_rate": round(violation_rate, 6),
                    "quality_issue_rows": int(quality_issue_rows.sum()), "anomalies": len(anomaly_rows),
                    "missing_schema_columns": sum(c not in df for c in schema)},
        "columns": columns, "issues": issues,
        "anomaly_detection": {"status": anomaly_status, "method": "Isolation Forest", "contamination": contamination, "features": list(features)},
        "anomalies": anomaly_rows,
        "flagged_rows": [{"row": i, "reasons": sorted(set(reasons))} for i, reasons in sorted(row_reasons.items())],
    }


def compare_drift(reference: pd.DataFrame, current: pd.DataFrame) -> dict:
    """Compare numeric distributions using baseline quantile-bin PSI.

    PSI is a diagnostic heuristic (0.1/0.25 review thresholds), not a hypothesis test.
    Missingness changes are reported separately; constant baseline columns are skipped.
    """
    if reference.empty or current.empty:
        raise ValueError("Both baseline and current data must be nonempty.")
    if reference.columns.duplicated().any() or current.columns.duplicated().any():
        raise ValueError("Column names must be unique.")
    results = []
    for c in reference.columns.intersection(current.columns):
        a, b = _numeric(reference[c]).dropna(), _numeric(current[c]).dropna()
        delta = float(current[c].isna().mean() - reference[c].isna().mean())
        if len(a) < 20 or len(b) < 20 or a.nunique() < 2:
            results.append({"column": str(c), "psi": None, "status": "insufficient numeric variation", "missing_rate_change": round(delta, 4)})
            continue
        boundaries = np.unique(np.quantile(a, np.linspace(0, 1, 11))[1:-1])
        edges = np.concatenate(([-np.inf], boundaries, [np.inf]))
        counts_a = np.histogram(a, bins=edges)[0] + 0.5
        counts_b = np.histogram(b, bins=edges)[0] + 0.5
        pa, pb = counts_a / counts_a.sum(), counts_b / counts_b.sum()
        psi = float(np.sum((pb - pa) * np.log(pb / pa)))
        results.append({"column": str(c), "psi": round(psi, 6), "status": "high" if psi >= .25 else "moderate" if psi >= .1 else "low", "missing_rate_change": round(delta, 4)})
    return {"baseline_rows": len(reference), "current_rows": len(current), "columns": results,
            "added_columns": [str(c) for c in current.columns.difference(reference.columns)],
            "removed_columns": [str(c) for c in reference.columns.difference(current.columns)]}
