"""Persistent semantic search for the bookstore catalog."""

from collections.abc import Callable, Iterator
from contextlib import nullcontext
from hashlib import sha256
from itertools import islice
import logging
from pathlib import Path
from threading import Event, Lock, Thread
from typing import TypeVar
from uuid import uuid4

import chromadb
from filelock import FileLock
from ollama import embed

from .models import Book
from .storage import Store

INDEX_PATH = Path(__file__).resolve().parent.parent / ".bookstore_vectors"
logger = logging.getLogger(__name__)
T = TypeVar("T")


def _batches(items: Iterator[T], size: int) -> Iterator[list[T]]:
    while batch := list(islice(items, size)):
        yield batch


class CatalogVectorSearch:
    EMBEDDING_MODEL = "nomic-embed-text"
    MAX_DISTANCE = 0.45
    BATCH_SIZE = 64
    BACKGROUND_THRESHOLD = 250
    # Change the collection version when the document format or embedding model changes.
    COLLECTION_NAME = "catalog-nomic-embed-text-v1"

    def __init__(
        self,
        store: Store,
        index_path: Path | None = None,
        query_embedding: Callable[[str], list[float]] | None = None,
    ):
        self.store = store
        self.index_path = index_path
        self._query_embedding = query_embedding
        self.collection = None
        self._collection_lock = Lock()
        self._build_lock = Lock()
        self._worker_lock = Lock()
        self._worker = None
        self._build_error: Exception | None = None
        self._dirty = Event()
        self._dirty.set()

    def _get_collection(self):
        with self._collection_lock:
            if self.collection is None:
                if self.index_path is None:
                    client = chromadb.EphemeralClient()
                    name = f"catalog-{uuid4().hex}"
                else:
                    client = chromadb.PersistentClient(path=str(self.index_path))
                    name = self.COLLECTION_NAME
                self.collection = client.get_or_create_collection(
                    name=name,
                    configuration={"hnsw": {"space": "cosine"}},
                    embedding_function=None,
                )
            return self.collection

    @staticmethod
    def _book_document(book: Book) -> str:
        year = book.year if book.year is not None else "unknown"
        return (
            f"Title: {book.title}. Author: {book.author}. "
            f"Category: {book.category}. Year: {year}. Description: {book.description}"
        )

    def invalidate(self) -> None:
        """Schedule a refresh after the catalog acquires a new book."""
        self._dirty.set()

    def build(self, progress: Callable[[int, int], None] | None = None) -> None:
        """Save completed batches so the next run can reuse them."""
        with self._build_lock:
            if not self._dirty.is_set():
                return
            self._dirty.clear()
            try:
                lock = nullcontext()
                if self.index_path is not None:
                    self.index_path.mkdir(parents=True, exist_ok=True)
                    lock = FileLock(str(self.index_path / "catalog.lock"))
                with lock:
                    self._sync(self.store.books.copy(), progress)
                self._build_error = None
            except BaseException:
                self._dirty.set()
                raise

    def _sync(
        self, books: dict[str, Book], progress: Callable[[int, int], None] | None
    ) -> None:
        collection = self._get_collection()
        indexed = {}
        page_size = 1000
        for offset in range(0, collection.count(), page_size):
            page = collection.get(limit=page_size, offset=offset, include=["metadatas"])
            indexed.update(
                (book_id, (metadata or {}).get("digest"))
                for book_id, metadata in zip(page["ids"], page["metadatas"])
            )

        changed = []
        for book in books.values():
            document = self._book_document(book)
            digest = sha256(document.encode("utf-8")).hexdigest()
            if indexed.get(book.id) != digest:
                changed.append((book.id, document, digest))

        total = len(changed)
        for offset, batch in enumerate(_batches(iter(changed), self.BATCH_SIZE)):
            ids, documents, digests = zip(*batch)
            response = embed(
                model=self.EMBEDDING_MODEL,
                input=[f"search_document: {document}" for document in documents],
            )
            collection.upsert(
                ids=list(ids),
                documents=list(documents),
                embeddings=response.embeddings,
                metadatas=[{"digest": digest} for digest in digests],
            )
            if progress is not None:
                progress(offset * self.BATCH_SIZE + len(batch), total)

        for batch in _batches(iter(indexed.keys() - books.keys()), page_size):
            collection.delete(ids=batch)

    def _start_background_build(self) -> None:
        with self._worker_lock:
            if not self._dirty.is_set() or (self._worker and self._worker.is_alive()):
                return
            self._worker = Thread(target=self._build_in_background, daemon=True)
            self._worker.start()

    def _build_in_background(self) -> None:
        try:
            while self._dirty.is_set():
                self.build()
        except Exception as error:
            self._build_error = error
            logger.exception("Could not refresh the catalog vector index")

    @property
    def indexing(self) -> bool:
        return self._worker is not None and self._worker.is_alive()

    def search(self, question: str, limit: int = 3) -> list[tuple[Book, float]]:
        question = question.strip()
        if not question or limit <= 0 or not self.store.books:
            return []

        if self._dirty.is_set():
            if len(self.store.books) > self.BACKGROUND_THRESHOLD:
                self._start_background_build()
            else:
                self.build()

        collection = self._get_collection()
        result_count = min(limit, collection.count())
        if not result_count:
            if self._build_error is not None:
                raise self._build_error
            return []

        if self._query_embedding is None:
            response = embed(model=self.EMBEDDING_MODEL, input=f"search_query: {question}")
            query_embedding = response.embeddings[0]
        else:
            query_embedding = self._query_embedding(question)
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=result_count,
            include=["distances"],
        )
        matches = []
        for book_id, distance in zip(results["ids"][0], results["distances"][0]):
            book = self.store.books.get(book_id)
            if book is not None and distance <= self.MAX_DISTANCE:
                matches.append((book, distance))
        return matches
