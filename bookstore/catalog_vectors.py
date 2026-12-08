from uuid import uuid4

import chromadb
from ollama import embed

from .models import Book
from .storage import Store


class CatalogVectorSearch:
    EMBEDDING_MODEL = "nomic-embed-text"
    MAX_DISTANCE = 0.45

    def __init__(self, store: Store):
        self.store = store
        self.client = chromadb.Client()
        self.collection = None

    @staticmethod
    def _book_document(book: Book) -> str:
        year = (
            str(book.year)
            if book.year is not None
            else "unknown"
        )

        return (
            f"Title: {book.title}. "
            f"Author: {book.author}. "
            f"Category: {book.category}. "
            f"Publication year: {year}. "
            f"Description: {book.description}"
        )
    
    def build(self) -> None:
        books = list(self.store.books.values())

        if not books:
            return

        documents = [
            self._book_document(book)
            for book in books
        ]

        document_inputs = [
            f"search_document: {document}"
            for document in documents
        ]

        response = embed(
            model=self.EMBEDDING_MODEL,
            input=document_inputs,
        )

        document_embeddings = response.embeddings

        self.collection = self.client.create_collection(
            name=f"catalog-{uuid4().hex}",
            metadata={
                "hnsw:space": "cosine",
            },
        )

        self.collection.add(
            ids=[
                book.id
                for book in books
            ],
            documents=documents,
            embeddings=document_embeddings,
            metadatas=[
                {
                    "book_id": book.id,
                    "title": book.title,
                    "author": book.author,
                }
                for book in books
            ],
        )

    def search(self, question: str, limit: int = 3) -> list[tuple[Book, float]]:
        question = question.strip()

        if not question or limit <= 0:
            return []

        # Build the index the first time it is needed.
        if self.collection is None:
            self.build()

        # The store may contain no books.
        if self.collection is None:
            return []

        question_response = embed(
            model=self.EMBEDDING_MODEL,
            input=f"search_query: {question}",
        )

        question_embedding = question_response.embeddings[0]

        result_count = min(
            limit,
            self.collection.count(),
        )

        results = self.collection.query(
            query_embeddings=[question_embedding],
            n_results=result_count,
            include=[
                "distances",
            ],
        )

        book_ids = results["ids"][0]
        distances = results["distances"][0]

        matches = []

        for book_id, distance in zip(
            book_ids,
            distances,
        ):
            book = self.store.books.get(book_id)

            if (
                book is not None
                and distance <= self.MAX_DISTANCE
            ):
                matches.append((book, distance))

        return matches        