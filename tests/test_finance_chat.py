from contextlib import ExitStack
import unittest
from unittest.mock import patch

from bookstore.accounts import Accounts
from bookstore.integrations import Chat
from bookstore.models import Account, Role
from bookstore.ollama_provider import OllamaChatProvider
from bookstore.storage import demo_store

QUESTIONS = (
    "Show me the finance report",
    "What is the store's total revenue?",
    "How much profit are we making?",
)


class FinanceChatTests(unittest.TestCase):
    def setUp(self):
        contexts = ExitStack()
        self.addCleanup(contexts.close)
        self.store = demo_store()
        self.customer = self.store.accounts["demo-customer"]
        self.admin = Account("demo-admin", Role.ADMIN)
        Accounts(self.store).checkout(self.customer.id, "B001")
        self.chat = Chat(OllamaChatProvider(self.store))
        self.embed = contexts.enter_context(patch("bookstore.ollama_provider.embed"))
        self.generate = contexts.enter_context(patch("bookstore.ollama_provider.chat"))

    def test_admin_gets_the_report_without_calling_a_model(self):
        for question in QUESTIONS:
            with self.subTest(question=question):
                answer = self.chat.answer(Role.ADMIN, question, self.admin)
                self.assertEqual(answer.source, "RAG")
                self.assertIn("Finance report", answer.text)
                self.assertIn("Book revenue: $8.00", answer.text)
                self.assertIn("Purchases: 1", answer.text)
        self.embed.assert_not_called()
        self.generate.assert_not_called()

    def test_admin_without_an_account_object_still_gets_the_report(self):
        answer = self.chat.answer(Role.ADMIN, "Show me the finance report")
        self.assertIn("Finance report", answer.text)

    def test_other_roles_are_refused_before_any_model_call(self):
        for role, account in (
            (Role.VISITOR, None),
            (Role.CUSTOMER, self.customer),
            (Role.VIP, Account("vip", Role.VIP)),
        ):
            for question in QUESTIONS:
                with self.subTest(role=role, question=question):
                    with self.assertRaises(PermissionError):
                        self.chat.answer(role, question, account)
        self.embed.assert_not_called()
        self.generate.assert_not_called()

    def test_suspended_admin_is_refused(self):
        self.admin.suspended = True
        with self.assertRaises(PermissionError):
            self.chat.answer(Role.ADMIN, "Show me the finance report", self.admin)

    def test_report_does_not_leak_other_questions_data_to_customers(self):
        answer = self.chat.answer(Role.CUSTOMER, "What is my balance?", self.customer)
        self.assertNotIn("Finance report", answer.text)


if __name__ == "__main__":
    unittest.main()
