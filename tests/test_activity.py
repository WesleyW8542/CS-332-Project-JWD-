import sqlite3
import tempfile
import unittest
from pathlib import Path

from bookstore.accounts import Accounts
from bookstore.activity import Activity
from bookstore.storage import demo_store


class ActivityTests(unittest.TestCase):
    """Transactional persistence of account activity."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "activity.sqlite3"
        self.store = self.reload()

    def tearDown(self):
        self.directory.cleanup()

    def reload(self):
        store = demo_store()
        store.activity = Activity(self.path)
        store.activity.load(store)
        return store

    def test_committed_changes_survive_restart(self):
        with self.store.change_activity():
            Accounts(self.store).checkout("demo-customer", "B001")
        saved = self.reload()
        self.assertEqual(saved.accounts["demo-customer"].balance_cents, 400)
        self.assertEqual(saved.purchase_counts[("demo-customer", "B001")], 1)
        self.assertEqual(len(saved.purchases), 1)

    def test_failed_operation_rolls_back(self):
        customer = self.store.accounts["demo-customer"]
        with self.assertRaises(RuntimeError):
            with self.store.change_activity():
                customer.balance_cents = 0
                raise RuntimeError("boom")
        self.assertEqual(customer.balance_cents, 1200)
        self.assertIs(self.store.accounts["demo-customer"], customer)

    def test_stale_writer_is_rejected(self):
        other = self.reload()
        with other.change_activity():
            Accounts(other).deposit("demo-customer", 100)
        with self.assertRaises(sqlite3.OperationalError):
            with self.store.change_activity():
                Accounts(self.store).deposit("demo-customer", 100)
        self.assertEqual(self.store.accounts["demo-customer"].balance_cents, 1200)


if __name__ == "__main__":
    unittest.main()
