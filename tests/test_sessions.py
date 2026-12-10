import unittest

from bookstore.__main__ import prepare_demo_accounts
from bookstore.accounts import Accounts
from bookstore.desktop import demo_account_label, demo_sign_in_accounts
from bookstore.models import Role
from bookstore.storage import demo_store


class DemoSessionTests(unittest.TestCase):
    def setUp(self):
        self.store = demo_store()
        self.accounts = prepare_demo_accounts(self.store)

    def test_all_demo_roles_share_one_store(self):
        self.assertEqual(self.accounts["demo-customer"].role, Role.CUSTOMER)
        self.assertEqual(self.accounts["demo-vip"].role, Role.VIP)
        self.assertEqual(self.accounts["demo-admin"].role, Role.ADMIN)
        self.assertTrue(self.accounts["demo-suspended"].suspended)
        self.assertTrue(set(self.accounts).issubset(self.store.accounts))

    def test_sign_in_menu_excludes_suspended_accounts(self):
        available = demo_sign_in_accounts(self.store)
        self.assertEqual(
            [account.id for account in available],
            ["demo-customer", "demo-vip", "demo-admin"],
        )

    def test_suspended_customer_can_be_reopened_after_role_switch(self):
        service = Accounts(self.store)
        service.checkout("demo-customer", "B001")
        service.checkout("demo-customer", "B001")
        self.assertTrue(self.accounts["demo-customer"].suspended)
        self.assertNotIn(
            "demo-customer", [account.id for account in demo_sign_in_accounts(self.store)]
        )

        service.reopen(self.accounts["demo-admin"], "demo-customer", 501)

        self.assertFalse(self.accounts["demo-customer"].suspended)
        self.assertIn(
            "demo-customer", [account.id for account in demo_sign_in_accounts(self.store)]
        )

    def test_labels_show_role_and_account(self):
        expected = {
            "demo-customer": "Registered customer (demo-customer)",
            "demo-vip": "VIP customer (demo-vip)",
            "demo-admin": "Super-user (demo-admin)",
        }
        for account_id, label in expected.items():
            with self.subTest(account=account_id):
                self.assertEqual(demo_account_label(self.accounts[account_id]), label)


if __name__ == "__main__":
    unittest.main()
