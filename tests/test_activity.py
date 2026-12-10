import sqlite3
import tempfile
import unittest
from pathlib import Path

from bookstore.accounts import Accounts
from bookstore.activity import Activity
from bookstore.cart import Cart
from bookstore.integrations import PasswordAuthentication
from bookstore.models import Account, Role
from bookstore.moderation import ADDED_TABOO_TERMS_V2, DEFAULT_TABOO_TERMS
from bookstore.passwords import set_account_password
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

    def test_new_suspended_account_survives_restart_and_can_be_reopened(self):
        with self.store.change_activity():
            self.store.accounts["new-customer"] = Account(
                "new-customer", Role.CUSTOMER, balance_cents=500
            )
            self.store.accounts["root"] = Account("root", Role.ADMIN)
            Accounts(self.store).checkout("new-customer", "B001")

        suspended = self.reload()
        self.assertTrue(suspended.accounts["new-customer"].suspended)
        self.assertEqual(suspended.accounts["new-customer"].balance_cents, -400)

        with suspended.change_activity():
            Accounts(suspended).reopen(
                suspended.accounts["root"], "new-customer", 401
            )

        reopened = self.reload()
        self.assertFalse(reopened.accounts["new-customer"].suspended)
        self.assertEqual(reopened.accounts["new-customer"].balance_cents, 1)
        self.assertEqual(reopened.accounts["new-customer"].role, Role.CUSTOMER)

    def test_password_hash_survives_restart(self):
        set_account_password(self.store, "demo-customer", "saved password")
        saved = self.reload()
        account = PasswordAuthentication(saved).sign_in("demo-customer", "saved password")
        self.assertEqual(account.id, "demo-customer")

    def test_legacy_empty_prohibited_words_receive_defaults(self):
        legacy = Activity.snapshot(self.store)
        legacy.pop("taboo_policy_version")
        legacy["taboo"] = []
        Activity.restore(self.store, legacy)
        self.assertEqual(self.store.taboo_terms, set(DEFAULT_TABOO_TERMS))

    def test_version_one_list_receives_only_new_version_two_words(self):
        version_one = Activity.snapshot(self.store)
        version_one.pop("taboo_policy_version")
        version_one["taboo_initialized"] = True
        version_one["taboo"] = ["bad"]
        Activity.restore(self.store, version_one)
        self.assertEqual(self.store.taboo_terms, {"bad"} | set(ADDED_TABOO_TERMS_V2))

    def test_admin_can_save_an_intentionally_empty_prohibited_word_list(self):
        with self.store.change_activity():
            self.store.taboo_terms.clear()
        self.assertEqual(self.reload().taboo_terms, set())

    def test_customer_cart_survives_restart(self):
        with self.store.change_activity():
            Cart(self.store).add(self.store.accounts["demo-customer"], "B001")
        saved = self.reload()
        self.assertEqual([book.id for book in Cart(saved).items("demo-customer")], ["B001"])


if __name__ == "__main__":
    unittest.main()
