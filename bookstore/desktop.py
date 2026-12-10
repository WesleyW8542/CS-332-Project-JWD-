import sqlite3
import tkinter as tk
import webbrowser
from collections import Counter
from pathlib import Path
from textwrap import shorten
from tkinter import filedialog, messagebox, ttk

from . import money
from .account_ui import deposit_funds, reopen_account, show_account
from .accounts import Accounts
from .admin import add_book_dialog, edit_store_information
from .auth_ui import password_session, register_session, voice_session
from .cart import Cart
from .cart_ui import show_cart
from .catalog import Catalog
from .chat_ui import build_chat_panel
from .cover_art import cover_image, has_cover_image
from .cover_fetch import CoverLoader, search_author
from .image_search import read_image
from .integrations import Chat
from .models import Account, Book, Role
from .ollama_provider import OllamaChatProvider
from .review_ui import manage_terms, show_order_lists, show_reviews
from .reviews import Reviews
from .storage import Store
from .theme import (
    ACCENT, BORDER, INK, MUTED, PAPER, WHITE, Pill, ScrollFrame, autohide_scrollbar,
    configure_styles, install_mouse_wheel,
)

PAGE_SIZE = 24
LIST_LIMIT = 250
COVER_SIZE = (132, 192)
DETAIL_COVER_SIZE = (100, 146)
CARD_WIDTH = 172  # cover plus padding and the gap between cards
TOP_CATEGORIES = 8
CHIP_COUNT = 6
PLACEHOLDER = "Search by title, author, or category"
SORTS = (
    "Recommended", "Title A–Z", "Author A–Z", "Price: low to high",
    "Price: high to low", "Newest first", "Top rated",
)


DEMO_ROLE_ORDER = {Role.CUSTOMER: 0, Role.VIP: 1, Role.ADMIN: 2}
DEMO_ROLE_LABELS = {
    Role.CUSTOMER: "Registered customer",
    Role.VIP: "VIP customer",
    Role.ADMIN: "Super-user",
}


def demo_sign_in_accounts(store: Store) -> list[Account]:
    """Active demo identities shown after signing out; suspended users stay hidden."""
    return sorted(
        (
            account for account in store.accounts.values()
            if not account.suspended and account.role in DEMO_ROLE_ORDER
        ),
        key=lambda account: (DEMO_ROLE_ORDER[account.role], account.id),
    )


def demo_account_label(account: Account) -> str:
    return f"{DEMO_ROLE_LABELS[account.role]} ({account.id})"


def display_author(author: str) -> str:
    """'Hardy, Thomas, 1840-1928; Other' -> 'Thomas Hardy and others' for cards and details."""
    name = search_author(author) or author
    return f"{name} and others" if ";" in author and name != author else name


def launch(store: Store, *, demo: bool = False, actor: Account | None = None) -> None:
    while True:
        changed, actor = run_window(store, demo, actor)
        if not changed:
            return


def run_window(store: Store, demo: bool, actor: Account | None) -> tuple[bool, Account | None]:
    return BookstoreWindow(store, demo, actor).run()


class BookstoreWindow:
    def __init__(self, store: Store, demo: bool, actor: Account | None):
        self.store = store
        self.demo = demo
        self.actor = actor
        self.next_actor = actor
        self.session_changed = False
        self.catalog = Catalog(store)
        self.accounts = Accounts(store)
        self.cart = Cart(store)
        self.reviews = Reviews(store)
        self.chat = Chat(OllamaChatProvider(store))
        self.chat_role = actor.role if actor is not None else Role.VISITOR
        self.customer = actor if actor and actor.role in (Role.CUSTOMER, Role.VIP) else None
        self.viewer_id = actor.id if actor else "@visitor"

        # What the main area shows: a view (home, all, search...) plus filters and sort.
        self.view = "home"
        self.base_books: list[Book] = []
        self.shown = PAGE_SIZE
        self.mode = "grid"
        self.columns = 0
        self.selected_id: str | None = None
        self.last_viewed_id: str | None = None
        self.cards: dict[str, tk.Frame] = {}
        self.syncing_table = False
        self.placeholder_on = False
        self.relayout_job = None

        self.root = tk.Tk()
        self.root.title("Smart Bookstore")
        self.root.geometry("1280x820")
        self.root.minsize(1000, 700)
        self.root.configure(background=PAPER)
        configure_styles(self.root)
        ttk.Style(self.root).configure("Placeholder.TEntry", foreground=MUTED)
        install_mouse_wheel(self.root)
        self.covers = CoverLoader(self.root)

        self.build_topbar()
        self.line(self.root)
        self.build_nav()
        self.line(self.root)
        self.build_page_header()
        self.line(self.root)
        self.build_status()
        self.build_body()

        self.root.bind("<Control-f>", self.focus_search)
        self.root.bind("<Escape>", self.on_escape)
        self.update_balance()
        self.refresh_filter_options()
        self.show_home()

    def run(self) -> tuple[bool, Account | None]:
        self.root.mainloop()
        self.covers.close()
        return self.session_changed, self.next_actor

    # ----- layout -----------------------------------------------------------------

    @staticmethod
    def line(parent: tk.Misc, **pack) -> ttk.Frame:
        rule = ttk.Frame(parent, style="Line.TFrame", height=1)
        rule.pack(fill="x", **pack)
        return rule

    def build_topbar(self) -> None:
        bar = ttk.Frame(self.root, padding=(28, 14))
        bar.pack(fill="x")
        bar.columnconfigure(1, weight=1)
        ttk.Label(bar, text="Smart Bookstore", style="Logo.TLabel").grid(row=0, column=0, sticky="w")

        search = ttk.Frame(bar)
        search.grid(row=0, column=1, padx=40, sticky="ew")
        self.query = ttk.Entry(search)
        self.query.pack(side="left", fill="x", expand=True)
        ttk.Button(search, text="Search", style="Search.TButton", command=self.search).pack(side="left")
        ttk.Button(search, text="Search by image", command=self.search_image).pack(side="left", padx=(10, 0))
        self.query.bind("<Return>", self.search)
        self.query.bind("<FocusIn>", self.hide_placeholder)
        self.query.bind("<FocusOut>", lambda _e: self.show_placeholder())
        self.show_placeholder()

        account = ttk.Frame(bar)
        account.grid(row=0, column=2, sticky="e")
        if self.actor is None:
            if self.demo:
                demo_menu = tk.Menu(self.root, tearoff=False)
                for demo_account in demo_sign_in_accounts(self.store):
                    demo_menu.add_command(
                        label=demo_account_label(demo_account),
                        command=lambda selected=demo_account: self.switch_session(selected),
                    )
                ttk.Menubutton(
                    account, text="Sign in  ▾", menu=demo_menu, style="Accent.TMenubutton"
                ).pack(side="left", padx=(0, 16))
            else:
                ttk.Button(account, text="Register", style="Nav.TButton",
                           command=lambda: register_session(self.root, self.store)).pack(
                    side="left", padx=(0, 10))
                sign_in_menu = tk.Menu(self.root, tearoff=False)
                sign_in_menu.add_command(label="Password", command=self.sign_in_password)
                sign_in_menu.add_command(label="Voice", command=self.sign_in)
                ttk.Menubutton(
                    account, text="Sign in  ▾", menu=sign_in_menu, style="Accent.TMenubutton"
                ).pack(side="left", padx=(0, 16))
        if self.customer:
            ttk.Button(account, text="My account", style="Nav.TButton",
                       command=lambda: show_account(self.root, self.accounts, self.customer)).pack(
                side="left", padx=(0, 10))
            self.deposit_button = ttk.Button(account, text="Add funds", style="Nav.TButton",
                                             command=self.add_funds)
            self.deposit_button.pack(side="left", padx=(0, 10))
            self.cart_text = tk.StringVar(self.root)
            ttk.Button(
                account, textvariable=self.cart_text, style="Nav.TButton", command=self.open_cart
            ).pack(side="left", padx=(0, 16))
        if self.actor is not None:
            ttk.Button(account, text="Sign out", style="Nav.TButton",
                       command=lambda: self.switch_session(None)).pack(side="left", padx=(0, 16))

        # An outlined box like a cart total: who is signed in and their balance.
        box = tk.Frame(account, background=PAPER, highlightthickness=1,
                       highlightbackground="#8a867e", padx=14, pady=5)
        box.pack(side="left")
        self.balance_role = tk.StringVar()
        self.balance_amount = tk.StringVar()
        ttk.Label(box, textvariable=self.balance_role, style="BalanceRole.TLabel").pack(anchor="e")
        self.balance_label = ttk.Label(box, textvariable=self.balance_amount, style="Balance.TLabel")
        self.balance_label.pack(anchor="e")

    def build_nav(self) -> None:
        nav = ttk.Frame(self.root, padding=(24, 0))
        nav.pack(fill="x")
        self.nav_items: dict[str, tuple[ttk.Button, ttk.Frame]] = {}

        def item(key: str, label: str, command) -> None:
            holder = ttk.Frame(nav)
            holder.pack(side="left", padx=(0, 22))
            button = ttk.Button(holder, text=label, style="Nav.TButton", command=command)
            button.pack()
            underline = ttk.Frame(holder, style="Underline.TFrame", height=2)
            self.nav_items[key] = (button, underline)

        item("home", "⌂  Home", self.show_home)
        item("all", "All books", self.show_all)
        item("recommended", "✦  Recommendations", self.recommend)
        item("top", "★  Top rated", self.top_rated)

        self.category_menu = tk.Menu(self.root, tearoff=False)
        categories = ttk.Menubutton(nav, text="Categories  ▾", menu=self.category_menu,
                                    style="Nav.TMenubutton")
        categories.pack(side="left", padx=(0, 22))

        if self.actor and self.actor.role is Role.ADMIN and not self.actor.suspended:
            admin_menu = tk.Menu(self.root, tearoff=False)
            admin_menu.add_command(label="Add book…", command=self.add_book)
            admin_menu.add_command(label="Reopen account…", command=self.manage_reopening)
            admin_menu.add_command(label="Prohibited words…",
                                   command=lambda: manage_terms(self.root, self.reviews, self.actor))
            admin_menu.add_command(label="Order lists",
                                   command=lambda: show_order_lists(self.root, self.reviews))
            admin_menu.add_command(label="Store and team info…",
                                   command=lambda: edit_store_information(self.root, self.store, self.actor))
            ttk.Menubutton(nav, text="Admin tools  ▾", menu=admin_menu, style="Nav.TMenubutton").pack(side="left")

        self.assistant_button = ttk.Button(nav, text="Chat assistant  ›", style="AccentNav.TButton",
                                           command=self.open_assistant)
        self.assistant_button.pack(side="right")

    def build_page_header(self) -> None:
        header = ttk.Frame(self.root, padding=(28, 14, 28, 14))
        header.pack(fill="x")
        self.crumb = tk.StringVar()
        ttk.Label(header, textvariable=self.crumb, style="Crumb.TLabel").pack(anchor="w")
        self.title = tk.StringVar()
        ttk.Label(header, textvariable=self.title, style="Title.TLabel").pack(anchor="w", pady=(2, 10))
        self.chip_row = ttk.Frame(header)
        self.chip_row.pack(anchor="w")
        self.chips: dict[str, Pill] = {}

    def build_status(self) -> None:
        status = ttk.Frame(self.root, padding=(28, 6))
        status.pack(side="bottom", fill="x")
        self.feedback = tk.StringVar()
        self.feedback_label = ttk.Label(status, textvariable=self.feedback, wraplength=1000)
        self.feedback_label.pack(side="left")
        self.line(self.root, side="bottom")

    def build_body(self) -> None:
        body = ttk.Frame(self.root)
        body.pack(fill="both", expand=True)
        body.rowconfigure(0, weight=1)
        body.columnconfigure(2, weight=1)
        self.body = body

        self.sidebar = ScrollFrame(body, width=250)
        self.sidebar.grid(row=0, column=0, sticky="ns")
        self.sidebar.grid_propagate(False)
        self.sidebar.pack_propagate(False)
        ttk.Frame(body, style="Line.TFrame", width=1).grid(row=0, column=1, sticky="ns")
        self.build_filters(self.sidebar.inner)

        main = ttk.Frame(body)
        main.grid(row=0, column=2, sticky="nsew")
        self.build_main(main)

        self.right_line = ttk.Frame(body, style="Line.TFrame", width=1)
        self.details = ttk.Frame(body, style="Card.TFrame", padding=18, width=310)
        self.details.grid_propagate(False)
        self.build_details(self.details)
        self.dock = ttk.Frame(body, style="Page.TFrame", width=350)
        self.dock.pack_propagate(False)
        self.build_dock(self.dock)

    def sidebar_section(self, parent: tk.Misc, title: str) -> ttk.Frame:
        section = ttk.Frame(parent, padding=(28, 14, 20, 10))
        section.pack(fill="x")
        head = ttk.Frame(section)
        head.pack(fill="x")
        ttk.Label(head, text=title, style="SidebarHeading.TLabel").pack(side="left")
        content = ttk.Frame(section)
        content.pack(fill="x", pady=(8, 0))
        toggle = ttk.Button(head, text="˄", style="Icon.TButton")
        toggle.pack(side="right")

        def flip() -> None:
            if content.winfo_manager():
                content.pack_forget()
                toggle.configure(text="˅")
            else:
                content.pack(fill="x", pady=(8, 0))
                toggle.configure(text="˄")
        toggle.configure(command=flip)
        self.line(parent)
        return content

    def build_filters(self, parent: tk.Misc) -> None:
        self.category_box = self.sidebar_section(parent, "Category")
        self.category_vars: dict[str, tk.BooleanVar] = {}

        availability = self.sidebar_section(parent, "Show only")
        self.free_only = tk.BooleanVar(self.root)
        self.sale_only = tk.BooleanVar(self.root)
        self.free_count = tk.StringVar()
        self.sale_count = tk.StringVar()
        for text, var, count in (("Free ebooks", self.free_only, self.free_count),
                                 ("For sale", self.sale_only, self.sale_count)):
            row = ttk.Frame(availability)
            row.pack(fill="x")
            ttk.Checkbutton(row, text=text, variable=var, command=self.filters_changed).pack(side="left")
            ttk.Label(row, textvariable=count, style="Muted.TLabel").pack(side="left", padx=(4, 0))

        more = self.sidebar_section(parent, "Author and year")
        ttk.Label(more, text="Author", style="Muted.TLabel").pack(anchor="w")
        self.author = ttk.Combobox(more, state="readonly", values=["Any author"])
        self.author.current(0)
        self.author.pack(fill="x", pady=(3, 8))
        year_label = "Publication year" if self.demo else "Year"
        ttk.Label(more, text=year_label, style="Muted.TLabel").pack(anchor="w")
        self.year = ttk.Combobox(more, state="readonly", values=["Any year"])
        self.year.current(0)
        self.year.pack(fill="x", pady=(3, 0))
        for control in (self.author, self.year):
            control.bind("<<ComboboxSelected>>", lambda _e: self.filters_changed())

        footer = ttk.Frame(parent, padding=(28, 12))
        footer.pack(fill="x")
        ttk.Button(footer, text="Clear all filters", style="Link.TButton",
                   command=self.clear_filters).pack(anchor="w")

    def build_main(self, main: ttk.Frame) -> None:
        toolbar = ttk.Frame(main, padding=(24, 10, 24, 8))
        toolbar.pack(fill="x")
        self.count = tk.StringVar()
        ttk.Label(toolbar, textvariable=self.count, style="Muted.TLabel").pack(side="left")
        self.list_toggle = ttk.Button(toolbar, text="☰", style="Icon.TButton",
                                      command=lambda: self.set_mode("list"))
        self.list_toggle.pack(side="right")
        self.grid_toggle = ttk.Button(toolbar, text="⊞", style="Icon.TButton",
                                      command=lambda: self.set_mode("grid"))
        self.grid_toggle.pack(side="right", padx=(12, 2))
        self.sort = ttk.Combobox(toolbar, state="readonly", width=24,
                                 values=[f"Sort by: {name}" for name in SORTS])
        self.sort.current(0)
        self.sort.pack(side="right")
        self.sort.bind("<<ComboboxSelected>>", lambda _e: self.render())
        ttk.Frame(main, style="Line.TFrame", height=1).pack(fill="x", padx=24)

        self.content = ttk.Frame(main)
        self.content.pack(fill="both", expand=True)
        self.grid_area = ScrollFrame(self.content)
        self.grid_area.canvas.bind("<Configure>", self.on_grid_resize, add="+")

        self.table = ttk.Frame(self.content, padding=(24, 14, 24, 10))
        self.results = ttk.Treeview(self.table, columns=("title", "author", "category", "price"),
                                    show="headings", selectmode="browse")
        for column, text, width, anchor in (("title", "Title", 220, "w"), ("author", "Author", 140, "w"),
                                            ("category", "Category", 110, "w"),
                                            ("price", "Price", 80, "e")):
            self.results.heading(column, text=text, anchor=anchor)
            self.results.column(column, width=width, minwidth=80, anchor=anchor,
                                stretch=column != "price")
        self.results.tag_configure("alternate", background="#f8f7f4")
        table_scroll = ttk.Scrollbar(self.table, orient="vertical", command=self.results.yview)
        self.results.pack(side="left", fill="both", expand=True)
        self.results.configure(yscrollcommand=autohide_scrollbar(table_scroll, self.results))
        self.results.bind("<Configure>", self.fit_table_columns)
        self.results.bind("<<TreeviewSelect>>", self.on_table_select)
        self.results.bind("<Double-1>", lambda _e: self.open_reviews())

    def fit_table_columns(self, event) -> None:
        # Treeview columns never shrink on their own; share the width out so none clip.
        price = 80
        rest = max(240, event.width - price - 4)
        self.results.column("title", width=int(rest * 0.45))
        self.results.column("author", width=int(rest * 0.32))
        self.results.column("category", width=rest - int(rest * 0.45) - int(rest * 0.32))
        self.results.column("price", width=price)

    def build_details(self, panel: ttk.Frame) -> None:
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(1, weight=1)
        head = ttk.Frame(panel, style="Card.TFrame", borderwidth=0)
        head.grid(row=0, sticky="ew")
        ttk.Label(head, text="BOOK DETAILS", style="CardText.TLabel").pack(side="left")
        ttk.Button(head, text="✕", style="Small.TButton", command=self.close_details).pack(side="right")

        frame = ttk.Frame(panel, style="Card.TFrame", borderwidth=0)
        frame.grid(row=1, sticky="nsew", pady=(10, 10))
        summary_scroll = ttk.Scrollbar(frame, orient="vertical")
        self.summary = tk.Text(
            frame, width=1, height=1, wrap="word", state="disabled", background=WHITE,
            foreground=MUTED, font=("Segoe UI", 10), relief="flat", borderwidth=0,
            highlightthickness=0, cursor="arrow", spacing2=2,
        )
        self.summary.pack(side="left", fill="both", expand=True)
        self.summary.configure(yscrollcommand=autohide_scrollbar(summary_scroll, self.summary))
        summary_scroll.configure(command=self.summary.yview)
        self.summary.tag_configure("title", font=("Georgia", 16, "bold"), foreground=INK,
                                   spacing1=12, spacing3=2)
        self.summary.tag_configure("author", font=("Segoe UI", 10), foreground=MUTED, spacing3=6)
        self.summary.tag_configure("stars", font=("Segoe UI", 11), foreground="#c98a0b")
        self.summary.tag_configure("price", font=("Segoe UI", 15), foreground=ACCENT,
                                   spacing1=10, spacing3=2)
        self.summary.tag_configure("note", font=("Segoe UI", 9), foreground=MUTED, spacing3=10)
        self.summary.tag_configure("description", foreground=INK, spacing1=8)
        self.summary_cover = None

        self.buy = ttk.Button(panel, text="Buy book", style="Accent.TButton", command=self.checkout)
        self.buy.grid(row=2, sticky="ew")
        # Secondary actions share rows so the description keeps room on short screens.
        actions = ttk.Frame(panel, style="Card.TFrame", borderwidth=0)
        actions.grid(row=3, sticky="ew", pady=(6, 0))
        actions.columnconfigure((0, 1), weight=1, uniform="actions")
        self.review_button = ttk.Button(actions, text="Ratings & reviews", style="Small.TButton",
                                        command=self.open_reviews)
        self.review_button.grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self.similar_button = ttk.Button(actions, text="Similar books", style="Small.TButton",
                                         command=self.similar_books)
        self.similar_button.grid(row=0, column=1, sticky="ew", padx=(3, 0))
        self.ask_button = ttk.Button(actions, text="Ask the assistant about it", style="Small.TButton",
                                     command=self.ask_assistant_about_book)
        self.ask_button.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self.cart_add_button = ttk.Button(
            actions, text="Add to cart", style="Small.TButton", command=self.add_to_cart
        )
        self.cart_add_button.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self.source_button = ttk.Button(
            actions, text="Open Project Gutenberg source", style="Small.TButton",
            command=self.open_source,
        )
        self.source_button.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))

    def build_dock(self, dock: ttk.Frame) -> None:
        context = ttk.Frame(dock, padding=(10, 0, 10, 8))
        context.pack(side="bottom", fill="x")
        context.columnconfigure((0, 1), weight=1, uniform="context")
        self.chat_about = ttk.Button(context, text="About this book", style="Small.TButton",
                                     command=self.ask_assistant_about_book)
        self.chat_about.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self.chat_similar = ttk.Button(context, text="Similar books", style="Small.TButton",
                                       command=lambda: self.ask_assistant_about_book(True))
        self.chat_similar.grid(row=0, column=1, sticky="ew")
        self.focus_chat = build_chat_panel(dock, self.chat, self.chat_role, self.actor,
                                           self.close_assistant)

    # ----- search box placeholder ---------------------------------------------------

    def show_placeholder(self) -> None:
        if not self.query.get() and self.root.focus_get() is not self.query:
            self.query.insert(0, PLACEHOLDER)
            self.query.configure(style="Placeholder.TEntry")
            self.placeholder_on = True

    def hide_placeholder(self, _event=None) -> None:
        if self.placeholder_on:
            self.query.delete(0, tk.END)
            self.query.configure(style="TEntry")
            self.placeholder_on = False

    def query_text(self) -> str:
        return "" if self.placeholder_on else self.query.get().strip()

    def clear_query(self) -> None:
        self.hide_placeholder()
        self.query.delete(0, tk.END)
        self.show_placeholder()

    def focus_search(self, _event=None) -> str:
        self.query.focus_set()
        self.query.select_range(0, tk.END)
        return "break"

    # ----- data helpers -------------------------------------------------------------

    def ratings(self) -> dict[str, tuple[float, int]]:
        totals: dict[str, list[float]] = {}
        for review in self.store.reviews:
            weight = 2 if review.verified_purchase else 1
            entry = totals.setdefault(review.book_id, [0.0, 0.0, 0])
            entry[0] += review.stars * weight
            entry[1] += weight
            entry[2] += 1
        return {book_id: (points / weight, count) for book_id, (points, weight, count) in totals.items()}

    def price_cents(self, book: Book) -> int:
        if self.customer:
            return self.accounts.purchase_price(book.price_cents, self.customer.role)
        return book.price_cents

    def refresh_filter_options(self) -> None:
        books = self.catalog.browse()
        categories = Counter(book.category for book in books)
        self.top_categories = [name for name, _ in categories.most_common(TOP_CATEGORIES)]
        for widget in self.category_box.winfo_children():
            widget.destroy()
        previous = {name for name, var in self.category_vars.items() if var.get()}
        self.category_vars = {}
        for name in self.top_categories:
            var = tk.BooleanVar(self.root, value=name in previous)
            self.category_vars[name] = var
            row = ttk.Frame(self.category_box)
            row.pack(fill="x")
            ttk.Checkbutton(row, text=shorten(name, 22, placeholder="…"), variable=var,
                            command=self.filters_changed).pack(side="left")
            ttk.Label(row, text=f"({categories[name]:,})", style="Muted.TLabel").pack(
                side="left", padx=(4, 0))

        free = sum(1 for book in books if book.price_cents <= 0)
        self.free_count.set(f"({free:,})")
        self.sale_count.set(f"({len(books) - free:,})")
        authors = sorted({book.author for book in books})
        years = sorted({book.year for book in books if book.year is not None})
        self.author.configure(values=["Any author", *authors])
        self.year.configure(values=["Any year", *map(str, years)])

        self.category_menu.delete(0, tk.END)
        for name, _ in categories.most_common(15):
            self.category_menu.add_command(label=name, command=lambda value=name: self.pick_category(value))

        for chip in self.chips.values():
            chip.destroy()
        self.chips = {}
        for name in self.top_categories[:CHIP_COUNT]:
            chip = Pill(self.chip_row, shorten(name, 24, placeholder="…"), font=("Segoe UI", 9),
                        command=lambda value=name: self.toggle_category(value))
            chip.pack(side="left", padx=(0, 8))
            self.chips[name] = chip

    def active_categories(self) -> set[str]:
        return {name for name, var in self.category_vars.items() if var.get()}

    def filters_active(self) -> bool:
        return bool(self.active_categories() or self.free_only.get() or self.sale_only.get()
                    or self.author.current() > 0 or self.year.current() > 0)

    def filtered(self, books: list[Book]) -> list[Book]:
        categories = self.active_categories()
        author = self.author.get() if self.author.current() > 0 else ""
        year = int(self.year.get()) if self.year.current() > 0 else None
        free, sale = self.free_only.get(), self.sale_only.get()
        return [
            book for book in books
            if (not categories or book.category in categories)
            and (not author or book.author == author)
            and (year is None or book.year == year)
            and (free == sale or (free and book.price_cents <= 0)
                 or (sale and book.price_cents > 0))
        ]

    def sorted_books(self, books: list[Book]) -> list[Book]:
        choice = SORTS[self.sort.current()]
        if choice == "Title A–Z":
            return sorted(books, key=lambda book: book.title.casefold())
        if choice == "Author A–Z":
            return sorted(books, key=lambda book: (book.author.casefold(), book.title.casefold()))
        if choice == "Price: low to high":
            return sorted(books, key=self.price_cents)
        if choice == "Price: high to low":
            return sorted(books, key=self.price_cents, reverse=True)
        if choice == "Newest first":
            return sorted(books, key=lambda book: -(book.year or 0))
        if choice == "Top rated":
            ratings = self.ratings()
            return sorted(books, key=lambda book: tuple(-value for value in ratings.get(book.id, (0, 0))))
        return books

    # ----- views --------------------------------------------------------------------

    def set_view(self, view: str, title: str, books: list[Book], crumb: str = "") -> None:
        self.view = view
        self.title.set(title)
        self.crumb.set(f"Home  /  {crumb or title}")
        self.base_books = books
        self.shown = PAGE_SIZE
        self.render()
        self.grid_area.scroll_to_top()

    def show_home(self) -> None:
        self.reset_filters()
        self.clear_query()
        self.view = "home"
        self.title.set("Find your next great read")
        self.crumb.set("Home")
        self.base_books = self.catalog.browse()
        self.shown = PAGE_SIZE
        self.render()
        self.grid_area.scroll_to_top()

    def show_all(self) -> None:
        self.clear_query()
        self.set_view("all", "All books", self.catalog.browse())

    def recommend(self) -> None:
        self.reset_filters()
        self.clear_query()
        self.set_view("recommended", "Recommended for you", self.catalog.recommendations(self.actor))

    def top_rated(self) -> None:
        self.reset_filters()
        self.clear_query()
        ratings = self.ratings()
        books = [self.store.books[book_id] for book_id in ratings if book_id in self.store.books]
        books.sort(key=lambda book: (-ratings[book.id][0], -ratings[book.id][1]))
        self.set_view("top", "Top rated by readers", books)

    def search(self, _event=None) -> None:
        keywords = self.query_text()
        if not keywords:
            self.show_home()
            return
        self.reset_filters()
        self.set_view("search", f"Results for “{keywords}”", self.catalog.search(keywords),
                      "Search")

    def search_image(self) -> None:
        filename = filedialog.askopenfilename(
            parent=self.root, filetypes=[("Book images", "*.jpg *.jpeg *.png")]
        )
        if not filename:
            return
        try:
            matches = self.catalog.search(self.query_text(), read_image(Path(filename)))
        except (OSError, ValueError) as error:
            messagebox.showerror("Image search", str(error), parent=self.root)
            return
        self.reset_filters()
        self.set_view("image", "Image search results", matches, "Search by image")

    def similar_books(self) -> None:
        book = self.selected_book()
        if book:
            self.reset_filters()
            self.set_view("similar", f"Similar to {book.title}", self.catalog.read_alikes(book),
                          "Similar books")

    def pick_category(self, name: str) -> None:
        for category, var in self.category_vars.items():
            var.set(category == name)
        if name not in self.category_vars:
            # Not in the sidebar's top list: show it directly.
            self.clear_query()
            self.set_view("all", name, self.catalog.browse(category=name), f"Categories  /  {name}")
            return
        self.filters_changed()

    def toggle_category(self, name: str) -> None:
        var = self.category_vars.get(name)
        if var is not None:
            var.set(not var.get())
            self.filters_changed()

    def filters_changed(self) -> None:
        if self.view == "home":
            self.view = "all"
            self.base_books = self.catalog.browse()
        categories = self.active_categories()
        if self.view == "all":
            title = ", ".join(sorted(categories)) if 0 < len(categories) <= 2 else "All books"
            self.title.set(title)
            self.crumb.set("Home  /  Browse")
        self.shown = PAGE_SIZE
        self.render()
        self.grid_area.scroll_to_top()

    def reset_filters(self) -> None:
        for var in (*self.category_vars.values(), self.free_only, self.sale_only):
            var.set(False)
        self.author.current(0)
        self.year.current(0)

    def clear_filters(self) -> None:
        self.reset_filters()
        if self.view == "home":
            return
        self.filters_changed()

    def set_mode(self, mode: str) -> None:
        self.mode = mode
        self.render()

    # ----- rendering ----------------------------------------------------------------

    def render(self) -> None:
        for key, (button, underline) in self.nav_items.items():
            active = key == self.view
            button.configure(style="ActiveNav.TButton" if active else "Nav.TButton")
            if active:
                underline.pack(fill="x")
            else:
                underline.pack_forget()
        active_categories = self.active_categories()
        for name, chip in self.chips.items():
            chip.set_selected(name in active_categories)
        self.grid_toggle.state(["selected"] if self.mode == "grid" else ["!selected"])
        self.list_toggle.state(["selected"] if self.mode == "list" else ["!selected"])

        if self.view == "home":
            books = self.base_books
            self.count.set(f"{len(books):,} titles in the catalog")
        else:
            books = self.sorted_books(self.filtered(self.base_books))
            self.count.set(f"{len(books):,} title{'' if len(books) == 1 else 's'}" if books else "No books match")
        self.current_books = books

        if self.mode == "list" and self.view != "home":
            self.grid_area.pack_forget()
            self.table.pack(fill="both", expand=True)
            self.render_table(books)
        else:
            self.table.pack_forget()
            self.grid_area.pack(fill="both", expand=True)
            self.render_grid(books)
        self.update_details()

    def render_table(self, books: list[Book]) -> None:
        self.syncing_table = True
        children = self.results.get_children()
        if children:
            self.results.delete(*children)
        for index, book in enumerate(books[:LIST_LIMIT]):
            price = "Free" if book.price_cents <= 0 else money(self.price_cents(book))
            self.results.insert("", "end", iid=book.id, tags=("alternate",) if index % 2 else (),
                                values=(book.title, book.author, book.category, price))
        if self.selected_id and self.results.exists(self.selected_id):
            self.results.selection_set(self.selected_id)
            self.results.see(self.selected_id)
        self.syncing_table = False
        if len(books) > LIST_LIMIT:
            self.count.set(f"Showing {LIST_LIMIT} of {len(books):,} titles. "
                           "Search or filter to narrow results.")

    def grid_columns(self) -> int:
        width = self.grid_area.canvas.winfo_width()
        if width <= 1:
            width = 700
        return max(2, (width - 40) // CARD_WIDTH)

    def on_grid_resize(self, _event=None) -> None:
        if self.relayout_job is not None:
            self.root.after_cancel(self.relayout_job)
        self.relayout_job = self.root.after(120, self.relayout_if_needed)

    def relayout_if_needed(self) -> None:
        self.relayout_job = None
        if self.grid_area.winfo_manager() and self.grid_columns() != self.columns:
            self.render_grid(self.current_books)

    def render_grid(self, books: list[Book]) -> None:
        inner = self.grid_area.inner
        for widget in inner.winfo_children():
            widget.destroy()
        self.cards = {}
        self.columns = self.grid_columns()
        if self.view == "home":
            self.render_home(inner)
            return
        if not books:
            self.empty_state(inner)
            return
        grid = ttk.Frame(inner, padding=(24, 16, 12, 8))
        grid.pack(fill="x")
        self.place_cards(grid, books[:self.shown])
        self.more_button(inner, books)

    def render_home(self, inner: ttk.Frame) -> None:
        recommended = list(self.catalog.recommendations(self.actor))
        seen = {book.id for book in recommended}
        # Top the shelf up with read-alikes so the row is full.
        for source in list(recommended):
            for book in self.catalog.read_alikes(source):
                if len(recommended) >= self.columns:
                    break
                if book.id not in seen:
                    recommended.append(book)
                    seen.add(book.id)
        self.shelf(inner, "Recommended for you" if self.customer else "Popular right now",
                   recommended[:self.columns], "See all", self.recommend)

        ratings = self.ratings()
        if ratings:
            top = sorted((book_id for book_id in ratings if book_id in self.store.books),
                         key=lambda book_id: (-ratings[book_id][0], -ratings[book_id][1]))
            books = [self.store.books[book_id] for book_id in top if book_id not in seen][:self.columns]
            if books:
                self.shelf(inner, "Top rated by readers", books, "See all", self.top_rated)
                seen.update(book.id for book in books)

        collection = [book for book in self.base_books if book.id not in seen]
        self.shelf(inner, "Explore the collection", collection[:self.shown], "Browse all", self.show_all)
        self.more_button(inner, collection)

    def shelf(self, inner: ttk.Frame, title: str, books: list[Book], link: str, command) -> None:
        if not books:
            return
        head = ttk.Frame(inner, padding=(24, 18, 32, 0))
        head.pack(fill="x")
        ttk.Label(head, text=title, style="Section.TLabel").pack(side="left")
        ttk.Button(head, text=f"{link}  ›", style="Link.TButton", command=command).pack(
            side="right", anchor="s")
        grid = ttk.Frame(inner, padding=(24, 10, 12, 4))
        grid.pack(fill="x")
        self.place_cards(grid, books)

    def place_cards(self, grid: ttk.Frame, books: list[Book]) -> None:
        for column in range(self.columns):
            grid.columnconfigure(column, weight=1, uniform="cards")
        for index, book in enumerate(books):
            card = self.make_card(grid, book)
            card.grid(row=index // self.columns, column=index % self.columns, sticky="nw",
                      padx=(0, 12), pady=(0, 18))

    def more_button(self, inner: ttk.Frame, books: list[Book]) -> None:
        if len(books) <= self.shown:
            return
        footer = ttk.Frame(inner, padding=(0, 4, 0, 24))
        footer.pack()
        ttk.Label(footer, text=f"Showing {self.shown:,} of {len(books):,}", style="Muted.TLabel").pack(
            pady=(0, 8))
        Pill(footer, "Show more books", command=self.show_more).pack()

    def show_more(self) -> None:
        self.shown += PAGE_SIZE
        top = self.grid_area.canvas.yview()[0]
        self.render_grid(self.current_books)
        self.root.update_idletasks()
        self.grid_area.canvas.yview_moveto(top)

    def empty_state(self, inner: ttk.Frame) -> None:
        box = ttk.Frame(inner, padding=(24, 70))
        box.pack(fill="x")
        ttk.Label(box, text="No books here yet", style="Section.TLabel").pack()
        message = ("Try removing a filter or searching with different words." if self.filters_active()
                   else "Ratings from readers will show up here." if self.view == "top"
                   else "Try a different search, or browse the full catalog.")
        ttk.Label(box, text=message, style="Muted.TLabel").pack(pady=(6, 14))
        if self.filters_active():
            Pill(box, "Clear filters", command=self.clear_filters).pack()
        else:
            Pill(box, "Browse all books", command=self.show_all).pack()

    def make_card(self, parent: tk.Misc, book: Book) -> tk.Frame:
        width, height = COVER_SIZE
        selected = book.id == self.selected_id
        card = tk.Frame(parent, background=PAPER, padx=6, pady=6, highlightthickness=2,
                        highlightbackground=ACCENT if selected else PAPER, cursor="hand2")
        self.cards[book.id] = card

        cover = cover_image(card, book, width, height)
        art = tk.Label(card, image=cover, borderwidth=0, highlightthickness=1,
                       highlightbackground=BORDER, background=BORDER)
        art.image = cover
        art.pack(anchor="w")
        if not has_cover_image(book):
            def show_real_cover(_path, label=art, item=book) -> None:
                if label.winfo_exists():
                    photo = cover_image(label, item, width, height)
                    label.configure(image=photo)
                    label.image = photo
            self.covers.request(book, show_real_cover)

        badge = self.badge_for(book)
        if badge:
            text, style = badge
            ttk.Label(card, text=text, style=style).place(in_=art, relx=1.0, x=6, y=10, anchor="ne")

        title = ttk.Label(card, text=shorten(book.title, 38, placeholder="…"), style="CardTitle.TLabel",
                          wraplength=width, justify="left")
        title.pack(anchor="w", pady=(10, 0))
        author = ttk.Label(card, text=shorten(display_author(book.author), 30, placeholder="…"),
                           style="CardAuthor.TLabel", wraplength=width)
        author.pack(anchor="w", pady=(2, 8))

        row = ttk.Frame(card)
        row.pack(fill="x")
        if book.price_cents <= 0:
            ttk.Label(row, text="Free", style="Price.TLabel").pack(side="left")
        else:
            ttk.Label(row, text=money(self.price_cents(book)), style="Price.TLabel").pack(side="left")
            if self.customer and self.customer.role is Role.VIP:
                ttk.Label(row, text=money(book.price_cents), foreground=MUTED,
                          font=("Segoe UI", 8, "overstrike")).pack(side="left", padx=(4, 0), anchor="s",
                                                                   pady=(0, 3))
        if book.price_cents <= 0 and book.source_url:
            action = "Read"
        elif self.customer and not self.customer.suspended:
            action = "Buy"
        else:
            action = "View"
        Pill(row, action, font=("Segoe UI", 9), padx=16,
             command=lambda item=book: self.card_action(item)).pack(side="right")

        for widget in (card, art, title, author):
            widget.bind("<Button-1>", lambda _e, book_id=book.id: self.select(book_id))
        return card

    def badge_for(self, book: Book) -> tuple[str, str] | None:
        if book.price_cents <= 0:
            return None  # the price already says Free
        if self.customer and self.customer.role is Role.VIP:
            return "VIP −10%", "Sale.Badge.TLabel"
        if book.id.startswith("LOCAL-"):
            return "New", "Badge.TLabel"
        return None

    def card_action(self, book: Book) -> None:
        self.select(book.id)
        if ((book.price_cents <= 0 and book.source_url)
                or (self.customer and not self.customer.suspended)):
            self.checkout()

    # ----- selection and details ----------------------------------------------------

    def selected_book(self) -> Book | None:
        return self.store.books.get(self.selected_id) if self.selected_id else None

    def on_table_select(self, _event=None) -> None:
        if self.syncing_table:
            return
        selection = self.results.selection()
        if selection:
            self.select(selection[0])

    def select(self, book_id: str) -> None:
        previous = self.cards.get(self.selected_id) if self.selected_id else None
        if previous is not None and previous.winfo_exists():
            previous.configure(highlightbackground=PAPER)
        self.selected_id = book_id
        card = self.cards.get(book_id)
        if card is not None and card.winfo_exists():
            card.configure(highlightbackground=ACCENT)
        if book_id != self.last_viewed_id:
            try:
                with self.store.change_activity():
                    self.catalog.open_book(book_id, self.viewer_id)
            except sqlite3.Error as error:
                self.say(str(error), ok=False)
        self.last_viewed_id = book_id
        if not self.dock.winfo_manager():
            self.show_right(self.details)
        self.update_details()

    def show_right(self, panel: ttk.Frame) -> None:
        for other in (self.details, self.dock):
            if other is not panel:
                other.grid_remove()
        self.right_line.grid(row=0, column=3, sticky="ns")
        panel.grid(row=0, column=4, sticky="nsew")

    def hide_right(self) -> None:
        for panel in (self.details, self.dock, self.right_line):
            panel.grid_remove()

    def close_details(self) -> None:
        card = self.cards.get(self.selected_id) if self.selected_id else None
        if card is not None and card.winfo_exists():
            card.configure(highlightbackground=PAPER)
        self.selected_id = None
        self.syncing_table = True
        self.results.selection_remove(self.results.selection())
        self.syncing_table = False
        self.hide_right()
        self.update_details()

    def update_details(self) -> None:
        book = self.selected_book()
        for button in (self.chat_about, self.chat_similar):
            button.state(["!disabled"] if book else ["disabled"])
        if book is None:
            return
        self.summary.configure(state="normal")
        self.summary.delete("1.0", "end")
        self.summary_cover = cover_image(self.summary, book, *DETAIL_COVER_SIZE)
        self.summary.image_create("end", image=self.summary_cover)
        if not has_cover_image(book):
            def refresh_cover(_path, book_id=book.id) -> None:
                if self.selected_id == book_id:
                    self.update_details()
            self.covers.request(book, refresh_cover)
        self.summary.insert("end", "\n" + book.title + "\n", "title")
        self.summary.insert("end", display_author(book.author) + "\n", "author")
        date_label = "Gutenberg release" if book.source_url else "Published"
        year_text = f"  ·  {date_label} {book.year}" if book.year is not None else ""
        self.summary.insert("end", f"{book.category}{year_text}\n")
        rating = self.ratings().get(book.id)
        if rating:
            average, count = rating
            stars = round(average)
            self.summary.insert("end", "★" * stars + "☆" * (5 - stars), "stars")
            self.summary.insert("end", f"  {average:.1f}  ({count} review{'s' if count != 1 else ''})\n")
        if book.price_cents <= 0:
            self.summary.insert("end", "Free ebook\n", "price")
            self.summary.insert("end", "No purchase required\n", "note")
        elif self.customer and self.customer.role is Role.VIP:
            self.summary.insert("end", money(self.price_cents(book)) + "\n", "price")
            self.summary.insert("end", f"VIP price  ·  10% off {money(book.price_cents)}\n", "note")
        else:
            self.summary.insert("end", money(book.price_cents) + "\n", "price")
            self.summary.insert("end", "List price\n", "note")
        if book.source_url:
            self.summary.insert("end", "Project Gutenberg source available\n", "note")
        if book.description:
            self.summary.insert("end", book.description, "description")
        self.summary.configure(state="disabled")
        self.summary.yview_moveto(0)

        free_source = book.price_cents <= 0 and bool(book.source_url)
        self.buy.configure(text="Read free ebook" if free_source else "Buy book")
        can_buy = self.customer is not None and not self.customer.suspended
        self.buy.state(["!disabled"] if free_source or can_buy else ["disabled"])
        in_cart = bool(self.customer and self.cart.contains(self.customer.id, book.id))
        self.cart_add_button.configure(text="In cart" if in_cart else "Add to cart")
        self.cart_add_button.state(
            ["!disabled"]
            if can_buy and book.price_cents > 0 and not in_cart else ["disabled"]
        )
        if book.source_url:
            self.source_button.grid()
        else:
            self.source_button.grid_remove()

    # ----- actions ------------------------------------------------------------------

    def say(self, message: str, ok: bool = True) -> None:
        self.feedback_label.configure(style="Success.TLabel" if ok else "Warning.TLabel")
        self.feedback.set(message)

    def update_balance(self) -> None:
        customer = self.customer
        self.balance_label.configure(style="Balance.TLabel")
        if customer:
            role_label = "VIP customer" if customer.role is Role.VIP else "Registered customer"
            self.balance_role.set(f"{role_label}{' demo' if self.demo else ''}")
            self.balance_amount.set(money(customer.balance_cents)
                                    + ("  ·  Suspended" if customer.suspended else ""))
            if customer.suspended:
                self.balance_label.configure(style="Warning.TLabel")
            self.deposit_button.state(["disabled"] if customer.suspended else ["!disabled"])
        elif self.actor and self.actor.role is Role.ADMIN:
            self.balance_role.set("Signed in as")
            self.balance_amount.set("Super-user demo" if self.demo else "Super-user")
        else:
            self.balance_role.set("Browsing as")
            self.balance_amount.set("Visitor")
        self.update_cart_count()

    def checkout(self) -> bool:
        book = self.selected_book()
        if book is None:
            return False
        if book.price_cents <= 0 and book.source_url:
            self.open_source()
            return False
        customer = self.customer
        if customer is None:
            return False
        total = self.accounts.purchase_price(book.price_cents, customer.role)
        fine_text = ""
        if total > customer.balance_cents:
            fine_text = "\nA $1.00 fine will apply and the account will be suspended."
        if not messagebox.askyesno(
            "Confirm purchase", f"Buy {book.title} for {money(total)}?{fine_text}", parent=self.root
        ):
            return False
        role_before = customer.role
        try:
            with self.store.change_activity():
                sale = self.accounts.checkout(customer.id, book.id)
                self.cart.discard(customer.id, book.id)
        except (ValueError, PermissionError, sqlite3.Error) as error:
            self.say(str(error), ok=False)
            return False
        promoted = role_before is not Role.VIP and sale.role is Role.VIP
        message = f"Purchased {book.title} for {money(sale.total_cents)}."
        if sale.fine_cents:
            message += f" A {money(sale.fine_cents)} fine was charged."
        if sale.suspended:
            message += " Account suspended. Contact a super-user to reopen it."
        if promoted:
            message += " You are now a VIP customer and get 10% off every book."
        self.say(message, ok=not sale.suspended)
        self.update_balance()
        if sale.suspended or promoted:
            self.render()  # cards switch to View, or to VIP prices
        else:
            self.update_details()
        return True

    def update_cart_count(self) -> None:
        if hasattr(self, "cart_text") and self.customer:
            count = len(self.cart.items(self.customer.id))
            self.cart_text.set(f"Cart ({count})")

    def add_to_cart(self) -> None:
        book = self.selected_book()
        if book is None or self.customer is None:
            return
        try:
            with self.store.change_activity():
                self.cart.add(self.customer, book.id)
        except (ValueError, PermissionError, sqlite3.Error) as error:
            self.say(str(error), ok=False)
            return
        self.update_cart_count()
        self.update_details()
        self.say(f"Added {book.title} to your cart.")

    def purchase_cart_item(self, book_id: str) -> bool:
        self.select(book_id)
        return self.checkout()

    def open_cart(self) -> None:
        if self.customer:
            show_cart(
                self.root, self.cart, self.customer, self.price_cents,
                self.purchase_cart_item, self.update_cart_count,
            )

    def open_reviews(self) -> None:
        book = self.selected_book()
        if book:
            before = (self.customer.role, self.customer.suspended) if self.customer else None
            show_reviews(self.root, self.reviews, book, self.viewer_id)
            self.update_balance()
            if self.customer and (self.customer.role, self.customer.suspended) != before:
                # A third blocked review demotes a VIP or suspends a customer:
                # redraw the cards so prices and Buy buttons match the new status.
                self.render()
                if self.customer.suspended:
                    self.say("Account suspended after three warnings. Contact a super-user to reopen it.",
                             ok=False)
                else:
                    self.say("VIP status removed after three warnings.", ok=False)
            else:
                self.update_details()

    def open_source(self) -> None:
        book = self.selected_book()
        if book and book.source_url and not webbrowser.open(book.source_url):
            self.say(f"Could not open the browser. Visit {book.source_url}", ok=False)

    def add_book(self) -> None:
        book = add_book_dialog(self.root, self.catalog, self.actor)
        if book is None:
            return
        self.chat.provider.catalog_search.invalidate()
        self.refresh_filter_options()
        self.reset_filters()
        self.clear_query()
        self.set_view("new", "New catalog entry", [book], "Add book")
        self.select(book.id)
        self.say(f"Added {book.title} to the catalog.")

    def switch_session(self, new_actor: Account | None) -> None:
        self.next_actor = new_actor
        self.session_changed = True
        self.root.destroy()

    def sign_in(self) -> None:
        account = voice_session(self.root, self.store)
        if account is not None:
            self.switch_session(account)

    def sign_in_password(self) -> None:
        account = password_session(self.root, self.store)
        if account is not None:
            self.switch_session(account)

    def add_funds(self) -> None:
        if self.customer:
            message = deposit_funds(self.root, self.accounts, self.customer)
            if message:
                self.say(message)
                self.update_balance()

    def manage_reopening(self) -> None:
        if self.actor:
            message = reopen_account(self.root, self.accounts, self.actor)
            if message:
                self.say(message)

    # ----- assistant ----------------------------------------------------------------

    def open_assistant(self, draft: str = "") -> None:
        self.show_right(self.dock)
        self.focus_chat(draft)

    def close_assistant(self) -> None:
        if self.selected_book():
            self.show_right(self.details)
        else:
            self.hide_right()
        self.assistant_button.focus_set()

    def ask_assistant_about_book(self, similar: bool = False) -> None:
        book = self.selected_book()
        if book:
            prompt = (f'Recommend books similar to "{book.title}".' if similar
                      else f'Tell me about "{book.title}".')
            self.open_assistant(prompt)

    def on_escape(self, _event=None) -> None:
        if self.dock.winfo_manager():
            self.close_assistant()
        elif self.details.winfo_manager():
            self.close_details()
