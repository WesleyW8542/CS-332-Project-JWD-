import sqlite3
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from .models import Account, Book, Role
from .reviews import Reviews
from .theme import MUTED, PAPER, text_box

FULL_STAR, EMPTY_STAR = "★", "☆"
STAR_CHOICES = tuple(
    FULL_STAR * count + EMPTY_STAR * (5 - count) + f"  {count}" for count in range(1, 6)
)


def show_reviews(parent, service: Reviews, book: Book, reviewer_id: str) -> None:
    window = tk.Toplevel(parent)
    window.title(f"Reviews — {book.title}")
    window.transient(parent)
    window.configure(background=PAPER)
    body = ttk.Frame(window, padding=20)
    body.pack(fill="both", expand=True)

    ttk.Label(body, text=book.title, style="Section.TLabel", wraplength=440).pack(anchor="w")
    summary = tk.StringVar(window)
    ttk.Label(body, textvariable=summary, style="Muted.TLabel").pack(anchor="w", pady=(2, 10))
    listing = text_box(body, width=56, height=9, background="#fbfaf6", padx=12, pady=10,
                       cursor="arrow")
    listing.pack(fill="both", expand=True)
    listing.tag_configure("stars", foreground="#b07d12", font=("Segoe UI", 11))
    listing.tag_configure("verified", foreground=MUTED, font=("Segoe UI", 9))
    listing.tag_configure("comment", spacing1=2, spacing3=12)
    listing.tag_configure("empty", foreground=MUTED, font=("Segoe UI", 10, "italic"))

    form_area = ttk.Frame(body)
    form_area.pack(fill="x")
    notice = ttk.Label(form_area, style="Muted.TLabel", wraplength=420)
    form = ttk.Frame(form_area)
    ttk.Label(form, text="Write a review", style="PanelHeading.TLabel").pack(anchor="w", pady=(16, 6))
    star_row = ttk.Frame(form)
    star_row.pack(anchor="w")
    ttk.Label(star_row, text="Rating", style="Muted.TLabel").pack(side="left", padx=(0, 10))
    stars = ttk.Combobox(star_row, values=STAR_CHOICES, state="readonly", width=16)
    stars.pack(side="left")
    stars.current(len(STAR_CHOICES) - 1)
    ttk.Label(form, text="Comment", style="Muted.TLabel").pack(anchor="w", pady=(10, 4))
    comment = text_box(form, width=56, height=4)
    comment.pack(fill="x")
    feedback = tk.StringVar(window)
    feedback_label = ttk.Label(body, textvariable=feedback, wraplength=420)
    feedback_label.pack(anchor="w", pady=6)

    def posting_block() -> str | None:
        """Why the session can't post a review of this book, or None if it can."""
        try:
            service.reviewer(reviewer_id)
        except PermissionError as error:
            account = service.store.accounts.get(reviewer_id)
            if account is not None and account.suspended:
                return "Suspended accounts can read reviews but not post them."
            if account is not None and account.role is Role.ADMIN:
                return "Super-users can read reviews but not post them."
            return str(error)
        if service.has_reviewed(reviewer_id, book.id):
            return "You have reviewed this book. Each customer can post one review per title."
        return None

    def refresh() -> None:
        reviews = [review for review in service.store.reviews if review.book_id == book.id]
        listing.configure(state="normal")
        listing.delete("1.0", tk.END)
        if not reviews:
            listing.insert("1.0", "No reviews yet. Be the first to share your thoughts.", "empty")
        for review in reviews:
            listing.insert(tk.END, FULL_STAR * review.stars + EMPTY_STAR * (5 - review.stars), "stars")
            if review.verified_purchase:
                listing.insert(tk.END, "   Verified purchase", "verified")
            listing.insert(tk.END, f"\n{review.comment}\n", "comment")
        listing.configure(state="disabled")
        if reviews:
            weights = [2 if review.verified_purchase else 1 for review in reviews]
            average = sum(review.stars * weight for review, weight in zip(reviews, weights)) / sum(weights)
            noun = "rating" if len(reviews) == 1 else "ratings"
            summary.set(f"{len(reviews)} {noun} · weighted average {average:.1f}/5")
        else:
            summary.set("0 ratings")

    def report(message: str, ok: bool) -> None:
        feedback_label.configure(style="Success.TLabel" if ok else "Warning.TLabel")
        feedback.set(message)

    def submit() -> None:
        rating = STAR_CHOICES.index(stars.get()) + 1
        try:
            with service.store.change_activity():
                try:
                    service.submit(reviewer_id, book.id, rating, comment.get("1.0", "end-1c"))
                except (ValueError, PermissionError) as error:
                    report(str(error), False)
                    return
        except sqlite3.Error as error:
            report(str(error), False)
            return
        report("Review posted.", True)
        comment.delete("1.0", tk.END)
        refresh()

    def update_form() -> bool:
        """Show the form or the reason posting isn't possible; return whether it's shown."""
        block = posting_block()
        if block is None:
            notice.pack_forget()
            form.pack(fill="x")
            post_button.pack(side="right", before=close_button)
            return True
        form.pack_forget()
        notice.configure(text=block)
        notice.pack(anchor="w", pady=(16, 6))
        post_button.pack_forget()
        return False

    def post() -> None:
        submit()
        update_form()

    actions = ttk.Frame(body)
    actions.pack(fill="x")
    close_button = ttk.Button(actions, text="Close", command=window.destroy)
    close_button.pack(side="right", padx=(0, 8))
    post_button = ttk.Button(actions, text="Post review", style="Accent.TButton", command=post)
    window.bind("<Escape>", lambda _event: window.destroy())
    refresh()
    if update_form():
        comment.focus_set()
    window.grab_set()
    parent.wait_window(window)


def manage_terms(parent, service: Reviews, admin: Account) -> None:
    window = tk.Toplevel(parent)
    window.title("Prohibited words")
    window.transient(parent)
    body = ttk.Frame(window, padding=16)
    body.pack(fill="both", expand=True)
    words = tk.Listbox(body, width=30)
    words.pack(fill="both", expand=True)

    def refresh() -> None:
        words.delete(0, tk.END)
        for term in sorted(service.store.taboo_terms):
            words.insert(tk.END, term)

    def change(remove: bool) -> None:
        selection = words.curselection()
        if remove:
            if not selection:
                return
            term = words.get(selection[0])
        else:
            term = simpledialog.askstring("Prohibited words", "Enter one word.", parent=window)
            if term is None:
                return
        try:
            with service.store.change_activity():
                service.update_taboo_term(admin, term, remove=remove)
        except (ValueError, PermissionError, sqlite3.Error) as error:
            messagebox.showerror("Prohibited words", str(error), parent=window)
            return
        refresh()

    ttk.Button(body, text="Add word", command=lambda: change(False)).pack(side="left", pady=8)
    ttk.Button(body, text="Remove selected", command=lambda: change(True)).pack(side="right", pady=8)
    refresh()
    window.grab_set()
    parent.wait_window(window)


def show_order_lists(parent, service: Reviews) -> None:
    groups: dict[str, list[str]] = {"to-order": [], "no-order": []}
    reviewed_ids = {review.book_id for review in service.store.reviews}
    for book_id in reviewed_ids:
        book = service.store.books.get(book_id)
        if book:
            status = service.order_status(book_id)
            if status in groups:
                groups[status].append(book.title)
    text = "\n\n".join(
        heading + "\n" + ("\n".join(sorted(titles)) or "No titles")
        for heading, titles in groups.items()
    )
    messagebox.showinfo("Order lists", text, parent=parent)
