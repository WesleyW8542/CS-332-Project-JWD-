import unittest

from bookstore.models import Role
from bookstore.moderation import DEFAULT_TABOO_TERMS
from bookstore.reviews import Reviews
from bookstore.storage import demo_store


class DemoStoreTests(unittest.TestCase):
    def setUp(self):
        self.store = demo_store()

    def test_catalog_keeps_original_books_and_all_new_ones(self):
        # A duplicate ID would silently collapse in the dictionary,
        # so a short count catches it.
        self.assertGreaterEqual(len(self.store.books), 16)
        for book_id in ("B001", "B002", "B003", "B004"):
            self.assertIn(book_id, self.store.books)

    def test_book_ids_match_their_keys_and_follow_the_pattern(self):
        for key, book in self.store.books.items():
            self.assertEqual(key, book.id)
            self.assertRegex(book.id, r"^B\d{3}$")

    def test_titles_are_unique(self):
        titles = [book.title.casefold() for book in self.store.books.values()]
        self.assertEqual(len(titles), len(set(titles)))

    def test_every_book_has_complete_details(self):
        for book in self.store.books.values():
            with self.subTest(book=book.id):
                self.assertTrue(book.title.strip())
                self.assertTrue(book.author.strip())
                self.assertTrue(book.category.strip())
                self.assertTrue(book.description.strip())
                self.assertIsInstance(book.price_cents, int)
                self.assertGreater(book.price_cents, 0)
                self.assertIsInstance(book.year, int)
                self.assertTrue(1 <= book.year <= 9999)

    def test_descriptions_are_detailed_enough_for_semantic_search(self):
        for book in self.store.books.values():
            with self.subTest(book=book.id):
                self.assertGreaterEqual(len(book.description.split()), 10)

    def test_demo_books_are_local_and_purchasable(self):
        for book in self.store.books.values():
            with self.subTest(book=book.id):
                self.assertIsNone(book.source_url)

    def test_store_information_is_present(self):
        lines = [line for line in self.store.store_info.splitlines() if line.strip()]
        self.assertGreaterEqual(len(lines), 5)
        self.assertIn("VIP", self.store.store_info)

    def test_team_information_is_present(self):
        self.assertIn("JWD", self.store.team_info)

    def test_team_details_do_not_leak_into_public_store_information(self):
        public = self.store.store_info.casefold()
        for restricted in ("JWD", "Wesley", "Steve", "Mohammed", "Abeih"):
            with self.subTest(term=restricted):
                self.assertIn(restricted.casefold(), self.store.team_info.casefold())
                self.assertNotIn(restricted.casefold(), public)

    def test_demo_customer_starts_with_twelve_dollars(self):
        customer = self.store.accounts["demo-customer"]
        self.assertEqual(customer.role, Role.CUSTOMER)
        self.assertEqual(customer.balance_cents, 1200)
        self.assertFalse(customer.suspended)

    def test_default_prohibited_words_are_censored_in_reviews(self):
        self.assertEqual(self.store.taboo_terms, set(DEFAULT_TABOO_TERMS))
        review = Reviews(self.store).submit(
            "demo-customer", "B001", 4, "The ugly cover was bad but the story was good."
        )
        self.assertEqual(review.comment, "The **** cover was *** but the story was good.")


if __name__ == "__main__":
    unittest.main()
