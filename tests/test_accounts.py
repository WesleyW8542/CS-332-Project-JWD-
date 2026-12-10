import unittest

from bookstore import money
from bookstore.accounts import Accounts
from bookstore.models import Account, Book, Role
from bookstore.reviews import Reviews
from tests.helpers import admin, make_store


def store_with(balance=10_000, role=Role.CUSTOMER, price=800, **account_fields):
    book = Book("B001", "Test Book", "A. Author", "Fiction", 1900, price)
    customer = Account("cust", role, balance_cents=balance, **account_fields)
    store = make_store(books=[book], accounts=[customer])
    return store, Accounts(store), customer


class CheckoutTests(unittest.TestCase):
    def test_purchase_deducts_price_without_fine(self):
        _, accounts, customer = store_with(balance=1000)
        result = accounts.checkout("cust", "B001")
        self.assertEqual(result.fine_cents, 0)
        self.assertEqual(customer.balance_cents, 200)
        self.assertFalse(customer.suspended)

    def test_exact_balance_is_not_fined_or_suspended(self):
        _, accounts, customer = store_with(balance=800)
        result = accounts.checkout("cust", "B001")
        self.assertEqual(result.fine_cents, 0)
        self.assertEqual(customer.balance_cents, 0)
        self.assertFalse(customer.suspended)

    def test_insufficient_balance_adds_one_dollar_fine_and_suspends(self):
        _, accounts, customer = store_with(balance=500)
        result = accounts.checkout("cust", "B001")
        self.assertEqual(result.fine_cents, 100)
        self.assertEqual(customer.balance_cents, 500 - 800 - 100)
        self.assertTrue(customer.suspended)

    def test_suspended_account_cannot_purchase_or_deposit(self):
        _, accounts, _ = store_with(balance=-50, suspended=True)
        with self.assertRaises(PermissionError):
            accounts.checkout("cust", "B001")
        with self.assertRaises(PermissionError):
            accounts.deposit("cust", 1000)

    def test_vip_gets_ten_percent_discount(self):
        _, accounts, customer = store_with(balance=1000, role=Role.VIP)
        result = accounts.checkout("cust", "B001")
        self.assertEqual(result.total_cents, 720)
        self.assertEqual(customer.balance_cents, 280)

    def test_discount_rounds_half_up(self):
        self.assertEqual(Accounts.purchase_price(505, Role.VIP), 455)
        self.assertEqual(Accounts.purchase_price(505, Role.CUSTOMER), 505)

    def test_free_ebook_cannot_be_bought(self):
        store, accounts, _ = store_with()
        store.books["G1"] = Book("G1", "Free", "X", "Fiction", 1900, 0, source_url="http://x")
        with self.assertRaises(ValueError):
            accounts.checkout("cust", "G1")

    def test_priced_gutenberg_title_can_be_bought(self):
        store, accounts, customer = store_with(balance=1000)
        store.books["PG-1"] = Book(
            "PG-1", "Priced source book", "X", "Fiction", 1900, 499,
            source_url="https://www.gutenberg.org/ebooks/1",
        )
        result = accounts.checkout("cust", "PG-1")
        self.assertEqual(result.total_cents, 499)
        self.assertEqual(customer.balance_cents, 501)

    def test_purchase_is_recorded(self):
        store, accounts, _ = store_with()
        accounts.checkout("cust", "B001")
        self.assertEqual(len(store.purchases), 1)
        self.assertEqual(store.purchase_counts[("cust", "B001")], 1)


class PromotionTests(unittest.TestCase):
    def test_three_purchases_stay_registered_customer(self):
        _, accounts, customer = store_with(balance=100_000)
        for _ in range(3):
            accounts.checkout("cust", "B001")
        self.assertIs(customer.role, Role.CUSTOMER)

    def test_fourth_purchase_promotes_to_vip(self):
        _, accounts, customer = store_with(balance=100_000)
        for _ in range(4):
            accounts.checkout("cust", "B001")
        self.assertIs(customer.role, Role.VIP)

    def test_exactly_200_dollars_does_not_promote(self):
        _, accounts, customer = store_with(balance=100_000, price=20_000)
        accounts.checkout("cust", "B001")
        self.assertIs(customer.role, Role.CUSTOMER)

    def test_over_200_dollars_promotes(self):
        store, accounts, customer = store_with(balance=100_000, price=20_000)
        store.books["B002"] = Book("B002", "Extra", "A", "Fiction", 1900, 1)
        accounts.checkout("cust", "B001")
        accounts.checkout("cust", "B002")
        self.assertIs(customer.role, Role.VIP)


class WarningPromotionTests(unittest.TestCase):
    def test_two_warnings_do_not_block_promotion(self):
        store, accounts, customer = store_with(balance=100_000)
        store.warnings["cust"] = 2
        for _ in range(4):
            accounts.checkout("cust", "B001")
        self.assertIs(customer.role, Role.VIP)

    def test_more_than_two_warnings_block_promotion(self):
        store, accounts, customer = store_with(balance=100_000)
        store.warnings["cust"] = 3
        for _ in range(5):
            accounts.checkout("cust", "B001")
        self.assertIs(customer.role, Role.CUSTOMER)
        self.assertEqual(customer.purchases, 5)

    def test_demoted_vip_with_high_spend_stays_regular_after_a_purchase(self):
        store, accounts, customer = store_with(
            balance=100_000, role=Role.VIP, purchases=10, spent_cents=50_000
        )
        store.taboo_terms = {"bad", "ugly", "awful", "worst"}
        reviews = Reviews(store)
        for _ in range(3):
            with self.assertRaises(ValueError):
                reviews.submit("cust", "B001", 1, "bad ugly awful worst")
        self.assertIs(customer.role, Role.CUSTOMER)
        accounts.checkout("cust", "B001")
        self.assertIs(customer.role, Role.CUSTOMER)


class ReopenTests(unittest.TestCase):
    def test_admin_reopens_with_positive_balance(self):
        _, accounts, customer = store_with(balance=-100, suspended=True)
        balance = accounts.reopen(admin(), "cust", 500)
        self.assertEqual(balance, 400)
        self.assertFalse(customer.suspended)
        self.assertIs(customer.role, Role.CUSTOMER)

    def test_deposit_must_make_balance_positive(self):
        _, accounts, customer = store_with(balance=-100, suspended=True)
        with self.assertRaises(ValueError):
            accounts.reopen(admin(), "cust", 100)
        self.assertTrue(customer.suspended)

    def test_only_admin_can_reopen(self):
        _, accounts, customer = store_with(balance=-100, suspended=True)
        with self.assertRaises(PermissionError):
            accounts.reopen(customer, "cust", 500)

    def test_cannot_reopen_active_account(self):
        _, accounts, _ = store_with()
        with self.assertRaises(ValueError):
            accounts.reopen(admin(), "cust", 500)

    def test_deposit_rejects_non_positive_amounts(self):
        _, accounts, _ = store_with()
        for amount in (0, -5):
            with self.assertRaises(ValueError):
                accounts.deposit("cust", amount)



class MoneyTests(unittest.TestCase):
    def test_formats_cents(self):
        self.assertEqual(money(0), "$0.00")
        self.assertEqual(money(123_456), "$1,234.56")
        self.assertEqual(money(-350), "-$3.50")


if __name__ == "__main__":
    unittest.main()
