import argparse
import csv
from getpass import getpass
import sqlite3

from . import money
from .activity import Activity
from .gutenberg import download_catalog, load_books
from .models import Account, Role
from .storage import LocalCatalog, Store, demo_store


def prepare_demo_accounts(store: Store) -> dict[str, Account]:
    """Put every demo role in one store so the UI can switch sessions safely."""
    customer = store.accounts["demo-customer"]
    customer.role = Role.CUSTOMER
    accounts = {
        customer.id: customer,
        "demo-vip": Account("demo-vip", Role.VIP, balance_cents=1200),
        "demo-admin": Account("demo-admin", Role.ADMIN),
        "demo-suspended": Account(
            "demo-suspended", Role.CUSTOMER, balance_cents=-50, suspended=True
        ),
    }
    store.accounts.update(accounts)
    return accounts


def main() -> None:
    parser = argparse.ArgumentParser(description="Smart Bookstore")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sync-gutenberg", action="store_true", help="Download the official catalog")
    mode.add_argument("--demo", action="store_true", help="Use the sample catalog to test checkout")
    mode.add_argument("--demo-vip", action="store_true", help="Try checkout as a VIP customer")
    mode.add_argument("--demo-admin", action="store_true", help="Try adding books as a super-user")
    mode.add_argument("--provision-admin", metavar="USERNAME", help="Enroll a local super-user by voice")
    mode.add_argument("--set-password", metavar="USERNAME", help="Set a password for a saved account")
    parser.add_argument("--list-books", action="store_true", help="List books without a GUI")
    args = parser.parse_args()

    try:
        if args.sync_gutenberg:
            print("Downloading the Project Gutenberg catalog…", flush=True)
            print(f"Downloaded {download_catalog():,} Project Gutenberg ebooks.")
            return
        demo = args.demo or args.demo_vip or args.demo_admin
        store = demo_store() if demo else Store(books=load_books())
        demo_accounts = prepare_demo_accounts(store) if demo else {}
        if args.demo_admin or not demo:
            store.local_catalog = LocalCatalog()
            store.books.update(store.local_catalog.load())
        if not demo:
            store.activity = Activity()
            store.activity.load(store)
    except FileNotFoundError:
        parser.exit(1, "Catalog missing. Run python -m bookstore --sync-gutenberg first.\n")
    except (OSError, ValueError, csv.Error, sqlite3.Error) as error:
        parser.exit(1, f"Could not prepare the catalog: {error}\n")

    if args.set_password:
        from .passwords import set_account_password

        try:
            password = getpass("Choose a password (at least 8 characters): ")
            if password != getpass("Enter the password again: "):
                raise ValueError("The passwords do not match.")
            account = set_account_password(store, args.set_password, password)
            print(f"Password saved for {account.id}.")
        except (EOFError, ValueError, OSError, sqlite3.Error) as error:
            parser.exit(1, f"Could not set password. {error}\n")
        return

    if args.provision_admin:
        from .passwords import hash_password
        from .voice import PHRASE, VoiceClassifier, record_sample

        try:
            password = getpass("Choose a password (at least 8 characters): ")
            if password != getpass("Enter the password again: "):
                raise ValueError("The passwords do not match.")
            samples = []
            for index in range(1, 4):
                input(f"Press Enter to record sample {index}/3, then say: {PHRASE} ")
                samples.append(record_sample())
            admin = VoiceClassifier(store).enroll(
                args.provision_admin, samples, Role.ADMIN, hash_password(password)
            )
            print(f"Super-user {admin.id} enrolled.")
        except (EOFError, ValueError, OSError, sqlite3.Error) as error:
            parser.exit(1, f"Could not enroll super-user: {error}\n")
        return

    if args.list_books:
        for book in store.books.values():
            price = money(book.price_cents) if book.price_cents > 0 else "Free"
            print(f"{book.title} | {book.author} | {price}")
    else:
        from .desktop import launch

        actor = store.accounts.get("demo-customer")
        if args.demo_admin:
            actor = demo_accounts["demo-admin"]
        elif args.demo_vip:
            actor = demo_accounts["demo-vip"]
        launch(store, demo=demo, actor=actor)


if __name__ == "__main__":
    main()

