import sqlite3
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from .integrations import Authentication, PasswordAuthentication
from .models import Account
from .passwords import hash_password, register_password_account
from .storage import Store
from .voice import PHRASE, VoiceClassifier, record_sample


def voice_session(parent, store: Store, *, register: bool = False) -> Account | None:
    if register:
        return register_session(parent, store)
    title = "Register by voice" if register else "Sign in by voice"
    classifier = VoiceClassifier(store)
    try:
        username = simpledialog.askstring(title, "Enter your username.", parent=parent)
        if username is None:
            return None
        sample = capture(parent, title, "Voice sample")
        return (
            Authentication(store, classifier).sign_in_as(username, "voice", sample)
            if sample else None
        )
    except (OSError, ValueError, PermissionError, sqlite3.Error) as error:
        messagebox.showerror(title, str(error), parent=parent)
        return None


def register_session(parent, store: Store) -> Account | None:
    title = "Register account"
    try:
        username = simpledialog.askstring(title, "Choose a username.", parent=parent)
        if username is None:
            return None
        password = simpledialog.askstring(
            title, "Choose a password (at least 8 characters).", parent=parent, show="*"
        )
        if password is None:
            return None
        confirmation = simpledialog.askstring(
            title, "Enter the password again.", parent=parent, show="*"
        )
        if confirmation is None:
            return None
        if password != confirmation:
            raise ValueError("The passwords do not match.")

        if messagebox.askyesno(
            title, "Would you also like to enroll voice sign-in now?", parent=parent
        ):
            samples = []
            for index in range(1, 4):
                sample = capture(parent, title, f"Voice sample {index} of 3")
                if sample is None:
                    return None
                samples.append(sample)
            account = VoiceClassifier(store).enroll(
                username, samples, password_hash=hash_password(password)
            )
        else:
            account = register_password_account(store, username, password)
        messagebox.showinfo(
            title, "Account created. Choose Password or Voice from the Sign in menu.", parent=parent
        )
        return account
    except (OSError, ValueError, sqlite3.Error) as error:
        messagebox.showerror(title, str(error), parent=parent)
        return None


def password_session(parent, store: Store) -> Account | None:
    title = "Sign in with password"
    try:
        username = simpledialog.askstring(title, "Enter your username.", parent=parent)
        if username is None:
            return None
        password = simpledialog.askstring(title, "Enter your password.", parent=parent, show="*")
        if password is None:
            return None
        return PasswordAuthentication(store).sign_in(username, password)
    except PermissionError as error:
        messagebox.showerror(title, str(error), parent=parent)
        return None


def capture(parent, title: str, label: str) -> bytes | None:
    if not messagebox.askokcancel(
        title, f"{label}\n\nSay the following when the recording prompt appears:\n{PHRASE}",
        parent=parent,
    ):
        return None

    window = tk.Toplevel(parent)
    window.title(title)
    window.transient(parent)
    ttk.Label(window, text=f"Recording for 3 seconds…\n{PHRASE}", padding=18).pack()
    window.update()
    try:
        return record_sample()
    finally:
        window.destroy()
