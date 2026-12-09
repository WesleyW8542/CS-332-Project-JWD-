import sqlite3
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .catalog_vectors import INDEX_PATH
from .chat_ui import show_chat
from .integrations import Chat
from .ollama_provider import OllamaChatProvider

from . import money
from .admin import add_book_dialog, edit_store_information
from .auth_ui import voice_session
from .account_ui import deposit_funds, reopen_account, show_account
from .accounts import Accounts
from .catalog import Catalog
from .image_search import read_image
from .models import Account, Book, Role
from .review_ui import manage_terms, show_order_lists, show_reviews
from .reviews import Reviews
from .storage import Store


def configure_styles(root: tk.Tk) -> None:
    style = ttk.Style(root)
    style.theme_use("clam")
    ink = "#172d2a"
    muted = "#4b645c"
    paper = "#fbfaf6"
    white = "#ffffff"
    forest = "#17493c"
    style.configure(".", font=("Segoe UI", 10), foreground=ink, background=paper)
    style.configure("Page.TFrame", background=paper)
    style.configure("Header.TFrame", background=forest)
    style.configure("Header.TLabel", background=forest, foreground=white,
                    font=("Georgia", 25, "bold"))
    style.configure("Balance.TLabel", background=forest, foreground=white,
                    font=("Segoe UI", 12, "bold"))
    style.configure("Section.TLabel", font=("Georgia", 18, "bold"))
    style.configure("Muted.TLabel", foreground=muted)
    style.configure("Card.TFrame", background=white, relief="solid", borderwidth=1)
    style.configure("CardTitle.TLabel", background=white, font=("Georgia", 17, "bold"))
    style.configure("CardText.TLabel", background=white, foreground=muted)
    style.configure("CardPrice.TLabel", background=white, font=("Segoe UI", 13, "bold"))
    style.configure("TButton", padding=(14, 8))
    style.configure("Accent.TButton", background=forest, foreground=white)
    style.map("Accent.TButton",
              background=[("disabled", "#e2e8e3"), ("pressed", "#10372d"), ("active", "#216451")],
              foreground=[("disabled", "#4b645c")])
    style.configure("TEntry", fieldbackground=white, padding=8)
    style.configure("Treeview", background=white, fieldbackground=white, rowheight=38)
    style.configure("Treeview.Heading", background="#e8eee8", padding=(6, 8),
                    font=("Segoe UI", 10, "bold"))
    style.map("Treeview", background=[("selected", "#cde5d8")],
              foreground=[("selected", ink)])
    style.configure("Success.TLabel", foreground="#176140")
    style.configure("Warning.TLabel", foreground="#a02e20")


def launch(store: Store, *, demo: bool = False, actor: Account | None = None) -> None:
    provider = OllamaChatProvider(store, None if demo else INDEX_PATH)
    while True:
        changed, actor = run_window(store, demo, actor, provider)
        if not changed:
            return


def run_window(
    store: Store, demo: bool, actor: Account | None, provider: OllamaChatProvider
) -> tuple[bool, Account | None]:
    next_actor = actor
    session_changed = False
    catalog = Catalog(store, on_change=provider.catalog_search.invalidate)
    accounts = Accounts(store)
    reviews = Reviews(store)
    chat = Chat(provider, account=actor)

    chat_role = (
        actor.role
        if actor is not None
        else Role.VISITOR
    )

    customer = actor if actor and actor.role in (Role.CUSTOMER, Role.VIP) else None
    root = tk.Tk()
    root.title("Smart Bookstore")
    root.geometry("1060x620")
    root.minsize(800, 490)
    configure_styles(root)

    header = ttk.Frame(root, style="Header.TFrame", padding=(26, 18))
    header.pack(fill="x")
    ttk.Label(header, text="Smart Bookstore", style="Header.TLabel").pack(side="left")
    balance = tk.StringVar()
    ttk.Label(header, textvariable=balance, style="Balance.TLabel").pack(side="right")

    page = ttk.Frame(root, style="Page.TFrame", padding=(26, 20))
    page.pack(fill="both", expand=True)
    page.columnconfigure(0, weight=1)
    page.rowconfigure(1, weight=1)

    toolbar = ttk.Frame(page)
    toolbar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 18))
    ttk.Label(toolbar, text="Search by title, author, or category").pack(anchor="w", pady=(0, 5))
    search_row = ttk.Frame(toolbar)
    search_row.pack(fill="x")
    query = ttk.Entry(search_row)
    query.pack(side="left", fill="x", expand=True)

    filter_row = ttk.Frame(toolbar)
    filter_row.pack(fill="x", pady=(12, 0))
    ttk.Button(
        search_row,
        text="Chat assistant",
        command=lambda: show_chat(
            root,
            chat,
            chat_role,
        ),
    ).pack(side="left")


    def add_filter(label: str, options: list[str]) -> ttk.Combobox:
        field = ttk.Frame(filter_row)
        field.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Label(field, text=label).pack(anchor="w")
        control = ttk.Combobox(field, state="readonly", values=options, width=15)
        control.current(0)
        control.pack(fill="x", pady=(4, 0))
        return control

    category = add_filter("Category", ["Any category"])
    author = add_filter("Author", ["Any author"])
    year_label = "Publication year" if demo else "Year"
    year = add_filter(year_label, ["Any year"])

    def refresh_filters() -> None:
        books = catalog.browse()
        categories = sorted({book.category for book in books})
        authors = sorted({book.author for book in books})
        years = sorted({book.year for book in books if book.year is not None})
        category.configure(values=["Any category", *categories])
        author.configure(values=["Any author", *authors])
        year.configure(values=["Any year", *map(str, years)])

    catalog_panel = ttk.Frame(page)
    catalog_panel.grid(row=1, column=0, sticky="nsew", padx=(0, 18))
    heading = tk.StringVar()
    ttk.Label(catalog_panel, textvariable=heading, style="Section.TLabel").pack(anchor="w")
    count = tk.StringVar()
    ttk.Label(catalog_panel, textvariable=count, style="Muted.TLabel").pack(anchor="w", pady=(3, 10))

    table = ttk.Frame(catalog_panel)
    table.pack(fill="both", expand=True)
    results = ttk.Treeview(table, columns=("title", "author", "price"),
                           show="headings", selectmode="browse")
    results.heading("title", text="Title", anchor="w")
    results.heading("author", text="Author", anchor="w")
    results.heading("price", text="List price", anchor="e")
    results.column("title", width=225, minwidth=140)
    results.column("author", width=135, minwidth=100)
    results.column("price", width=85, minwidth=85, stretch=False, anchor="e")
    scrollbar = ttk.Scrollbar(table, orient="vertical", command=results.yview)
    results.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    results.pack(side="left", fill="both", expand=True)

    card = ttk.Frame(page, style="Card.TFrame", padding=16, width=250)
    card.grid(row=1, column=1, sticky="nsew")
    card.grid_propagate(False)
    card.columnconfigure(0, weight=1)
    card.rowconfigure(4, weight=1)
    title = tk.StringVar()
    details = tk.StringVar()
    price = tk.StringVar()
    ttk.Label(card, text="BOOK DETAILS", style="CardText.TLabel").grid(row=0, sticky="w")
    ttk.Label(card, textvariable=title, style="CardTitle.TLabel", wraplength=210).grid(
        row=1, sticky="w", pady=(12, 6)
    )
    ttk.Label(card, textvariable=details, style="CardText.TLabel", wraplength=210).grid(
        row=2, sticky="w"
    )
    ttk.Label(card, textvariable=price, style="CardPrice.TLabel").grid(
        row=3, sticky="w", pady=(12, 0)
    )
    feedback = tk.StringVar()
    feedback_label = ttk.Label(page, textvariable=feedback, wraplength=720)
    feedback_label.grid(row=2, column=0, columnspan=2, sticky="w", pady=(12, 0))

    def update_balance() -> None:
        if customer:
            role_label = "VIP customer" if customer.role is Role.VIP else "Registered customer"
            status = "  |  Suspended" if customer.suspended else ""
            balance.set(f"{role_label}{' demo' if demo else ''}  |  {money(customer.balance_cents)}{status}")
            deposit_button.state(["disabled"] if customer.suspended else ["!disabled"])
        elif actor and actor.role is Role.ADMIN:
            balance.set("Super-user demo" if demo else "Super-user")
        else:
            balance.set("Project Gutenberg")

    def selected_book() -> Book | None:
        selection = results.selection()
        return store.books[selection[0]] if selection else None

    viewer_id = actor.id if actor else "@visitor"
    last_viewed_id = None

    def record_selection(_event=None) -> None:
        nonlocal last_viewed_id
        book = selected_book()
        book_id = book.id if book else None
        if book_id is not None and book_id != last_viewed_id:
            try:
                with store.change_activity():
                    catalog.open_book(book_id, viewer_id)
            except sqlite3.Error as error:
                feedback_label.configure(style="Warning.TLabel")
                feedback.set(str(error))
        last_viewed_id = book_id
        update_details()

    def update_details() -> None:
        book = selected_book()
        title.set(book.title if book else "Select a book")
        if book is None:
            details.set("")
            price.set("")
            buy.configure(text="Buy selected book" if demo else "Open free ebook")
            buy.state(["disabled"])
            review_button.state(["disabled"])
            similar_button.state(["disabled"])
            return
        date_label = "Gutenberg release" if book.source_url else "Published"
        year_text = f"\n{date_label} {book.year}" if book.year is not None else ""
        description = f"\n\n{book.description[:200]}" if book.description else ""
        details.set(f"{book.author}\n{book.category}{year_text}{description}")
        if book.source_url:
            price.set("Free ebook")
        elif customer and customer.role is Role.VIP:
            total = accounts.purchase_price(book.price_cents, customer.role)
            price.set(f"VIP price  {money(total)}\n10% off list price")
        else:
            price.set(f"List price  {money(book.price_cents)}")
        buy.configure(text="Open free ebook" if book.source_url else "Buy selected book")
        review_button.state(["!disabled"])
        similar_button.state(["!disabled"])
        can_buy = customer is not None and not customer.suspended
        buy.state(["!disabled"] if book.source_url or can_buy else ["disabled"])

    def show(books: list[Book], label: str) -> None:
        nonlocal last_viewed_id
        last_viewed_id = None
        children = results.get_children()
        if children:
            results.delete(*children)
        for book in books[:250]:
            results.insert("", "end", iid=book.id,
                           values=(book.title, book.author, "Free" if book.source_url else money(book.price_cents)))
        heading.set(label)
        if len(books) > 250:
            count.set(f"Showing 250 of {len(books):,} titles. Search or filter to narrow results.")
        else:
            count.set(f"{len(books)} titles" if books else "No books match these criteria.")
        update_details()

    def reset_filters() -> None:
        for control in (category, author, year):
            control.current(0)

    def browse() -> None:
        query.delete(0, tk.END)
        selected_author = author.get() if author.current() > 0 else ""
        books = catalog.browse(
            category=category.get() if category.current() > 0 else "",
            author=selected_author,
            year=int(year.get()) if year.current() > 0 else None,
        )
        if selected_author:
            books = [book for book in books if book.author == selected_author]
        show(books, "Browse results")

    def search(_event=None) -> None:
        reset_filters()
        keywords = query.get().strip()
        show(catalog.search(keywords), "Search results" if keywords else "All books")

    def search_image() -> None:
        filename = filedialog.askopenfilename(
            parent=root, filetypes=[("Book images", "*.jpg *.jpeg *.png")]
        )
        if not filename:
            return
        try:
            matches = catalog.search(query.get().strip(), read_image(Path(filename)))
        except (OSError, ValueError) as error:
            messagebox.showerror("Image search", str(error), parent=root)
            return
        reset_filters()
        show(matches, "Image search results")

    def recommend() -> None:
        reset_filters()
        query.delete(0, tk.END)
        show(catalog.recommendations(actor), "Recommended books")

    def checkout() -> None:
        book = selected_book()
        if book is None:
            return
        if book.source_url:
            if not webbrowser.open(book.source_url):
                feedback_label.configure(style="Warning.TLabel")
                feedback.set(f"Could not open the browser. Visit {book.source_url}")
            return
        if customer is None:
            return
        total = accounts.purchase_price(book.price_cents, customer.role)
        fine_text = ""
        if total > customer.balance_cents:
            fine_text = "\nA $1.00 fine will apply and the account will be suspended."
        if not messagebox.askyesno(
            "Confirm purchase", f"Buy {book.title} for {money(total)}?{fine_text}", parent=root
        ):
            return
        try:
            with store.change_activity():
                sale = accounts.checkout(customer.id, book.id)
        except (ValueError, PermissionError, sqlite3.Error) as error:
            feedback_label.configure(style="Warning.TLabel")
            feedback.set(str(error))
            return
        message = f"Purchased {book.title} for {money(sale.total_cents)}."
        if sale.fine_cents:
            message += f" A {money(sale.fine_cents)} fine was charged."
        if sale.suspended:
            message += " Account suspended. Contact a super-user to reopen it."
        feedback_label.configure(style="Warning.TLabel" if sale.suspended else "Success.TLabel")
        feedback.set(message)
        update_balance()
        update_details()

    def similar_books() -> None:
        book = selected_book()
        if book:
            show(catalog.read_alikes(book), f"Similar to {book.title}")

    def open_reviews() -> None:
        book = selected_book()
        if book:
            show_reviews(root, reviews, book, viewer_id)
            update_balance()
            update_details()

    def add_book() -> None:
        nonlocal last_viewed_id
        book = add_book_dialog(root, catalog, actor)
        if book is None:
            return
        refresh_filters()
        reset_filters()
        query.delete(0, tk.END)
        show([book], "New catalog entry")
        last_viewed_id = book.id
        results.selection_set(book.id)
        feedback_label.configure(style="Success.TLabel")
        feedback.set(f"Added {book.title} to the catalog.")

    def switch_session(new_actor: Account | None) -> None:
        nonlocal next_actor, session_changed
        next_actor = new_actor
        session_changed = True
        root.destroy()

    def sign_in() -> None:
        account = voice_session(root, store)
        if account is not None:
            switch_session(account)

    def add_funds() -> None:
        if customer:
            message = deposit_funds(root, accounts, customer)
            if message:
                feedback_label.configure(style="Success.TLabel")
                feedback.set(message)
                update_balance()

    def manage_reopening() -> None:
        if actor:
            message = reopen_account(root, accounts, actor)
            if message:
                feedback_label.configure(style="Success.TLabel")
                feedback.set(message)

    if not demo and actor is None:
        ttk.Button(header, text="Sign in", command=sign_in).pack(side="right", padx=(0, 8))
        ttk.Button(header, text="Register", command=lambda: voice_session(root, store, register=True)).pack(
            side="right", padx=(0, 8)
        )
    elif not demo:
        ttk.Button(header, text="Sign out", command=lambda: switch_session(None)).pack(
            side="right", padx=(0, 8)
        )

    if customer:
        deposit_button = ttk.Button(header, text="Add funds", command=add_funds)
        deposit_button.pack(side="right", padx=(0, 12))
        ttk.Button(header, text="My account",
                   command=lambda: show_account(root, accounts, customer)).pack(side="right", padx=(0, 8))

    if actor and actor.role is Role.ADMIN and not actor.suspended:
        admin_actions = ttk.Frame(toolbar)
        admin_actions.pack(anchor="e", pady=(8, 0))
        ttk.Button(admin_actions, text="Reopen account", command=manage_reopening).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(admin_actions, text="Prohibited words",
                   command=lambda: manage_terms(root, reviews, actor)).pack(side="left", padx=(0, 8))
        ttk.Button(admin_actions, text="Order lists",
                   command=lambda: show_order_lists(root, reviews)).pack(side="left", padx=(0, 8))
        ttk.Button(admin_actions, text="Store and team info",
                   command=lambda: edit_store_information(root, store, actor)).pack(side="left", padx=(0, 8))
        ttk.Button(admin_actions, text="Add book", command=add_book).pack(side="left")

    buy = ttk.Button(card, text="Buy selected book", style="Accent.TButton", command=checkout)
    buy.grid(row=5, sticky="ew")
    review_button = ttk.Button(card, text="Ratings and reviews", command=open_reviews)
    review_button.grid(row=6, sticky="ew", pady=(6, 0))
    similar_button = ttk.Button(card, text="Find similar books", command=similar_books)
    similar_button.grid(row=7, sticky="ew", pady=(6, 0))
    ttk.Button(search_row, text="Search", style="Accent.TButton", command=search).pack(
        side="left", padx=8
    )
    ttk.Button(search_row, text="Search by image", command=search_image).pack(
        side="left", padx=(0, 8)
    )
    ttk.Button(search_row, text="Recommendations", command=recommend).pack(side="left")
    ttk.Button(filter_row, text="Browse", command=browse).pack(side="left", anchor="s")
    results.bind("<<TreeviewSelect>>", record_selection)
    query.bind("<Return>", search)
    update_balance()
    refresh_filters()
    recommend()
    query.focus_set()
    root.mainloop()
    return session_changed, next_actor

