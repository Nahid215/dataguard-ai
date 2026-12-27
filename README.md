# DataGuard AI

**A local-first, explainable framework for tabular data quality monitoring and anomaly detection.**

DataGuard AI helps data engineers and analysts detect missing values, duplicate records, invalid data, distribution shifts, and unusual numerical patterns before they reach downstream reporting systems.

This repository is an initial working prototype (v0.1.0), not a production-grade monitoring service. It uses reproducible synthetic data and makes no claims of external adoption.

## Features

- Column profiling: missingness, distinct values, numeric summaries.
- Configurable validation: required values, numeric/integer types, ranges, allowed values and uniqueness.
- Deterministic duplicate detection and row-level validation explanations.
- Isolation Forest anomaly detection with robust feature-deviation signals for review.
- Numeric distribution drift diagnostics using Population Stability Index (PSI).
- Local web dashboard, JSON export, REST API and command-line interface.
- Reproducible sample dataset, tests, Dockerfile and GitHub Actions CI configuration.

## Quick start

Install Python 3.10 or later, then open a terminal in the repository directory:

```bash
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell (instead):
# .venv\Scripts\Activate.ps1
python -m pip install .
dataguard serve
```

Open **http://127.0.0.1:8000** in a browser. The dashboard loads built-in synthetic data automatically. Upload a CSV or download the sample and modify it. API documentation is available at **http://127.0.0.1:8000/docs**.

Alternatively, use Docker after building the image:

```bash
docker build -t dataguard-ai .
docker run --rm -p 127.0.0.1:8000:8000 dataguard-ai
```

## CLI

```bash
# Generate a JSON quality report using the sample validation schema.
dataguard analyze examples/sample.csv --rules examples/rules.json -o report.json

# CI data quality gate (exit code 2 when score falls below threshold).
dataguard analyze examples/sample.csv --rules examples/rules.json --fail-below 99.9 -o report.json

# Compare baseline and current numeric distributions.
dataguard drift examples/baseline.csv examples/sample.csv -o drift.json

# Generate a fresh synthetic dataset.
dataguard sample --output demo.csv --rules demo-rules.json
```

Every CLI command can also be invoked via `python -m dataguard`.

## Validation schema

Rules are optional. A missing configured column is reported as a schema issue regardless of whether its values would have been optional. Numeric bounds are inclusive. Duplicate uniqueness violations exclude the first occurrence. Blank strings and non-finite numbers count as missing. Numeric type and range checks treat nonnumeric nonblank values as invalid.

```json
{
  "columns": {
    "transaction_id": {"required": true, "unique": true},
    "amount": {"required": true, "type": "number", "min": 0, "max": 5000},
    "quantity": {"type": "integer", "min": 1, "max": 100},
    "region": {"allowed": ["NA", "EU", "APAC", "MEA"]}
  }
}
```

## Python API

```python
import pandas as pd
from dataguard import analyze, compare_drift

df = pd.DataFrame({"amount": [100, 150, None, -20]})
report = analyze(df, {"columns": {"amount": {"required": True, "min": 0}}})
print(report["quality_score"], report["issues"])
```

## REST API

| Method | Path | Description |
| --- | --- | --- |
| GET | / | Dashboard |
| GET | /api/health | Health check and version |
| GET | /api/sample | Synthetic dataset analysis |
| GET | /api/sample.csv | Sample CSV |
| POST | /api/analyze | Raw UTF-8 CSV request body |
| GET | /docs | Interactive API documentation |

```bash
curl -X POST 'http://127.0.0.1:8000/api/analyze?contamination=0.03' \
  -H 'Content-Type: text/csv' --data-binary @examples/sample.csv
```

Use the optional `X-DataGuard-Rules` header containing a compact JSON object (up to 8 KiB) to supply validation rules. The CLI accepts a JSON file directly. The drift command is currently CLI/Python-only.

## Architecture

```mermaid
flowchart LR
  A[CSV file] --> B[Bounded CSV parser]
  B --> C[DataFrame]
  C --> D[Rule validation and profiling]
  C --> E[Isolation Forest]
  C --> F[Baseline drift comparison]
  D --> G[Structured quality report]
  E --> G
  F --> H[Drift report]
  G --> I[Dashboard / API / CLI]
  H --> J[CLI / Python API]
```

## Methodology

**Quality score** is a heuristic in the 0–100 range:

`100 × max(0, 1 - 0.35M - 0.20D - 0.35V - 0.10S)`

where M is fraction of missing cells, D is fraction of exact duplicate rows beyond first occurrence, V is fraction of cells violating at least one configured rule, and S is fraction of configured columns absent. Some missing values also violate a required rule. The score can be high when a small set of important records has problems; inspect counts and the affected-row rate as well. It does not measure regulatory compliance or guarantee correctness.

**Anomalies:** the Isolation Forest detects unusual combinations of numeric features. Columns named ID or ending in _id, configured unique fields, and constant or insufficiently numeric columns are excluded. The model requires at least 20 rows. Missing entries are median-imputed for the model only; no input records are changed. The configured contamination controls the approximate expected proportion of flags. Robust deviations provide context, not causal explanations or model feature attributions. Anomaly flags are not deducted from the quality score because they are not confirmed errors.

**Drift:** baseline quantile bins and smoothed frequency ratios compute PSI. Indicative thresholds: below 0.10 low, 0.10–0.25 moderate, at least 0.25 high. Columns with fewer than 20 numeric observations or no baseline variation are skipped; missing-rate changes and schema differences are reported. Thresholds are heuristic, not significance tests.

Every reported row position is zero-based and excludes the CSV header.

## Tests and evaluation

```bash
python -m pip install httpx
python -m unittest discover -s tests -v
python examples/evaluate.py
```

See [docs/EVALUATION.md](docs/EVALUATION.md) for the evaluation design and observed local results. Synthetic tests do not establish accuracy on real enterprise data.

## Privacy and limitations

The service processes uploads in memory and does not intentionally persist data or send it to a third party. It is designed for a trusted local workstation. It has no authentication, encryption, multi-tenant isolation, background scheduling, or persistent monitoring. Do not expose it publicly or use regulated or confidential data without adding appropriate controls and reviewing the deployment environment. CSV limits are 10 MiB, 50,000 rows, and 100 columns. The sample is synthetic.

## Repository layout

```
dataguard/       Engine, parser, CLI, HTTP API, and web dashboard
examples/       Synthetic datasets, rules, evaluation script and reports
tests/          Engine and API tests
docs/           Evaluation and development notes
.github/        CI workflow
```

## Next steps

- Add explicit schema contracts with dates, string patterns and cross-column rules.
- Evaluate on permission-cleared public datasets and report limitations.
- Add categorical drift and optional time-series monitoring.
- Build authentication, persistent history, scheduling and alert delivery.
- Seek real user feedback and improve the implementation based on reproducible evidence.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). See [LICENSE](LICENSE) for licensing.
