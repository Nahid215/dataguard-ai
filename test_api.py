import unittest
from fastapi.testclient import TestClient
from dataguard.api import app

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
    def test_dashboard_and_assets(self):
        self.assertEqual(self.client.get("/").status_code,200)
        self.assertEqual(self.client.get("/assets/app.js").status_code,200)
    def test_sample(self):
        r=self.client.get("/api/sample")
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["rows"],603)
        self.assertEqual(self.client.get("/api/sample.csv").status_code,200)
    def test_upload(self):
        r=self.client.post("/api/analyze",content=b"x,y\n1,2\n1,2\n",headers={"Content-Type":"text/csv"})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["metrics"]["duplicates"],1)
    def test_invalid_upload(self):
        r=self.client.post("/api/analyze",content=b"")
        self.assertEqual(r.status_code,400)
    def test_bad_rules(self):
        r=self.client.post("/api/analyze",content=b"x\n1\n",headers={"X-DataGuard-Rules":"[]"})
        self.assertEqual(r.status_code,400)

if __name__ == "__main__":
    unittest.main()
