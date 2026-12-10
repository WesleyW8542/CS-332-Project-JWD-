"""Presentation helper: pick a role, use the store, close the window, pick another role.

Every role shares ONE copy of the demo data, so purchases, fines, suspensions,
reopened accounts, reviews, and added books carry over between roles.

Run from the project folder:
  .\.venv\Scripts\python.exe demo_switcher.py
"""
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bookstore import money  # noqa: E402
from bookstore.desktop import BookstoreWindow, run_window  # noqa: E402
from bookstore.models import Account, Role  # noqa: E402
from bookstore.storage import demo_store  # noqa: E402
from bookstore.theme import ACCENT, MUTED, PAPER, WARNING, configure_styles  # noqa: E402

_original_run = BookstoreWindow.run


def _run_quietly(self):
    # Cancel the window's background timers when it closes, so the next window
    # does not print "invalid command name" messages in the terminal.
    def cancel_timers(event):
        if event.widget is self.root:
            for job in (self.covers._job, self.relayout_job):
                if job:
                    try:
                        self.root.after_cancel(job)
                    except Exception:
                        pass
    self.root.bind("<Destroy>", cancel_timers, add="+")
    return _original_run(self)


BookstoreWindow.run = _run_quietly

store = demo_store()
customer = store.accounts["demo-customer"]
vip = Account("demo-vip", Role.VIP, balance_cents=customer.balance_cents)
store.accounts[vip.id] = vip
store.accounts["demo-suspended"] = Account("demo-suspended", Role.CUSTOMER, balance_cents=-50, suspended=True)
admin = Account("demo-admin", Role.ADMIN)
store.accounts[admin.id] = admin  # registered like --demo-admin does, so account lookups find it

ROLES = (
    ("Registered customer", "Prices, checkout, fines, suspension", customer),
    ("VIP customer", "10% off every purchase", vip),
    ("Super-user", "Admin tools: add books, reopen accounts, moderation", admin),
    ("Visitor", "Browse and search without an account", None),
)


def status(account: Account | None) -> str:
    if account is None:
        return "Not signed in"
    if account.role is Role.ADMIN:
        return account.id
    role = "VIP" if account.role is Role.VIP else "Customer"
    state = "SUSPENDED" if account.suspended else "Active"
    return f"{account.id}  ·  {role}  ·  {money(account.balance_cents)}  ·  {state}"


def pick_role():
    """Show the chooser. Returns (account,) for a role, or None to quit."""
    chosen = []
    root = tk.Tk()
    root.title("Smart Bookstore — choose a role")
    root.configure(background=PAPER)
    root.resizable(False, False)
    configure_styles(root)
    body = ttk.Frame(root, padding=28)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Smart Bookstore", style="Title.TLabel").pack(anchor="w")
    ttk.Label(body, text="Choose who to sign in as. Close the store window to come back here.\n"
                         "All roles share the same demo data.",
              style="Muted.TLabel").pack(anchor="w", pady=(2, 18))

    def choose(account):
        chosen.append(account)
        root.destroy()

    for title, blurb, account in ROLES:
        row = ttk.Frame(body, style="Card.TFrame", padding=(16, 12))
        row.pack(fill="x", pady=(0, 10))
        text = ttk.Frame(row, style="Card.TFrame", borderwidth=0)
        text.pack(side="left", fill="x", expand=True)
        ttk.Label(text, text=title, style="PanelHeading.TLabel", background="#ffffff").pack(anchor="w")
        ttk.Label(text, text=blurb, foreground=MUTED, background="#ffffff").pack(anchor="w")
        suspended = account is not None and account.suspended
        ttk.Label(text, text=status(account), background="#ffffff",
                  foreground=WARNING if suspended else ACCENT,
                  font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(4, 0))
        ttk.Button(row, text="Open", style="Accent.TButton",
                   command=lambda value=account: choose(value)).pack(side="right", padx=(16, 0))

    ttk.Button(body, text="Quit", command=root.destroy).pack(anchor="e", pady=(8, 0))
    root.bind("<Escape>", lambda _e: root.destroy())
    root.mainloop()
    return tuple(chosen) or None


while True:
    choice = pick_role()
    if choice is None:
        break
    run_window(store, True, choice[0])
