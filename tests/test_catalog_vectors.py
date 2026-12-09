from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from bookstore.catalog import Catalog
from bookstore.catalog_vectors import CatalogVectorSearch
from bookstore.models import Book, Role
from bookstore.storage import LocalCatalog, demo_store


def fake_embeddings(*, model, input):
    texts = input if isinstance(input, list) else [input]
    vectors = [[1.0, 0.0] if "time" in text.lower() else [0.0, 1.0] for text in texts]
    return SimpleNamespace(embeddings=vectors)


class CatalogVectorSearchTests(unittest.TestCase):
    def setUp(self):
        contexts = ExitStack()
        self.addCleanup(contexts.close)
        self.store = demo_store()
        self.path = Path(contexts.enter_context(TemporaryDirectory()))
        self.embed = contexts.enter_context(
            patch("bookstore.catalog_vectors.embed", side_effect=fake_embeddings)
        )
        contexts.enter_context(patch.object(CatalogVectorSearch, "BATCH_SIZE", 2))

    def input_batches(self):
        return [
            call.kwargs["input"] for call in self.embed.call_args_list
            if isinstance(call.kwargs["input"], list)
        ]

    def test_batches_persist_and_unchanged_titles_do_not_need_embeddings(self):
        index = CatalogVectorSearch(self.store, self.path)
        index.build()
        self.assertEqual([len(batch) for batch in self.input_batches()], [2, 2])
        self.assertEqual(index.collection.count(), 4)
        self.embed.reset_mock()

        reopened = CatalogVectorSearch(self.store, self.path)
        reopened.build()
        self.embed.assert_not_called()
        self.assertEqual(reopened.search("time travel", limit=1)[0][0].id, "B003")

    def test_refresh_upserts_new_and_changed_books_and_drops_removed_books(self):
        index = CatalogVectorSearch(self.store, self.path)
        index.build()
        self.embed.reset_mock()

        new = Book("new-book", "Past and Future", "Author", "Fiction", 2020, 800, description="Time travel")
        self.store.books[new.id] = new
        self.store.books["B003"] = replace(self.store.books["B003"], description="A revised description")
        self.store.books.pop("B004")
        reopened = CatalogVectorSearch(self.store, self.path)
        reopened.build()
        self.assertEqual(set(reopened.collection.get()["ids"]), set(self.store.books))
        self.assertEqual([len(batch) for batch in self.input_batches()], [2])
        self.assertIn("A revised description", self.input_batches()[0][0])

    def test_retry_resumes_after_a_batch_failure(self):
        index = CatalogVectorSearch(self.store, self.path)
        self.embed.side_effect = [fake_embeddings(model="", input=["one", "two"]), ConnectionError("offline")]
        with self.assertRaises(ConnectionError):
            index.build()
        self.assertEqual(index.collection.count(), 2)
        self.embed.reset_mock(side_effect=True)
        self.embed.side_effect = fake_embeddings

        reopened = CatalogVectorSearch(self.store, self.path)
        reopened.build()
        self.assertEqual(reopened.collection.count(), 4)
        self.assertEqual([len(batch) for batch in self.input_batches()], [2])

    def test_admin_add_book_refreshes_the_index_on_the_next_search(self):
        index = CatalogVectorSearch(self.store, self.path)
        index.build()
        self.embed.reset_mock()

        admin = self.store.accounts["demo-customer"]
        admin.role = Role.ADMIN
        self.store.local_catalog = LocalCatalog(self.path / "books.sqlite3")
        catalog = Catalog(self.store, on_change=index.invalidate)
        new = Book("new-book", "Time to Read", "Author", "Fiction", 2020, 800)
        catalog.add_book(admin, new)

        self.assertEqual(self.store.local_catalog.load()[new.id], new)
        matches = index.search("time", limit=4)
        self.assertIn(new.id, [book.id for book, _ in matches])
        self.assertEqual([len(batch) for batch in self.input_batches()], [1])

    def test_first_large_search_does_not_wait_for_catalog_embedding(self):
        index = CatalogVectorSearch(self.store, self.path)
        started, release = Event(), Event()

        def blocked_embed(**kwargs):
            started.set()
            if not release.wait(timeout=10):
                raise TimeoutError("test did not release the embedding worker")
            return fake_embeddings(**kwargs)

        self.embed.side_effect = blocked_embed
        with patch.object(index, "BACKGROUND_THRESHOLD", 2):
            try:
                self.assertEqual(index.search("time"), [])
                self.assertTrue(started.wait(timeout=5))
                self.assertTrue(index.indexing)
            finally:
                release.set()
                if index._worker:
                    index._worker.join(timeout=10)
        self.assertEqual(index.collection.count(), 4)
        self.assertEqual(index.search("time", limit=1)[0][0].id, "B003")
