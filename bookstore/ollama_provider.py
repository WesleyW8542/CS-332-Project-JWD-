from functools import lru_cache
from pathlib import Path
import re

import numpy as np
from ollama import ResponseError, chat, embed

from . import local_date, money
from .accounts import Accounts
from .catalog import Catalog
from .catalog_vectors import CatalogVectorSearch
from .finance import build_report, format_report, is_finance_question
from .models import Account, Book, Role
from .storage import Store

TEAM_QUERY = re.compile(
    r"\b(?:team (?:name|members?)|(?:project|development|bookstore) team|"
    r"(?:the|your|this|our) team|(?:the|your) (?:developers|contributors)|"
    r"who (?:built|created|designed|developed|worked on|made) .{0,50}"
    r"(?:bookstore|app|application|software|project|system)|"
    r"who (?:is|was) behind .{0,25}"
    r"(?:bookstore|app|application|software|project|system))\b"
)
TEAM_INTENT = (
    "Questions asking who built, created, developed, designed, or worked on this bookstore application.",
    "Questions requesting the project team name, team members, developers, creators, or contributors.",
)
PUBLIC_INTENT = (
    "Questions asking who wrote a book or requesting information about a book's author.",
    "Questions about book titles, authors, categories, genres, years, descriptions, prices, and availability.",
    "Questions about bookstore opening hours, books, authors, prices, and store policies.",
    "Questions about customer accounts, balances, discounts, purchases, reviews, warnings, and suspensions.",
)
FINANCE_DENIED = "Only the super-user may access the finance report."
OTHER_ACCOUNT = re.compile(
    r"\b(?:another|someone else's|other)\s+(?:customer|user|person|account|balance|orders?|purchases?)\b|"
    r"\b(?!(?:customer|user|person|account|store)'s)\w+'s\s+(?:account|balance|orders?|purchases?|warnings?)\b|"
    r"\b(?:balance|orders?|purchases?|warnings?)\s+(?:of|for)\s+(?:user|customer|account)\s+[\w-]+"
)
ACCOUNT_FIELDS = {
    "balance": re.compile(
        r"\b(?:balance|available funds|store credit|money .{0,12}left|money do i have)\b"
    ),
    "history": re.compile(
        r"\b(?:purchase history|order history|my history|my last (?:purchase|order)|"
        r"(?:my|recent|past|previous) (?:orders|purchases)|"
        r"what (?:books |titles )?(?:have i|did i) (?:buy|bought|purchase|purchased|order|ordered))\b"
    ),
    "count": re.compile(r"\b(?:how many (?:books|orders|purchases)|purchase count)\b"),
    "spent": re.compile(r"\b(?:total spent|how much .{0,20}(?:spend|spent)|my spending)\b"),
    "warnings": re.compile(r"\bwarnings?\b"),
    "status": re.compile(
        r"\b(?:account status|membership status|vip status|my account|my role|"
        r"suspended|am i (?:a )?vip)\b"
    ),
}
PRIVATE_PREFIX = re.compile(
    r"\b(?:my|mine)\b|\b(?:what|which|how many|how much) .{0,30}\b(?:i|me)\b|"
    r"\bam i\b"
)
IMPLICIT_ACCOUNT_QUERY = re.compile(
    r"(?:(?:please )?(?:show|list|display|check|view|give|tell)(?: me)? (?:the )?|"
    r"(?:what is|what's) (?:the )?)?"
    r"(?:account )?(?:balance|(?:purchase|order) history)[?!. ]*"
)
STOP_WORDS = set("a an and are about can do does for give how i in is me of on some the to want what who with".split())
CATALOG_TERMS = set(
    "author authors book books essay essays fiction genre genres literature novel novels read reading "
    "recommend recommendation recommendations stories story".split()
)
CATALOG_REQUEST_WORDS = set(
    "book books find involving novel novels read reading recommend recommendation recommendations "
    "show suggest".split()
)
CUSTOMER_ROLES = {Role.CUSTOMER, Role.VIP}


class OllamaChatProvider:
    CHAT_MODEL = "llama3.2:3b"
    EMBEDDING_MODEL = CatalogVectorSearch.EMBEDDING_MODEL
    MAX_RETRIEVAL_DISTANCE = 0.35
    MAX_RESTRICTED_DISTANCE = 0.45

    def __init__(self, store: Store, index_path: Path | None = None):
        self.store = store
        self._query_vector = lru_cache(maxsize=64)(self._embed_query)
        self._document_vectors = lru_cache(maxsize=16)(self._embed_documents)
        self.catalog_search = CatalogVectorSearch(
            store, index_path, lambda question: self._query_vector(question).tolist()
        )

    def _embed_query(self, question: str) -> np.ndarray:
        response = embed(model=self.EMBEDDING_MODEL, input=f"search_query: {question}")
        return np.asarray(response.embeddings[0])

    def _embed_documents(self, passages: tuple[str, ...]) -> np.ndarray:
        response = embed(
            model=self.EMBEDDING_MODEL,
            input=[f"search_document: {text}" for text in passages],
        )
        return np.asarray(response.embeddings)

    def _nearest(self, question: str, passages: tuple[str, ...]) -> tuple[int, float]:
        documents = self._document_vectors(passages)
        query = self._query_vector(question)
        norms = np.linalg.norm(documents, axis=1) * np.linalg.norm(query)
        similarities = np.divide(
            documents @ query, norms, out=np.zeros_like(norms), where=norms > 0
        )
        index = int(np.argmax(similarities))
        return index, 1.0 - float(similarities[index])

    @staticmethod
    def _account_fields(question: str) -> list[str]:
        if not (PRIVATE_PREFIX.search(question) or IMPLICIT_ACCOUNT_QUERY.fullmatch(question)):
            return []
        return [field for field, pattern in ACCOUNT_FIELDS.items() if pattern.search(question)]

    def _validate_account(self, role: Role, account: Account | None) -> None:
        if account is not None and (
            account.suspended
            or account.role is not role
            or (role in CUSTOMER_ROLES and self.store.accounts.get(account.id) is not account)
        ):
            raise PermissionError("Sign in with an active account to continue.")

    def _check_private_question(
        self, role: Role, question: str, account: Account | None
    ) -> list[str]:
        if OTHER_ACCOUNT.search(question):
            raise PermissionError("You can only access your own customer account.")
        fields = self._account_fields(question)
        if fields and (account is None or role not in CUSTOMER_ROLES):
            raise PermissionError("Sign in as a customer to see your own account information.")
        return fields

    @staticmethod
    def _lines(text: str) -> tuple[str, ...]:
        return tuple(line.strip() for line in text.splitlines() if line.strip())

    def authorize(self, role: Role, question: str, account: Account | None = None) -> None:
        self._validate_account(role, account)
        normalized = question.casefold().replace("’", "'")
        if is_finance_question(normalized):
            if role is not Role.ADMIN:
                raise PermissionError(FINANCE_DENIED)
            return
        if self._check_private_question(role, normalized, account) or role is Role.ADMIN:
            return

        if TEAM_QUERY.search(normalized):
            raise PermissionError("Only the super-user may access team information.")

        if self.store.team_info.strip():
            passages = TEAM_INTENT + PUBLIC_INTENT + self._lines(self.store.store_info)
            try:
                index, distance = self._nearest(question, passages)
            except (ConnectionError, ResponseError):
                # An unavailable model cannot grant access to restricted notes.
                return
            if index < len(TEAM_INTENT) and distance <= self.MAX_RESTRICTED_DISTANCE:
                raise PermissionError("Only the super-user may access team information.")

    def _account_answer(self, account: Account, fields: list[str]) -> str:
        lines = {
            "balance": f"Your balance is {money(account.balance_cents)}.",
            "count": f"You have made {account.purchases} purchases.",
            "spent": f"You have spent {money(account.spent_cents)} on books.",
            "warnings": "You have {} warning{}.".format(
                self.store.warnings.get(account.id, 0),
                "" if self.store.warnings.get(account.id, 0) == 1 else "s",
            ),
            "status": f"Your account is active. Your role is {account.role.value}.",
        }
        if "history" in fields:
            receipts = [receipt for receipt in self.store.purchases if receipt.account_id == account.id]
            history = ["Your most recent purchases:"]
            for receipt in reversed(receipts[-5:]):
                book = self.store.books.get(receipt.book_id)
                title = book.title if book else receipt.book_id
                fine = f" plus a {money(receipt.fine_cents)} fine" if receipt.fine_cents else ""
                history.append(f"{local_date(receipt.purchased_at)} · {title} · {money(receipt.price_cents)}{fine}")
            lines["history"] = "\n".join(history) if receipts else "You have no purchase history."
        return "\n".join(lines[field] for field in fields)

    def _exact_book(self, question: str) -> Book | None:
        words = " ".join(re.findall(r"\w+", question))
        lookup = f" {words} "
        candidates = []
        for book in list(self.store.books.values()):
            title = " ".join(re.findall(r"\w+", book.title.casefold()))
            if len(title) < 3 or f" {title} " not in lookup:
                continue
            if " " not in title and not (
                words == title
                or lookup.endswith(f" {title} ") and re.search(
                    r"\b(?:book|written|wrote|author|cost|price|about)\b", words
                )
                or f'"{title}"' in question
            ):
                continue
            candidates.append((len(title), book))
        return max(candidates, key=lambda match: match[0], default=(0, None))[1]

    @staticmethod
    def _describe_book(book: Book, role: Role) -> str:
        price = "Free ebook" if book.source_url else money(book.price_cents)
        year_label = "Gutenberg release year" if book.source_url else "Publication year"
        year = book.year if book.year is not None else "unknown"
        lines = [f"{book.title} by {book.author}", f"{book.category} · {year_label}: {year} · {price}"]
        if role is Role.VIP and not book.source_url:
            lines.append(f"VIP price: {money(Accounts.purchase_price(book.price_cents, role))}")
        if book.description:
            lines.append(book.description)
        if book.source_url:
            lines.append(book.source_url)
        return "\n".join(lines)

    def retrieve(
        self, role: Role, question: str, account: Account | None = None
    ) -> str | None:
        self._validate_account(role, account)
        normalized = question.casefold().replace("’", "'")
        if is_finance_question(normalized):
            if role is not Role.ADMIN:
                raise PermissionError(FINANCE_DENIED)
            actor = account or Account("session-admin", Role.ADMIN)
            return format_report(build_report(self.store, actor))
        fields = self._check_private_question(role, normalized, account)
        if fields and account is not None:
            return self._account_answer(account, fields)

        team_notes = self._lines(self.store.team_info) if role is Role.ADMIN else ()
        if TEAM_QUERY.search(normalized):
            if role is not Role.ADMIN:
                raise PermissionError("Only the super-user may access team information.")
            return "\n".join(team_notes) if team_notes else "No team information has been entered."

        try:
            return self._retrieve_book_or_notes(role, question, normalized, team_notes)
        except ResponseError as error:
            raise self._model_error(error, self.EMBEDDING_MODEL) from error

    def _retrieve_book_or_notes(
        self, role: Role, question: str, normalized: str, team_notes: tuple[str, ...]
    ) -> str | None:
        if book := self._exact_book(normalized):
            if normalized.startswith(("recommend books similar to ", "find books similar to ")):
                matches = Catalog(self.store).read_alikes(book)
                if not matches:
                    return f"No similar titles were found in the catalog for {book.title}."
                titles = "\n".join(f"- {match.title} by {match.author}" for match in matches)
                return f"Similar books in the catalog for {book.title}:\n{titles}"
            return self._describe_book(book, role)

        question_words = set(re.findall(r"\w+", normalized))
        if question_words & CATALOG_TERMS:
            keywords = question_words - STOP_WORDS - CATALOG_REQUEST_WORDS
            matches = self.catalog_search.search(question, limit=15)
            if matches:
                def score(match: tuple[Book, float]) -> float:
                    book, distance = match
                    metadata = f"{book.title} {book.author} {book.category} {book.description}"
                    overlap = keywords.intersection(re.findall(r"\w+", metadata.casefold()))
                    return distance - 0.03 * min(len(overlap), 3)

                book, _ = min(matches, key=score)
                return self._describe_book(book, role)
            if keywords:
                catalog_matches = Catalog(self.store).search(" ".join(sorted(keywords)))
                if catalog_matches:
                    return self._describe_book(catalog_matches[0], role)
            if self.catalog_search.indexing:
                raise ValueError("The catalog is still being indexed. Try a title search or ask again shortly.")

        passages = self._lines(self.store.store_info) + team_notes
        if passages:
            index, distance = self._nearest(question, passages)
            if distance <= self.MAX_RETRIEVAL_DISTANCE:
                return passages[index]
        return None

    @staticmethod
    def _model_error(error: ResponseError, model: str) -> ValueError:
        if error.status_code == 404:
            return ValueError(f"Ollama model unavailable. Run ollama pull {model} and try again.")
        return ValueError(f"Ollama could not answer: {error.error}")

    def generate(self, role: Role, question: str) -> str:
        try:
            response = chat(
                model=self.CHAT_MODEL,
                messages=[
                    {"role": "system", "content": "You are a bookstore assistant. Answer questions about "
                     "books, reading, or using a bookstore. For unrelated questions, briefly steer the "
                     "conversation back to those topics. You have no access to private accounts, "
                     "store records, or team information."},
                    {"role": "user", "content": question},
                ],
            )
        except ResponseError as error:
            raise self._model_error(error, self.CHAT_MODEL) from error
        if not response.message.content:
            raise ValueError("Ollama returned an empty answer.")
        return response.message.content
