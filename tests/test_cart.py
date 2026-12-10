import unittest

from bookstore.cart import Cart
from bookstore.models import Account, Book, Role
from tests.helpers import make_store


class CartTests(unittest.TestCase):
    def setUp(self):
        self.customer = Account("customer", Role.CUSTOMER, balance_cents=5000)
        self.vip = Account("vip", Role.VIP, balance_cents=5000)
        books = [
            Book("B001", "First", "A", "Fiction", 2000, 800),
            Book("B002", "Second", "B", "Fiction", 2001, 500),
            Book("FREE", "Free", "C", "Fiction", 2002, 0, source_url="https://example.com"),
        ]
        self.store = make_store(books=books, accounts=[self.customer, self.vip])
        self.cart = Cart(self.store)

    def test_add_list_remove_and_prevent_duplicates(self):
        self.cart.add(self.customer, "B001")
        self.assertEqual([book.id for book in self.cart.items("customer")], ["B001"])
        self.assertTrue(self.cart.contains("customer", "B001"))
        with self.assertRaises(ValueError):
            self.cart.add(self.customer, "B001")
        self.cart.remove(self.customer, "B001")
        self.assertEqual(self.cart.items("customer"), [])

    def test_cart_total_uses_vip_discount(self):
        self.cart.add(self.vip, "B001")
        self.cart.add(self.vip, "B002")
        self.assertEqual(self.cart.total_cents(self.vip), 720 + 450)

    def test_free_unknown_and_inactive_accounts_are_rejected(self):
        with self.assertRaises(ValueError):
            self.cart.add(self.customer, "FREE")
        with self.assertRaises(ValueError):
            self.cart.add(self.customer, "MISSING")
        self.customer.suspended = True
        with self.assertRaises(PermissionError):
            self.cart.add(self.customer, "B001")
        with self.assertRaises(PermissionError):
            self.cart.add(Account("visitor", Role.VISITOR), "B001")

    def test_carts_are_separate_for_each_account(self):
        self.cart.add(self.customer, "B001")
        self.cart.add(self.vip, "B002")
        self.assertEqual([book.id for book in self.cart.items("customer")], ["B001"])
        self.assertEqual([book.id for book in self.cart.items("vip")], ["B002"])


if __name__ == "__main__":
    unittest.main()
