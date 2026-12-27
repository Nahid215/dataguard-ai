"""DataGuard AI: tabular data quality and anomaly monitoring."""
__version__ = "0.1.0"
from .engine import analyze, compare_drift
__all__ = ["analyze", "compare_drift"]
