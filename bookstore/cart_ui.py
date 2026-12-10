"""Tkinter shopping-cart window."""

import sqlite3
import tkinter as tk
from collections.abc import Callable
from tkinter import messagebox, ttk

from . import money
from .cart import Cart
from .models import Account, Book
from .theme import PAPER, autohide_scrollbar


def show_cart(
    parent: tk.Misc,
    cart: Cart,
    customer: Account,
    price_for: Callable[[Book], int],
    purchase: Callable[[str], bool],
    on_change: Callable[[], None],
) -> None:
    window = tk.Toplevel(parent)
    window.title("Shopping cart")
    window.transient(parent)
    window.configure(background=PAPER)
    window.geometry("560x380")
    body = ttk.Frame(window, padding=20)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Shopping cart", style="Section.TLabel").pack(anchor="w")

    frame = ttk.Frame(body)
    frame.pack(fill="both", expand=True, pady=(12, 8))
    table = ttk.Treeview(
        frame, columns=("title", "author", "price"), show="headings", selectmode="browse"
    )
    table.heading("title", text="Title")
    table.heading("author", text="Author")
    table.heading("price", text="Price", anchor="e")
    table.column("title", width=230)
    table.column("author", width=170)
    table.column("price", width=80, anchor="e", stretch=False)
    scroll = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
    table.pack(side="left", fill="both", expand=True)
    table.configure(yscrollcommand=autohide_scrollbar(scroll, table))

    total = tk.StringVar(window)
    ttk.Label(body, textvariable=total, style="PanelHeading.TLabel").pack(anchor="e")

    def refresh() -> None:
        table.delete(*table.get_children())
        books = cart.items(customer.id)
        for book in books:
            table.insert(
                "", "end", iid=book.id,
                values=(book.title, book.author, money(price_for(book))),
            )
        total.set(f"Total: {money(sum(price_for(book) for book in books))}")
        if books:
            table.selection_set(books[0].id)
            table.focus(books[0].id)

    def selected_id() -> str | None:
        selection = table.selection()
        if not selection:
            messagebox.showinfo("Shopping cart", "Choose a book first.", parent=window)
            return None
        return selection[0]

    def remove() -> None:
        book_id = selected_id()
        if book_id is None:
            return
        try:
            with cart.store.change_activity():
                cart.remove(customer, book_id)
        except (ValueError, PermissionError, sqlite3.Error) as error:
            messagebox.showerror("Shopping cart", str(error), parent=window)
            return
        on_change()
        refresh()

    def buy() -> None:
        book_id = selected_id()
        if book_id is not None and purchase(book_id):
            on_change()
            refresh()

    actions = ttk.Frame(body)
    actions.pack(fill="x", pady=(12, 0))
    ttk.Button(actions, text="Close", command=window.destroy).pack(side="left")
    ttk.Button(actions, text="Remove selected", command=remove).pack(side="right", padx=(8, 0))
    ttk.Button(actions, text="Buy selected", style="Accent.TButton", command=buy).pack(side="right")

    refresh()
    window.bind("<Escape>", lambda _event: window.destroy())
    window.grab_set()
    parent.wait_window(window)
