"""Per-account shopping carts backed by the shared Store state."""

from .accounts import Accounts
from .models import Account, Book, Role
from .storage import Store


class Cart:
    def __init__(self, store: Store):
        self.store = store

    def _active_customer(self, account: Account) -> None:
        if (
            self.store.accounts.get(account.id) is not account
            or account.suspended
            or account.role not in (Role.CUSTOMER, Role.VIP)
        ):
            raise PermissionError("Sign in as an active customer to use the cart.")

    def add(self, account: Account, book_id: str) -> None:
        self._active_customer(account)
        book = self.store.books.get(book_id)
        if book is None:
            raise ValueError("Book does not exist.")
        if book.price_cents <= 0:
            raise ValueError("Free ebooks do not need to be added to the cart.")
        items = self.store.carts.setdefault(account.id, [])
        if book_id in items:
            raise ValueError("That book is already in your cart.")
        items.append(book_id)

    def discard(self, account_id: str, book_id: str) -> None:
        items = self.store.carts.get(account_id, [])
        if book_id in items:
            items.remove(book_id)
        if not items:
            self.store.carts.pop(account_id, None)

    def remove(self, account: Account, book_id: str) -> None:
        self._active_customer(account)
        if book_id not in self.store.carts.get(account.id, []):
            raise ValueError("That book is not in your cart.")
        self.discard(account.id, book_id)

    def contains(self, account_id: str, book_id: str) -> bool:
        return book_id in self.store.carts.get(account_id, [])

    def items(self, account_id: str) -> list[Book]:
        return [
            self.store.books[book_id]
            for book_id in self.store.carts.get(account_id, [])
            if book_id in self.store.books
        ]

    def total_cents(self, account: Account) -> int:
        return sum(
            Accounts.purchase_price(book.price_cents, account.role)
            for book in self.items(account.id)
        )
