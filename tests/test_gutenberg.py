import tempfile
import unittest
from pathlib import Path

from bookstore.gutenberg import catalog_price_cents, load_books


class GutenbergCatalogTests(unittest.TestCase):
    def test_loaded_titles_have_stable_nonzero_prices(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "catalog.csv"
            path.write_text(
                "Text#,Type,Issued,Title,Authors,Bookshelves\n"
                '84,Text,1993-10-01,Frankenstein,"Shelley, Mary",'
                '"Category: Science fiction"\n',
                encoding="utf-8",
            )
            book = load_books(path)["PG-84"]
        self.assertEqual(book.price_cents, catalog_price_cents("84"))
        self.assertEqual(book.price_cents, 499)
        self.assertEqual(book.source_url, "https://www.gutenberg.org/ebooks/84")

    def test_prices_stay_in_the_demo_range(self):
        for ebook_id in ("1", "84", "999", "76175"):
            with self.subTest(ebook_id=ebook_id):
                self.assertTrue(499 <= catalog_price_cents(ebook_id) <= 999)
