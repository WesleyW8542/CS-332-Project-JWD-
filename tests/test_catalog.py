import unittest

from bookstore.catalog import Catalog
from bookstore.models import Account, Book, Role
from tests.helpers import admin, make_store

BOOKS = [
    Book("B001", "Pride and Prejudice", "Jane Austen", "Literature", 1813, 800, description="love and class"),
    Book("B002", "Frankenstein", "Mary Shelley", "Science fiction", 1818, 650, description="a creature"),
    Book("B003", "The Time Machine", "H. G. Wells", "Science fiction", 1895, 500, description="time travel"),
    Book("B004", "Emma", "Jane Austen", "Literature", 1815, 700, description="matchmaking"),
]


def catalog():
    store = make_store(books=list(BOOKS))
    return store, Catalog(store)


class BrowseSearchTests(unittest.TestCase):
    def test_browse_by_category_author_and_year(self):
        _, cat = catalog()
        self.assertEqual({b.id for b in cat.browse(category="science FICTION")}, {"B002", "B003"})
        self.assertEqual({b.id for b in cat.browse(author="austen")}, {"B001", "B004"})
        self.assertEqual([b.id for b in cat.browse(year=1895)], ["B003"])
        self.assertEqual(len(cat.browse()), 4)

    def test_search_requires_every_keyword(self):
        _, cat = catalog()
        self.assertEqual([b.id for b in cat.search("austen love")], ["B001"])
        self.assertEqual(cat.search("austen robots"), [])

    def test_open_book_counts_browse(self):
        store, cat = catalog()
        cat.open_book("B001", "v1")
        cat.open_book("B001", "v1")
        self.assertEqual(store.browse_counts[("v1", "B001")], 2)


class AddBookTests(unittest.TestCase):
    def new_book(self, **changes):
        fields = dict(id="B100", title="New", author="Au", category="Poetry", year=2000, price_cents=100)
        fields.update(changes)
        return Book(**fields)

    def test_admin_can_add_book(self):
        store, cat = catalog()
        cat.add_book(admin(), self.new_book())
        self.assertIn("B100", store.books)

    def test_non_admin_cannot_add_book(self):
        _, cat = catalog()
        with self.assertRaises(PermissionError):
            cat.add_book(Account("c", Role.CUSTOMER), self.new_book())

    def test_duplicate_and_blank_fields_rejected(self):
        _, cat = catalog()
        for bad in (
            self.new_book(id="B001"), self.new_book(title=" "),
            self.new_book(price_cents=0), self.new_book(price_cents=-1),
        ):
            with self.assertRaises(ValueError):
                cat.add_book(admin(), bad)


class ReadAlikeTests(unittest.TestCase):
    def test_matches_rank_by_category_and_author(self):
        store, cat = catalog()
        self.assertEqual([b.id for b in cat.read_alikes(store.books["B002"])], ["B003"])
        self.assertEqual([b.id for b in cat.read_alikes(store.books["B001"])], ["B004"])


class RecommendationTests(unittest.TestCase):
    def test_visitor_sees_most_viewed_and_bought(self):
        store, cat = catalog()
        store.browse_counts[("a", "B003")] = 2
        store.purchase_counts[("b", "B003")] = 1
        store.browse_counts[("a", "B002")] = 2
        store.purchase_counts[("c", "B004")] = 1
        top = [b.id for b in cat.recommendations()]
        self.assertEqual(top, ["B003", "B002", "B004"])

    def test_ties_break_by_book_id(self):
        _, cat = catalog()
        self.assertEqual([b.id for b in cat.recommendations()], ["B001", "B002", "B003"])

    def test_customer_sees_own_history_only(self):
        store, cat = catalog()
        store.browse_counts[("other", "B001")] = 9
        store.browse_counts[("me", "B004")] = 1
        me = Account("me", Role.CUSTOMER)
        self.assertEqual(cat.recommendations(me)[0].id, "B004")

    def test_customer_without_history_gets_store_wide_list(self):
        store, cat = catalog()
        store.browse_counts[("other", "B003")] = 5
        me = Account("me", Role.CUSTOMER)
        self.assertEqual(cat.recommendations(me)[0].id, "B003")

    def test_admin_gets_store_wide_list(self):
        store, cat = catalog()
        store.browse_counts[("a", "B004")] = 1
        store.browse_counts[("b", "B002")] = 3
        self.assertEqual(cat.recommendations(admin())[0].id, "B002")


if __name__ == "__main__":
    unittest.main()
