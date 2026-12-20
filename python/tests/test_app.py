import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app


class PrototypeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        app.DB_FILE = Path(self.tmp.name) / "test.db"
        app.init_db()

    def tearDown(self):
        self.tmp.cleanup()

    def test_selects_orders_by_date_and_warehouse(self):
        orders = app.select_orders(app.load_orders(), "2026-12-14", "MAG01")
        self.assertEqual([o["order_id"] for o in orders], ["SO-1001", "SO-1002", "PO-2001"])

    def test_shortage_creates_missing_list_without_blocking(self):
        orders = {o["order_id"]: o for o in app.select_orders(app.load_orders(), "2026-12-14", "MAG01")}
        self.assertTrue(orders["SO-1001"]["ready"])
        self.assertTrue(orders["SO-1002"]["ready"])
        self.assertEqual(orders["SO-1002"]["available_lines"][0]["quantity"], 45)
        self.assertEqual(orders["SO-1002"]["missing_lines"][0]["quantity"], 5)
        self.assertTrue(orders["PO-2001"]["ready"])
        self.assertTrue(any("ubicazione" in w for w in orders["PO-2001"]["warnings"]))

    def test_transfer_is_idempotent(self):
        first = app.transfer_orders(["SO-1001"], "2026-12-14", "MAG01")
        second = app.transfer_orders(["SO-1001"], "2026-12-14", "MAG01")
        self.assertEqual(first["created"], ["SO-1001"])
        self.assertEqual(second["created"], [])
        self.assertIn("duplicato evitato", second["skipped"][0]["reason"])


if __name__ == "__main__":
    unittest.main()
