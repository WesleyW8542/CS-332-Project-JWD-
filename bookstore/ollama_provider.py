from uuid import uuid4
import re 
from ollama import chat, embed
import chromadb
from .catalog_vectors import CatalogVectorSearch

from .models import Role
from .storage import Store

# words that don't help determine topic 
STOP_WORDS = { 
    "a",
    "an",
    "and",
    "are",
    "do",
    "does",
    "for",
    "how",
    "in",
    "is",
    "my",
    "of",
    "on",
    "the",
    "to",
    "what",
    "who",
}


class OllamaChatProvider:
    CHAT_MODEL = "llama3.2:3b"
    EMBEDDING_MODEL = "nomic-embed-text"
    MAX_RETRIEVAL_DISTANCE = 0.35 
    MAX_RESTRICTED_DISTANCE = 0.45

    CATALOG_QUERY_TERMS = {
    "author",
    "authors",
    "book",
    "books",
    "essay",
    "essays",
    "fiction",
    "genre",
    "genres",
    "literature",
    "novel",
    "novels",
    "read",
    "reading",
    "recommend",
    "recommendation",
    "recommendations",
    "stories",
    "story",
    }

    def __init__(self, store: Store):
        self.store = store 
        self.catalog_search = CatalogVectorSearch(store)

    def authorize(self, role: Role, question: str) -> None:

        # super-users are allowed to access team info
        if role is Role.ADMIN:
            return

        if not self.store.team_info.strip():
            return

        # descriptions of restricted team-info 
        restricted_passages = [
            (
                "Questions requesting the project team name, team members, "
                "developers, creators, or contributors."
            ),
            (
                "Questions asking who built, created, developed, designed, "
                "or worked on the bookstore application."
            ),
        ]

        
         # public store passages       
        public_passages = [
            (
                "Questions asking who wrote a book, who the author of a "
                "book is, or requesting information about a book's author."
            ),
            (
                "Questions about book titles, authors, categories, genres, "
                "publication years, descriptions, availability, and prices."
            ),
            (
                "Questions about the bookstore, its opening hours, catalog, "
                "books, authors, categories, prices, and store policies."
            ),
            (
                "Questions about customer accounts, balances, discounts, "
                "purchases, reviews, browsing, warnings, and suspensions."
            ),
        ]
        
        for line in self.store.store_info.splitlines():
            passage = line.strip()
            if passage:
                public_passages.append(passage)


        authorization_passages = (restricted_passages + public_passages)

        # create a source label for every passage
        authorization_sources = (["team"] * len(restricted_passages) + ["store"] * len(public_passages))
        document_inputs = [
            f"search_document: {passage}"
            for passage in authorization_passages
        ]

        # create an embedding for every passage
        document_response = embed(
            model=self.EMBEDDING_MODEL,
            input=document_inputs,
        )

        document_embeddings = document_response.embeddings
        # embed users queestion as a search query 
        question_response = embed(
            model=self.EMBEDDING_MODEL,
            input=f"search_query: {question}"
        )

        question_embedding = question_response.embeddings[0]

        # temp chroma collection
        client = chromadb.Client()

        collection = client.create_collection(
            name=f"authorization-{uuid4().hex}",
            metadata={
                "hnsw:space": "cosine"
            }
        )

        # store every passage, embeddings, and source together
        collection.add(
            ids=[
                f"restricted-{index}"
                for index in range(len(authorization_passages))
            ],
            documents=authorization_passages,
            embeddings=document_embeddings,
            metadatas=[
                {'source': source}
                for source in authorization_sources
            ]
        )

        # find the closest relevant passage to question
        results = collection.query(
            query_embeddings=[question_embedding], 
            n_results=1,
            include=[
                "documents",
                "distances",
                'metadatas'
            ]
        )

        closest_passage = results['documents'][0][0]
        closest_distance = results['distances'][0][0]
        closest_source = results['metadatas'][0][0]['source']

        if (
            closest_source == "team" 
            and closest_distance <= self.MAX_RESTRICTED_DISTANCE
        ):
            raise PermissionError(
                "Only the super-user may access team information."
            )

    def _permitted_passages(self, role: Role) -> list[tuple[str, str]]:
        passages = []
        if self.store.store_info.strip():
            passages.append(
                (
                    "store", self.store.store_info
                )
            )
        if (role is Role.ADMIN and self.store.team_info.strip()):
            passages.append(
                (
                    "team", self.store.team_info
                )
            )
        return passages

    @staticmethod
    def _important_words(text: str) -> set[str]:
        words = re.findall(
            r"\b\w+\b",
            text.casefold()
        )
        return {
            word 
            for word in words 
            if word not in STOP_WORDS
        }

    def retrieve(self, role:Role, question:str) -> str | None:
        normalized_question = question.casefold()

        for book in self.store.books.values():
            if book.title.casefold() in normalized_question:
                year_text = (
                    str(book.year)
                    if book.year is not None
                    else "an unknown year"
                )

                return (
                    f"{book.title} was written by {book.author}. "
                    f"It is categorized as {book.category} and was "
                    f"published in {year_text}."
                )

        question_words = self._important_words(question)

        if question_words & self.CATALOG_QUERY_TERMS:
            catalog_matches = self.catalog_search.search(
                question,
                limit=1,
            )

            if catalog_matches:
                book, _distance = catalog_matches[0]

                year_text = (
                    str(book.year)
                    if book.year is not None
                    else "unknown year"
                )

                return (
                    f"Relevant catalog match: {book.title} by "
                    f"{book.author}, {book.category}, "
                    f"published in {year_text}."
                )

        permitted_sources = self._permitted_passages(role)
        passages = []
        sources = []

        for source, text in permitted_sources:
            for line in text.splitlines():
                passage = line.strip()

                if not passage:
                    continue

                passages.append(passage)
                sources.append(source)

        if not passages:
            return None

        document_inputs = [
            f"search_document: {passage}"
            for passage in passages
        ]

        passage_response = embed(
            model=self.EMBEDDING_MODEL,
            input=document_inputs
        )

        passage_embeddings = passage_response.embeddings

        client = chromadb.Client()

        collection = client.create_collection(
            name=f"bookstore-{uuid4().hex}",
            metadata={
                "hnsw:space": "cosine"
            }
        )

        ids = [
            f"passage-{index}"
            for index in range(len(passages))
        ]

        collection.add(
            ids=ids,
            documents=passages,
            embeddings=passage_embeddings,
            metadatas=[
                {"source": source}
                for source in sources
            ]
        )

        question_input = f"search_query: {question}"

        question_response = embed(
            model=self.EMBEDDING_MODEL,
            input=question_input
        )

        question_embedding = question_response.embeddings[0]

        results = collection.query(
            query_embeddings=[question_embedding],
            n_results=1,
            include=[
                "documents",
                "distances",
            ]
        )
        documents = results["documents"][0]
        distances = results["distances"][0]

        best_document = documents[0]
        best_distance = distances[0]

        if best_distance <= self.MAX_RETRIEVAL_DISTANCE:
            return best_document
        return None



    def generate(self, role: Role, question:str) -> str:
        response = chat(model=self.CHAT_MODEL,
                        messages=[
                            {"role":"user",
                             "content":question}
                        ])
        return response.message.content