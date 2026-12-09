import unittest

from bookstore.chat_ui import example_questions
from bookstore.models import Role


class ExampleQuestionTests(unittest.TestCase):
    def test_every_role_gets_three_examples(self):
        for role in Role:
            self.assertEqual(len(example_questions(role)), 3)

    def test_team_question_is_super_user_only(self):
        admin_questions = [question for _, question in example_questions(Role.ADMIN)]
        self.assertIn("Who is on the team?", admin_questions)
        for role in (Role.VISITOR, Role.CUSTOMER, Role.VIP):
            questions = [question for _, question in example_questions(role)]
            self.assertNotIn("Who is on the team?", questions)

    def test_labels_are_short_enough_for_buttons(self):
        for role in Role:
            for label, question in example_questions(role):
                self.assertLessEqual(len(label), 20)
                self.assertTrue(question.endswith("?"))


if __name__ == "__main__":
    unittest.main()
