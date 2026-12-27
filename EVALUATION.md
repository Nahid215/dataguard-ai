# Reproducible evaluation

## Dataset and experimental design

The included generator creates 600 synthetic transaction-like rows using NumPy's seeded random generator (seed 42). The evaluation adds missing or blank values, negative and out-of-range values, non-integer quantities, an unsupported category, three exact duplicate rows and three plausible but unusual numerical combinations. The final fixture contains 603 rows and five columns. There are 16 known rows containing rule/missingness/duplicate defects.

The evaluation checks known defect row IDs against the quality report and checks whether the three injected plausible anomaly candidates were flagged. Other Isolation Forest flags are unlabelled; the evaluation does not assume that they are false positives or true positives.

## Observed local results

| Metric | Observed result |
| --- | ---: |
| Records | 603 |
| Known quality-defect rows detected | 16 / 16 |
| Quality precision on this engineered fixture | 100% |
| Quality recall on this engineered fixture | 100% |
| Missing cells | 7 |
| Duplicate rows beyond first occurrence | 3 |
| Invalid cells (union of configured rule violations) | 17 |
| Injected plausible anomaly rows flagged | 3 / 3 |
| Total anomaly flags | 19 |
| Local automated tests passed | 14 / 14 |

The heuristic quality score was 99.62/100, reflecting the low affected-cell fraction despite the presence of defects. Runtime and exact model flags may vary with hardware and dependency versions. The result is a smoke test on fabricated data with known expected behavior; it is not an independent validation, an industry performance benchmark, or evidence of production adoption.

Reproduce using `python examples/evaluate.py`. The local execution output is included in `examples/evaluation.json`. A future evaluation should use appropriately licensed public data, compare against baseline detectors, report precision/recall with verified labels, and measure performance across dataset sizes.

## Reproducibility environment

Local run: Python 3.12.16, NumPy 2.3.5, pandas 2.2.3, scikit-learn 1.8.0, FastAPI 0.141.1.
