import re
import sqlite3
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from . import local_date, money
from .accounts import Accounts
from .models import Account
from .storage import Store
from .theme import PAPER, autohide_scrollbar

AMOUNT_HINT = "Enter a positive dollar amount, such as 5.00."


def parse_amount(entry: str) -> int | None:
    """Convert a dollar amount such as '5' or '5.25' to cents; None if it isn't valid."""
    entry = entry.strip().removeprefix("$")
    if not re.fullmatch(r"[0-9]{1,7}(?:\.[0-9]{1,2})?", entry):
        return None
    dollars, _, cents = entry.partition(".")
    amount = int(dollars) * 100 + int(cents.ljust(2, "0"))
    return amount if amount > 0 else None


def dollars_text(cents: int) -> str:
    """Cents as a plain amount for an entry field, such as 51 -> '0.51'."""
    return f"{cents // 100}.{cents % 100:02d}"


def minimum_reopen_cents(balance_cents: int) -> int:
    """The smallest deposit that brings the balance above zero."""
    return max(1, 1 - balance_cents)


def purchase_rows(store: Store, account_id: str) -> list[tuple[str, str, str, str]]:
    """Date, title, price, and fine for each of the account's purchases, newest first."""
    rows = []
    for purchase in reversed(store.purchases):
        if purchase.account_id != account_id:
            continue
        book = store.books.get(purchase.book_id)
        title = book.title if book else purchase.book_id
        fine = money(purchase.fine_cents) if purchase.fine_cents else ""
        rows.append((local_date(purchase.purchased_at), title, money(purchase.price_cents), fine))
    return rows


def ask_amount(parent, title: str, prompt: str) -> int | None:
    while True:
        entry = simpledialog.askstring(title, prompt, parent=parent)
        if entry is None:
            return None
        amount = parse_amount(entry)
        if amount is not None:
            return amount
        messagebox.showerror(title, AMOUNT_HINT, parent=parent)


def deposit_funds(parent, accounts: Accounts, customer: Account) -> str | None:
    amount = ask_amount(parent, "Add funds", "Enter the deposit amount in dollars.")
    if amount is None:
        return None
    try:
        with accounts.store.change_activity():
            balance = accounts.deposit(customer.id, amount)
    except (ValueError, PermissionError, sqlite3.Error) as error:
        messagebox.showerror("Add funds", str(error), parent=parent)
        return None
    return f"Added {money(amount)}. New balance: {money(balance)}."


def _dialog(parent, title: str) -> tuple[tk.Toplevel, ttk.Frame]:
    window = tk.Toplevel(parent)
    window.title(title)
    window.transient(parent)
    window.configure(background=PAPER)
    window.resizable(False, False)
    body = ttk.Frame(window, padding=20)
    body.pack(fill="both", expand=True)
    window.bind("<Escape>", lambda _event: window.destroy())
    return window, body


def _table(parent, columns: tuple[tuple[str, str, int, str], ...], height: int,
           stretch: str) -> ttk.Treeview:
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True)
    table = ttk.Treeview(frame, columns=[key for key, *_ in columns], show="headings",
                         selectmode="browse", height=height)
    for key, heading, width, anchor in columns:
        table.heading(key, text=heading, anchor=anchor)
        table.column(key, width=width, anchor=anchor, stretch=key == stretch)
    scroll = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
    table.pack(side="left", fill="both", expand=True)
    table.configure(yscrollcommand=autohide_scrollbar(scroll, table))
    return table


def reopen_account(parent, accounts: Accounts, admin: Account) -> str | None:
    suspended = sorted(
        (account for account in accounts.store.accounts.values() if account.suspended),
        key=lambda account: account.id,
    )
    if not suspended:
        messagebox.showinfo("Reopen account", "There are no suspended accounts.", parent=parent)
        return None

    window, body = _dialog(parent, "Reopen account")
    result: list[str] = []
    ttk.Label(body, text="Reopen a suspended account", style="Section.TLabel").pack(anchor="w")
    ttk.Label(body, text="Choose an account and deposit enough to bring its balance above $0.00. "
                         "It reopens as a registered customer.",
              style="Muted.TLabel", wraplength=440).pack(anchor="w", pady=(4, 12))

    table = _table(body, (
        ("account", "Account", 150, "w"),
        ("balance", "Balance", 100, "e"),
        ("warnings", "Warnings", 80, "e"),
        ("minimum", "Minimum deposit", 130, "e"),
    ), height=min(len(suspended), 6), stretch="account")
    warnings = accounts.store.warnings
    for account in suspended:
        table.insert("", "end", iid=account.id, values=(
            account.id, money(account.balance_cents), warnings.get(account.id, 0),
            money(minimum_reopen_cents(account.balance_cents)),
        ))

    row = ttk.Frame(body)
    row.pack(fill="x", pady=(14, 0))
    ttk.Label(row, text="Deposit ($)").pack(side="left", padx=(0, 10))
    amount = ttk.Entry(row, width=14)
    amount.pack(side="left")
    feedback = tk.StringVar(window)
    ttk.Label(body, textvariable=feedback, style="Warning.TLabel", wraplength=440).pack(
        anchor="w", pady=(8, 4))

    def on_select(_event=None) -> None:
        selection = table.selection()
        if selection:
            account = accounts.store.accounts[selection[0]]
            amount.delete(0, tk.END)
            amount.insert(0, dollars_text(minimum_reopen_cents(account.balance_cents)))
            feedback.set("")

    def reopen(_event=None) -> None:
        selection = table.selection()
        if not selection:
            feedback.set("Choose an account to reopen.")
            return
        cents = parse_amount(amount.get())
        if cents is None:
            feedback.set(AMOUNT_HINT)
            return
        try:
            with accounts.store.change_activity():
                balance = accounts.reopen(admin, selection[0], cents)
        except (ValueError, PermissionError, sqlite3.Error) as error:
            feedback.set(str(error))
            return
        result.append(f"Reopened {selection[0]}. New balance: {money(balance)}.")
        window.destroy()

    table.bind("<<TreeviewSelect>>", on_select)
    amount.bind("<Return>", reopen)
    actions = ttk.Frame(body)
    actions.pack(fill="x", pady=(6, 0))
    ttk.Button(actions, text="Reopen account", style="Accent.TButton", command=reopen).pack(side="right")
    ttk.Button(actions, text="Cancel", command=window.destroy).pack(side="right", padx=(0, 8))

    table.selection_set(suspended[0].id)
    on_select()
    amount.focus_set()
    amount.select_range(0, tk.END)
    window.grab_set()
    parent.wait_window(window)
    return result[0] if result else None


def show_account(parent, accounts: Accounts, customer: Account) -> None:
    store = accounts.store
    window, body = _dialog(parent, "My account")
    ttk.Label(body, text=customer.id, style="Section.TLabel").pack(anchor="w")

    details = ttk.Frame(body)
    details.pack(anchor="w", pady=(10, 0))
    rows = (
        ("Role", customer.role.value.capitalize(), "TLabel"),
        ("Status", "Suspended" if customer.suspended else "Active",
         "Warning.TLabel" if customer.suspended else "Success.TLabel"),
        ("Balance", money(customer.balance_cents),
         "Warning.TLabel" if customer.balance_cents < 0 else "TLabel"),
        ("Warnings", str(store.warnings.get(customer.id, 0)), "TLabel"),
    )
    for index, (label, value, style) in enumerate(rows):
        ttk.Label(details, text=label, style="Muted.TLabel").grid(row=index, column=0, sticky="w",
                                                                  padx=(0, 24), pady=2)
        ttk.Label(details, text=value, style=style).grid(row=index, column=1, sticky="w", pady=2)
    if customer.suspended:
        ttk.Label(body, text="Contact a super-user to reopen the account.", style="Muted.TLabel").pack(
            anchor="w", pady=(6, 0))

    ttk.Label(body, text="Purchase history", style="PanelHeading.TLabel").pack(anchor="w", pady=(18, 6))
    history = purchase_rows(store, customer.id)
    if history:
        table = _table(body, (
            ("date", "Date", 100, "w"),
            ("title", "Title", 260, "w"),
            ("price", "Price", 80, "e"),
            ("fine", "Fine", 70, "e"),
        ), height=min(len(history), 8), stretch="title")
        for values in history:
            table.insert("", "end", values=values)
    else:
        ttk.Label(body, text="No purchases yet.", style="Muted.TLabel").pack(anchor="w")

    actions = ttk.Frame(body)
    actions.pack(fill="x", pady=(16, 0))
    ttk.Button(actions, text="Close", command=window.destroy).pack(side="right")
    window.grab_set()
    parent.wait_window(window)
