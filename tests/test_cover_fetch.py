import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest import mock

from PIL import Image

from bookstore import cover_fetch
from bookstore.models import Book


def jpeg_bytes(width: int = 80, height: int = 120) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (width, height), "#884422").save(buffer, "JPEG")
    return buffer.getvalue()


class SearchTermTests(unittest.TestCase):
    def test_title_drops_gutenberg_subtitle(self):
        self.assertEqual(cover_fetch.search_title("Frankenstein; Or, The Modern Prometheus"), "Frankenstein")
        self.assertEqual(cover_fetch.search_title("Walden"), "Walden")

    def test_author_is_flipped_and_dates_removed(self):
        self.assertEqual(cover_fetch.search_author("Shelley, Mary Wollstonecraft, 1797-1851"),
                         "Mary Wollstonecraft Shelley")
        self.assertEqual(cover_fetch.search_author("Austen, Jane, 1775-1817; Other, Person"), "Jane Austen")
        self.assertEqual(cover_fetch.search_author("Jane Austen"), "Jane Austen")
        self.assertEqual(cover_fetch.search_author("Unknown author"), "")

    def test_switch_turns_downloads_off(self):
        with mock.patch.dict("os.environ", {"BOOKSTORE_COVERS": "off"}):
            self.assertFalse(cover_fetch.covers_enabled())
        with mock.patch.dict("os.environ", {}, clear=True):
            self.assertTrue(cover_fetch.covers_enabled())


class FetchCoverTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp())
        self.book = Book("PG-84", "Frankenstein; Or, The Modern Prometheus",
                         "Shelley, Mary Wollstonecraft, 1797-1851", "Fiction", 1818, 0)

    def test_downloads_open_library_cover_and_caches_it(self):
        responses = {
            "search": json.dumps({"docs": [{"cover_i": 42}]}).encode(),
            "covers.openlibrary.org/b/id/42": jpeg_bytes(),
        }

        def fake_get(url):
            for key, value in responses.items():
                if key in url:
                    return value
            raise OSError("unexpected URL")

        with mock.patch.object(cover_fetch, "_get", side_effect=fake_get) as get:
            path = cover_fetch.fetch_cover(self.book, self.directory)
            self.assertEqual(path, self.directory / "PG-84.jpg")
            self.assertTrue(path.is_file())
            calls = get.call_count
            # A second request is served from the cache.
            self.assertEqual(cover_fetch.fetch_cover(self.book, self.directory), path)
            self.assertEqual(get.call_count, calls)
        self.assertIn("author=Mary+Wollstonecraft+Shelley", get.call_args_list[0].args[0])

    def test_falls_back_to_gutenberg_cover(self):
        def fake_get(url):
            if "search.json" in url:
                return json.dumps({"docs": []}).encode()
            if "gutenberg.org/cache/epub/84/" in url:
                return jpeg_bytes()
            raise OSError("unexpected URL")

        with mock.patch.object(cover_fetch, "_get", side_effect=fake_get):
            self.assertIsNotNone(cover_fetch.fetch_cover(self.book, self.directory))

    def test_missing_cover_is_remembered(self):
        book = Book("LOCAL-1", "No Such Book", "Nobody", "Fiction", 2020, 500)
        with mock.patch.object(cover_fetch, "_get", return_value=json.dumps({"docs": []}).encode()) as get:
            self.assertIsNone(cover_fetch.fetch_cover(book, self.directory))
            self.assertTrue(cover_fetch.known_missing(book.id, self.directory))
            calls = get.call_count
            self.assertIsNone(cover_fetch.fetch_cover(book, self.directory))
            self.assertEqual(get.call_count, calls)

    def test_network_failure_is_not_cached_as_missing(self):
        with mock.patch.object(cover_fetch, "_get", side_effect=OSError("offline")):
            with self.assertRaises(OSError):
                cover_fetch.fetch_cover(self.book, self.directory)
        self.assertFalse(cover_fetch.known_missing(self.book.id, self.directory))

    def test_invalid_image_is_rejected(self):
        def fake_get(url):
            if "search.json" in url:
                return json.dumps({"docs": [{"cover_i": 7}]}).encode()
            return b"not an image"

        with mock.patch.object(cover_fetch, "_get", side_effect=fake_get):
            self.assertIsNone(cover_fetch.fetch_cover(self.book, self.directory))
        self.assertIsNone(cover_fetch.cached_cover(self.book.id, self.directory))


if __name__ == "__main__":
    unittest.main()
