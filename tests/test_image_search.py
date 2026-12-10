import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from PIL import Image

from bookstore.image_search import rank_images
from bookstore.models import Book


def picture(tint, rising: bool) -> bytes:
    """A 60x90 gradient that gets lighter to the right (rising) or to the left."""
    image = Image.new("RGB", (60, 90))
    for x in range(60):
        level = x * 4 if rising else (59 - x) * 4
        for y in range(90):
            image.putpixel((x, y), tuple(min(255, level + channel) for channel in tint))
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


BOOKS = [Book("PG-84", "Frankenstein", "Mary Shelley", "Fiction", 1818, 0, "https://example.org/84"),
         Book("B002", "Other", "Someone", "Fiction", 1900, 500)]


class DownloadedCoverTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.references = Path(self.folder.name) / "book_images"
        self.covers = Path(self.folder.name) / "cover_cache"
        self.covers.mkdir()

    def tearDown(self):
        self.folder.cleanup()

    def rank(self, query):
        return [book.id for book in rank_images(query, BOOKS, self.references, self.covers)]

    def test_downloaded_cover_matches_the_same_image(self):
        cover = picture((60, 0, 0), True)
        (self.covers / "PG-84.jpg").write_bytes(cover)
        self.assertEqual(self.rank(cover), ["PG-84"])

    def test_unrelated_image_does_not_match(self):
        (self.covers / "PG-84.jpg").write_bytes(picture((60, 0, 0), True))
        self.assertEqual(self.rank(picture((0, 0, 60), False)), [])

    def test_unreadable_cached_file_is_skipped(self):
        (self.covers / "PG-84.jpg").write_text("not an image")
        self.assertEqual(self.rank(picture((60, 0, 0), True)), [])

    def test_missing_folders_return_no_matches(self):
        self.covers.rmdir()
        self.assertEqual(self.rank(picture((60, 0, 0), True)), [])


if __name__ == "__main__":
    unittest.main()
