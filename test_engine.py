import json
import unittest
import numpy as np
import pandas as pd
from dataguard import analyze, compare_drift
from dataguard.io import read_csv_bytes
from dataguard.sample import make_sample, RULES


class EngineTests(unittest.TestCase):
    def test_known_quality_errors(self):
        df = pd.DataFrame({"id": [1, 2, 2, 3], "amount": [10, None, None, -5]})
        rules = {"columns": {"id": {"unique": True}, "amount": {"type":"number","required":True,"min":0}}}
        report = analyze(df, rules)
        self.assertEqual(report["metrics"]["missing_cells"], 2)
        self.assertEqual(report["metrics"]["duplicates"], 1)
        self.assertEqual(report["metrics"]["invalid_cells"], 4)
        self.assertEqual(report["metrics"]["quality_issue_rows"], 3)
        self.assertLess(report["quality_score"], 100)

    def test_clean_data(self):
        report = analyze(pd.DataFrame({"a": [1, 2, 3]}))
        self.assertEqual(report["quality_score"],100)
        self.assertEqual(report["metrics"]["quality_issue_rows"],0)
        self.assertEqual(report["metrics"]["anomalies"],0)

    def test_no_mutation_and_reproducible(self):
        df = make_sample()
        before = df.copy(deep=True)
        a = analyze(df,RULES)
        b = analyze(df,RULES)
        pd.testing.assert_frame_equal(df,before)
        self.assertEqual(a,b)
        json.dumps(a,allow_nan=False)

    def test_anomaly_detection(self):
        rng=np.random.default_rng(1)
        df=pd.DataFrame({"x": np.r_[rng.normal(0,1,199),1000]})
        result=analyze(df,contamination=.03)
        self.assertIn(199,{a["row"] for a in result["anomalies"]})

    def test_missing_schema_and_bad_types(self):
        r=analyze(pd.DataFrame({"x":["1","oops"]}),{"columns":{"x":{"type":"number"},"y":{"required":True}}})
        self.assertEqual(r["metrics"]["invalid_cells"],1)
        self.assertEqual(r["metrics"]["missing_schema_columns"],1)

    def test_reject_empty_bad_contamination(self):
        with self.assertRaises(ValueError): analyze(pd.DataFrame())
        with self.assertRaises(ValueError): analyze(pd.DataFrame({"x":[1]}),contamination=0)

    def test_drift(self):
        baseline=pd.DataFrame({"x":np.arange(100)})
        same=compare_drift(baseline,baseline)
        shifted=compare_drift(baseline,baseline+100)
        self.assertAlmostEqual(same["columns"][0]["psi"],0)
        self.assertEqual(shifted["columns"][0]["status"],"high")

    def test_csv_preserves_na_region(self):
        df=read_csv_bytes(b"region,amount\nNA,10\nEU,\n")
        self.assertEqual(df.loc[0,"region"],"NA")
        self.assertTrue(pd.isna(df.loc[1,"amount"]))

    def test_csv_reject_duplicate_header(self):
        with self.assertRaises(ValueError): read_csv_bytes(b"a,a\n1,2\n")

if __name__ == "__main__":
    unittest.main()
