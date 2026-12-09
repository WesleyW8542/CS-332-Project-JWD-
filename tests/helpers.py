from bookstore.models import Account, Book, Role
from bookstore.storage import Store


def make_store(*, books=None, accounts=None) -> Store:
    store = Store()
    for book in books or [Book("B001", "Test Book", "A. Author", "Fiction", 1900, 800)]:
        store.books[book.id] = book
    for account in accounts or []:
        store.accounts[account.id] = account
    return store


def admin() -> Account:
    return Account("root", Role.ADMIN)
