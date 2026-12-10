import unittest

from bookstore.account_ui import dollars_text, minimum_reopen_cents, parse_amount, purchase_rows
from bookstore.models import Book, PurchaseRecord
from tests.helpers import make_store


class AmountTests(unittest.TestCase):
    def test_parses_dollars_and_cents(self):
        self.assertEqual(parse_amount("5"), 500)
        self.assertEqual(parse_amount(" 5.5 "), 550)
        self.assertEqual(parse_amount("$0.51"), 51)
        self.assertEqual(parse_amount("1234567.89"), 123456789)

    def test_rejects_invalid_or_non_positive_amounts(self):
        for entry in ("", "0", "0.00", "-5", "5.123", "abc", "1,000", "12345678"):
            self.assertIsNone(parse_amount(entry), entry)

    def test_formats_cents_for_an_entry_field(self):
        self.assertEqual(dollars_text(51), "0.51")
        self.assertEqual(dollars_text(1200), "12.00")


class ReopenMinimumTests(unittest.TestCase):
    def test_minimum_brings_balance_above_zero(self):
        self.assertEqual(minimum_reopen_cents(-50), 51)
        self.assertEqual(minimum_reopen_cents(0), 1)
        self.assertEqual(minimum_reopen_cents(-350), 351)


class PurchaseRowTests(unittest.TestCase):
    def test_lists_own_purchases_newest_first_with_fines(self):
        store = make_store(books=[
            Book("B001", "First Book", "A", "Fiction", 1900, 800),
            Book("B002", "Second Book", "B", "Fiction", 1901, 650),
        ])
        store.purchases = [
            PurchaseRecord("p1", "cust", "B001", "2026-12-01T12:00:00+00:00", 800, 0),
            PurchaseRecord("p2", "other", "B001", "2026-12-02T12:00:00+00:00", 800, 0),
            PurchaseRecord("p3", "cust", "B002", "2026-12-03T12:00:00+00:00", 650, 100),
            PurchaseRecord("p4", "cust", "GONE", "2026-12-04T12:00:00+00:00", 500, 0),
        ]
        rows = purchase_rows(store, "cust")
        self.assertEqual([row[1:] for row in rows], [
            ("GONE", "$5.00", ""),
            ("Second Book", "$6.50", "$1.00"),
            ("First Book", "$8.00", ""),
        ])
        self.assertTrue(all(len(row[0]) == 10 for row in rows))

    def test_no_purchases(self):
        self.assertEqual(purchase_rows(make_store(), "cust"), [])


if __name__ == "__main__":
    unittest.main()
