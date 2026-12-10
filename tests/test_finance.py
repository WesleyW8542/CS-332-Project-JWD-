import unittest

from bookstore.accounts import Accounts
from bookstore.finance import build_report, format_report, is_finance_question, money
from bookstore.models import Account, Book, Role
from tests.helpers import admin, make_store


def store_with_sales():
    books = [
        Book("B001", "Alpha", "A", "Fiction", 1900, 800),
        Book("B002", "Beta", "B", "Fiction", 1900, 500),
    ]
    rich = Account("rich", Role.CUSTOMER, balance_cents=10_000)
    poor = Account("poor", Role.CUSTOMER, balance_cents=100)
    vip = Account("vip", Role.VIP, balance_cents=10_000)
    store = make_store(books=books, accounts=[rich, poor, vip])
    accounts = Accounts(store)
    accounts.checkout("rich", "B001")
    accounts.checkout("rich", "B002")
    accounts.checkout("poor", "B002")
    accounts.checkout("vip", "B001")
    return store


class FinanceReportTests(unittest.TestCase):
    def test_totals(self):
        report = build_report(store_with_sales(), admin())
        self.assertEqual(report.purchase_count, 4)
        self.assertEqual(report.revenue_cents, 800 + 500 + 500 + 720)
        self.assertEqual(report.fines_cents, 100)
        self.assertEqual(report.total_income_cents, report.revenue_cents + 100)

    def test_accounts_summary(self):
        report = build_report(store_with_sales(), admin())
        self.assertEqual(report.customer_count, 3)
        self.assertEqual(report.vip_count, 1)
        self.assertEqual(report.suspended_ids, ("poor",))

    def test_top_sellers_ordered_by_count_then_id(self):
        report = build_report(store_with_sales(), admin())
        self.assertEqual(report.top_sellers, (("Alpha", 2), ("Beta", 2)))

    def test_empty_store(self):
        report = build_report(make_store(), admin())
        self.assertEqual(report.revenue_cents, 0)
        self.assertIn("no purchases yet", format_report(report))
        self.assertIn("Suspended accounts: none", format_report(report))

    def test_only_active_admin_can_view(self):
        store = store_with_sales()
        for actor in (store.accounts["rich"], store.accounts["vip"], Account("v", Role.VISITOR),
                      Account("root", Role.ADMIN, suspended=True)):
            with self.assertRaises(PermissionError):
                build_report(store, actor)

    def test_formatting(self):
        text = format_report(build_report(store_with_sales(), admin()))
        self.assertIn("Total income: $26.20", text)
        self.assertIn("Book revenue: $25.20", text)
        self.assertIn("Fines collected: $1.00", text)
        self.assertEqual(money(-5), "-$0.05")

    def test_question_detection(self):
        self.assertTrue(is_finance_question("What is our total revenue?"))
        self.assertTrue(is_finance_question("show me the FINANCE report"))
        self.assertFalse(is_finance_question("Recommend a mystery novel"))

    def test_public_policy_questions_are_not_finance_questions(self):
        for question in (
            "What is the fine if my balance is too low?",
            "How do I add money to my account?",
            "What is my balance?",
            "Recommend your best sellers",
            "Do you sell Moby-Dick?",
            "How does a customer become a VIP?",
        ):
            with self.subTest(question=question):
                self.assertFalse(is_finance_question(question))

    def test_finance_phrasings_are_detected(self):
        for question in (
            "What's the store's revenue?",
            "Show total sales",
            "Give me the financial report",
            "How much did we collect in fines collected this month?",
            "Are we making a profit?",
        ):
            with self.subTest(question=question):
                self.assertTrue(is_finance_question(question))


if __name__ == "__main__":
    unittest.main()
