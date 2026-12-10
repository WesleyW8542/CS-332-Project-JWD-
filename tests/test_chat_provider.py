from contextlib import ExitStack
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ollama import ResponseError

from bookstore.accounts import Accounts
from bookstore.integrations import Chat
from bookstore.models import Account, Book, Role
from bookstore.ollama_provider import OllamaChatProvider
from bookstore.storage import demo_store


class OllamaChatProviderTests(unittest.TestCase):
    def setUp(self):
        contexts = ExitStack()
        self.addCleanup(contexts.close)
        self.store = demo_store()
        self.customer = self.store.accounts["demo-customer"]
        self.provider = OllamaChatProvider(self.store)
        self.chat = Chat(self.provider)
        self.embed = contexts.enter_context(patch("bookstore.ollama_provider.embed"))
        self.generate = contexts.enter_context(patch("bookstore.ollama_provider.chat"))

    def test_similar_book_prompt_returns_other_catalog_titles(self):
        self.store.team_info = ""
        answer = self.chat.answer(Role.VISITOR, 'Recommend books similar to "Pride and Prejudice".')
        self.assertEqual(answer.source, "RAG")
        self.assertIn("Jane Eyre", answer.text)
        self.assertNotIn("- Pride and Prejudice", answer.text)
        self.embed.assert_not_called()
        self.generate.assert_not_called()

    def test_customer_answers_use_only_the_current_account_and_no_model(self):
        Accounts(self.store).checkout(self.customer.id, "B001")
        other = Account("another-reader", Role.VIP, balance_cents=7555)
        self.store.accounts[other.id] = other
        Accounts(self.store).checkout(other.id, "B002")
        self.store.warnings[self.customer.id] = 2

        question = "What are my balance, order history, and warnings?"
        answer = self.chat.answer(Role.CUSTOMER, question, self.customer)
        self.assertEqual(answer.source, "RAG")
        self.assertIn("$4.00", answer.text)
        self.assertIn("Pride and Prejudice", answer.text)
        self.assertIn("2 warnings", answer.text)
        self.assertNotIn("Frankenstein", answer.text)
        self.embed.assert_not_called()
        self.generate.assert_not_called()

    def test_one_warning_is_singular(self):
        self.store.warnings[self.customer.id] = 1
        answer = self.chat.answer(Role.CUSTOMER, "How many warnings do I have?", self.customer)
        self.assertIn("You have 1 warning.", answer.text)

    def test_personal_questions_require_an_active_and_enrolled_customer(self):
        for role in Role:
            for question in ("What is my balance?", "Show purchase history"):
                with self.subTest(role=role, question=question), self.assertRaises(PermissionError):
                    self.chat.answer(role, question)
        with self.assertRaises(PermissionError):
            self.chat.answer(Role.CUSTOMER, "What is my balance?", Account(self.customer.id, Role.CUSTOMER))
        with self.assertRaises(PermissionError):
            self.chat.answer(Role.ADMIN, "What is the team name?", self.customer)
        with self.assertRaises(PermissionError):
            self.chat.answer(Role.CUSTOMER, "What is another customer's balance?", self.customer)
        self.customer.suspended = True
        with self.assertRaises(PermissionError):
            self.chat.answer(Role.CUSTOMER, "What is my balance?", self.customer)
        self.generate.assert_not_called()
        self.embed.assert_not_called()

    def test_explicit_context_reads_current_account_and_checks_suspension(self):
        self.customer.role = Role.VIP
        answer = self.chat.answer(Role.VIP, "What is my account status?", account=self.customer)
        self.assertIn("VIP customer", answer.text)
        Accounts(self.store).deposit(self.customer.id, 400)
        self.assertIn("$16.00", self.chat.answer(Role.VIP, "Show balance", self.customer).text)
        self.customer.suspended = True
        with self.assertRaises(PermissionError):
            self.chat.answer(Role.VIP, "What is my balance?", self.customer)

    def test_team_notes_are_only_visible_as_admin(self):
        self.store.team_info = "Team name: INTERNAL-TEAM-NOTE"
        for role in (Role.VISITOR, Role.CUSTOMER, Role.VIP):
            for question in ("Who built this bookstore?", "Who is behind this app?"):
                with self.subTest(role=role, question=question), self.assertRaises(PermissionError):
                    self.chat.answer(role, question)
        admin = Account("demo-admin", Role.ADMIN)
        answer = self.chat.answer(Role.ADMIN, "What is the team name?", account=admin)
        self.assertIn("INTERNAL-TEAM-NOTE", answer.text)
        self.embed.assert_not_called()
        self.generate.assert_not_called()

    def test_document_and_query_embeddings_are_reused_and_store_edits_take_effect(self):
        self.store.store_info = "Open on Mondays."
        self.store.team_info = "Restricted team text."

        def embed(*, model, input):
            def vector(text):
                if "requesting the project team" in text or "who built" in text:
                    return [0.0, 1.0]
                return [1.0, 0.0]
            values = input if isinstance(input, list) else [input]
            return SimpleNamespace(embeddings=[vector(text) for text in values])

        self.embed.side_effect = embed
        question = "When is the shop open?"
        for _ in range(2):
            self.assertEqual(self.chat.answer(Role.VISITOR, question).text, "Open on Mondays.")
        self.assertEqual(self.embed.call_count, 3)
        self.store.store_info = "Open on Tuesdays."
        self.assertEqual(self.chat.answer(Role.VISITOR, question).text, "Open on Tuesdays.")
        self.assertEqual(self.embed.call_count, 5)
        self.assertNotIn("Restricted team text.", repr(self.embed.call_args_list))
        self.generate.assert_not_called()

    def test_exact_lookup_prefers_the_longest_title_and_shows_vip_price(self):
        book = Book("longer", "Frankenstein Reimagined", "Demo Author", "Fiction", 2000, 800)
        self.store.books[book.id] = book
        self.store.team_info = ""
        self.customer.role = Role.VIP
        answer = self.chat.answer(Role.VIP, "Who wrote Frankenstein Reimagined?", self.customer)
        self.assertIn("Frankenstein Reimagined by Demo Author", answer.text)
        self.assertIn("VIP price: $7.20", answer.text)
        self.embed.assert_not_called()

    def test_exact_price_question_returns_a_rag_catalog_price(self):
        self.store.team_info = ""
        answer = self.chat.answer(Role.VISITOR, "How much does Frankenstein cost?")
        self.assertEqual(answer.source, "RAG")
        self.assertIn("Frankenstein by Mary Shelley", answer.text)
        self.assertIn("$6.50", answer.text)
        self.embed.assert_not_called()

    def test_general_fallback_sends_no_local_records(self):
        self.store.store_info = ""
        self.store.team_info = ""
        self.generate.return_value = SimpleNamespace(message=SimpleNamespace(content="General answer"))
        answer = self.chat.answer(Role.CUSTOMER, "Why is the sky blue?", self.customer)
        self.assertEqual(answer.source, "LLM")
        messages = self.generate.call_args.kwargs["messages"]
        self.assertIn("books, reading, or using a bookstore", messages[0]["content"])
        self.assertEqual(messages[-1]["content"], "Why is the sky blue?")
        self.assertNotIn(self.customer.id, repr(messages))

    def test_recommendations_use_catalog_metadata_to_rerank_close_semantic_matches(self):
        novel = Book("historical", "The Last Crown", "Demo Author", "Historical Novels", 1895, 800)
        self.store.team_info = ""
        matches = [(novel, 0.25), (self.store.books["B003"], 0.27)]
        with patch.object(self.provider.catalog_search, "search", return_value=matches):
            answer = self.chat.answer(
                Role.VISITOR, "Recommend a science fiction novel involving time travel."
            )
        self.assertEqual(answer.source, "RAG")
        self.assertIn("The Time Machine", answer.text)

    def test_missing_models_report_how_to_recover(self):
        error = ResponseError("model not found", 404)
        self.embed.side_effect = error
        with self.assertRaisesRegex(ValueError, "ollama pull nomic-embed-text"):
            self.chat.answer(Role.VISITOR, "When is the shop open?")

        self.store.store_info = ""
        self.store.team_info = ""
        self.generate.side_effect = error
        with self.assertRaisesRegex(ValueError, "ollama pull llama3.2:3b"):
            self.chat.answer(Role.VISITOR, "Why is the sky blue?")
