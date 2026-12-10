import unittest

from bookstore.integrations import Chat
from bookstore.models import Role


class FakeProvider:
    """Stands in for OllamaChatProvider so no Ollama server is needed."""

    def __init__(self, local=None, denied=False, error=None):
        self.local = local
        self.denied = denied
        self.error = error
        self.calls = []

    def authorize(self, role, question):
        self.calls.append(("authorize", role, question))
        if self.denied:
            raise PermissionError("Only the super-user may access team information.")

    def retrieve(self, role, question):
        self.calls.append(("retrieve", role, question))
        return self.local

    def generate(self, role, question):
        self.calls.append(("generate", role, question))
        if self.error:
            raise self.error
        return "general answer"


class ChatAnswerTests(unittest.TestCase):
    def test_blank_questions_are_rejected_before_reaching_the_provider(self):
        provider = FakeProvider()
        chat = Chat(provider)
        for question in ("", "   ", "\n\t"):
            with self.subTest(question=repr(question)):
                with self.assertRaises(ValueError):
                    chat.answer(Role.CUSTOMER, question)
        self.assertEqual(provider.calls, [])

    def test_question_is_trimmed_and_role_is_passed_through(self):
        provider = FakeProvider(local="found")
        Chat(provider).answer(Role.VIP, "  What is the discount?  ")
        self.assertEqual(
            provider.calls[0],
            ("authorize", Role.VIP, "What is the discount?"),
        )
        self.assertEqual(
            provider.calls[1],
            ("retrieve", Role.VIP, "What is the discount?"),
        )

    def test_local_material_is_labelled_rag_and_skips_the_llm(self):
        provider = FakeProvider(local="VIP customers receive 10 percent off.")
        answer = Chat(provider).answer(Role.CUSTOMER, "VIP discount?")
        self.assertEqual(answer.source, "RAG")
        self.assertEqual(answer.text, "VIP customers receive 10 percent off.")
        self.assertNotIn("generate", [call[0] for call in provider.calls])

    def test_no_local_material_falls_back_to_the_llm(self):
        provider = FakeProvider(local=None)
        answer = Chat(provider).answer(Role.VISITOR, "Who wrote Moby Dick?")
        self.assertEqual(answer.source, "LLM")
        self.assertEqual(answer.text, "general answer")
        self.assertEqual(
            [call[0] for call in provider.calls],
            ["authorize", "retrieve", "generate"],
        )

    def test_denied_questions_never_reach_retrieval_or_generation(self):
        provider = FakeProvider(local="secret", denied=True)
        with self.assertRaises(PermissionError):
            Chat(provider).answer(Role.CUSTOMER, "What is the team name?")
        self.assertEqual([call[0] for call in provider.calls], ["authorize"])

    def test_provider_failures_reach_the_caller_for_the_chat_window_to_report(self):
        provider = FakeProvider(local=None, error=ConnectionError("Ollama is down"))
        with self.assertRaises(ConnectionError):
            Chat(provider).answer(Role.CUSTOMER, "Tell me a story")


if __name__ == "__main__":
    unittest.main()
