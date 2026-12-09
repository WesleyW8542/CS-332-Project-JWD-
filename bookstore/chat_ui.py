import tkinter as tk
from datetime import datetime
from queue import Empty, Queue
from threading import Thread
from tkinter import ttk

from .integrations import Chat
from .models import Role

# Colors follow the palette used in desktop.configure_styles.
INK = "#172d2a"
MUTED = "#4b645c"
FOREST = "#17493c"
WHITE = "#ffffff"
PAPER = "#fbfaf6"
TRANSCRIPT_BG = "#efede5"
BORDER = "#d8d4c6"
USER_BG = "#cde5d8"
ERROR_BG = "#f8e4e0"
ERROR_FG = "#a02e20"
LLM_BADGE = "#7a5b12"

WELCOME = "Ask about books, store policies, or recommendations."

# Only one chat window may exist at a time.
_open_window: tk.Toplevel | None = None


def _focus_existing_window(parent: tk.Misc) -> bool:
    """Bring the open chat window to the front. Return True if one was open."""
    global _open_window
    if _open_window is None:
        return False
    try:
        if _open_window.winfo_exists():
            if _open_window.master is parent:
                _open_window.deiconify()
                _open_window.lift()
                _open_window.focus_force()
                return True
            # Left over from a previous desktop session.
            _open_window.destroy()
    except tk.TclError:
        pass
    _open_window = None
    return False


def show_chat(
    parent: tk.Misc,
    chat: Chat,
    role: Role,
) -> None:
    global _open_window

    if _focus_existing_window(parent):
        return

    window = tk.Toplevel(parent)
    _open_window = window
    window.title("Bookstore Assistant")
    window.geometry("680x580")
    window.minsize(520, 420)
    window.configure(background=PAPER)
    window.transient(parent)

    body = ttk.Frame(window, padding=(18, 16, 18, 14))
    body.pack(fill="both", expand=True)

    header = ttk.Frame(body)
    header.pack(fill="x")
    titles = ttk.Frame(header)
    titles.pack(side="left")
    ttk.Label(
        titles,
        text="Bookstore Assistant",
        style="Section.TLabel",
    ).pack(anchor="w")
    ttk.Label(
        titles,
        text=f"Current role: {role.value}",
        style="Muted.TLabel",
    ).pack(anchor="w", pady=(2, 0))
    clear_button = ttk.Button(
        header,
        text="Clear conversation",
        command=lambda: clear_conversation(),
    )
    clear_button.pack(side="right", anchor="n")

    transcript_frame = ttk.Frame(body)
    transcript_frame.pack(fill="both", expand=True, pady=(12, 0))
    scrollbar = ttk.Scrollbar(transcript_frame, orient="vertical")
    scrollbar.pack(side="right", fill="y")
    transcript = tk.Text(
        transcript_frame,
        wrap="word",
        state="disabled",
        padx=14,
        pady=12,
        background=TRANSCRIPT_BG,
        foreground=INK,
        relief="flat",
        borderwidth=0,
        highlightthickness=1,
        highlightbackground=BORDER,
        highlightcolor=BORDER,
        font=("Segoe UI", 10),
        spacing2=2,
        yscrollcommand=scrollbar.set,
    )
    scrollbar.configure(command=transcript.yview)
    transcript.pack(side="left", fill="both", expand=True)

    small = ("Segoe UI", 9)
    for side, left, right in (("user", 90, 4), ("assistant", 4, 90)):
        transcript.tag_configure(
            f"{side}_head",
            foreground=MUTED,
            font=small,
            lmargin1=left,
            lmargin2=left,
            rmargin=right,
            spacing1=14,
            spacing3=3,
            justify="right" if side == "user" else "left",
        )
        transcript.tag_configure(
            f"{side}_body",
            background=USER_BG if side == "user" else WHITE,
            lmargin1=left,
            lmargin2=left,
            rmargin=right,
        )
    transcript.tag_configure(
        "error_body",
        background=ERROR_BG,
        foreground=ERROR_FG,
        lmargin1=4,
        lmargin2=4,
        rmargin=90,
    )
    transcript.tag_configure(
        "badge_rag",
        background=FOREST,
        foreground=WHITE,
        font=("Segoe UI", 8, "bold"),
    )
    transcript.tag_configure(
        "badge_llm",
        background=LLM_BADGE,
        foreground=WHITE,
        font=("Segoe UI", 8, "bold"),
    )
    transcript.tag_configure(
        "notice",
        foreground=MUTED,
        font=("Segoe UI", 10, "italic"),
        justify="center",
        spacing1=6,
        spacing3=6,
    )

    status_row = ttk.Frame(body)
    status_row.pack(fill="x", pady=(10, 0))
    status = tk.StringVar(window)
    ttk.Label(
        status_row,
        textvariable=status,
        style="Muted.TLabel",
    ).pack(side="left")
    progress = ttk.Progressbar(
        status_row,
        mode="indeterminate",
        length=90,
    )

    input_row = ttk.Frame(body)
    input_row.pack(fill="x", pady=(4, 0))
    question = ttk.Entry(input_row)
    question.pack(side="left", fill="x", expand=True)
    send_button = ttk.Button(
        input_row,
        text="Send",
        style="Accent.TButton",
        command=lambda: submit(),
    )
    send_button.pack(side="left", padx=(8, 0))

    responses: Queue = Queue()
    busy = False
    generation = 0  # bumped by Clear so late answers are dropped
    dots = 0
    poll_job = None
    dots_job = None

    def show_welcome() -> None:
        transcript.configure(state="normal")
        transcript.insert("end", WELCOME + "\n", "notice")
        transcript.configure(state="disabled")

    def add_message(
        kind: str,
        label: str,
        text: str,
        source: str | None = None,
    ) -> None:
        stamp = datetime.now().strftime("%I:%M %p").lstrip("0")
        side = "user" if kind == "user" else "assistant"
        body_tag = "error_body" if kind == "error" else f"{side}_body"
        transcript.configure(state="normal")
        transcript.insert("end", f"{label}  ·  {stamp}", f"{side}_head")
        if source in ("RAG", "LLM"):
            transcript.insert("end", "  ", f"{side}_head")
            transcript.insert(
                "end",
                f" {source} ",
                (f"{side}_head", f"badge_{source.lower()}"),
            )
        transcript.insert("end", "\n", f"{side}_head")
        transcript.insert("end", text, body_tag)
        transcript.insert("end", "\n")
        transcript.configure(state="disabled")
        transcript.see("end")

    def animate_status() -> None:
        nonlocal dots, dots_job
        if not window.winfo_exists():
            return
        status.set("Thinking" + "." * (dots % 3 + 1))
        dots += 1
        dots_job = window.after(400, animate_status)

    def set_busy(value: bool) -> None:
        nonlocal busy, dots, dots_job
        busy = value
        if value:
            question.configure(state="disabled")
            send_button.state(["disabled"])
            progress.pack(side="right")
            progress.start(12)
            dots = 0
            animate_status()
            return
        if dots_job is not None:
            window.after_cancel(dots_job)
            dots_job = None
        status.set("")
        progress.stop()
        progress.pack_forget()
        question.configure(state="normal")
        send_button.state(["!disabled"])
        question.focus_set()

    def check_response() -> None:
        nonlocal poll_job
        poll_job = None
        if not window.winfo_exists():
            return
        while True:
            try:
                ticket, result = responses.get_nowait()
            except Empty:
                poll_job = window.after(100, check_response)
                return
            if ticket == generation:
                break  # answers from before Clear are discarded
        add_message(*result)
        set_busy(False)

    def ask_in_background(text: str, ticket: int) -> None:
        try:
            answer = chat.answer(role, text)
        except PermissionError as error:
            result = ("error", "Access denied", str(error), None)
        except ConnectionError:
            result = (
                "error",
                "Bookstore Assistant",
                "Ollama is unavailable. Start Ollama and try again.",
                None,
            )
        except ValueError as error:
            result = ("error", "Bookstore Assistant", str(error), None)
        except Exception as error:
            result = (
                "error",
                "Bookstore Assistant",
                f"Something went wrong: {error}",
                None,
            )
        else:
            result = (
                "assistant",
                "Bookstore Assistant",
                answer.text,
                answer.source,
            )
        responses.put((ticket, result))

    def submit(_event=None) -> None:
        nonlocal poll_job
        if busy:
            return
        text = question.get().strip()
        if not text:
            return
        question.delete(0, tk.END)
        add_message("user", "You", text)
        set_busy(True)
        Thread(
            target=ask_in_background,
            args=(text, generation),
            daemon=True,
        ).start()
        poll_job = window.after(100, check_response)

    def clear_conversation() -> None:
        nonlocal generation, poll_job
        generation += 1
        if poll_job is not None:
            window.after_cancel(poll_job)
            poll_job = None
        if busy:
            set_busy(False)
        transcript.configure(state="normal")
        transcript.delete("1.0", "end")
        transcript.configure(state="disabled")
        show_welcome()
        question.focus_set()

    def on_destroy(event) -> None:
        global _open_window
        if event.widget is not window:
            return
        for job in (poll_job, dots_job):
            if job is not None:
                try:
                    window.after_cancel(job)
                except tk.TclError:
                    pass
        if _open_window is window:
            _open_window = None

    window.bind("<Destroy>", on_destroy)
    question.bind("<Return>", submit)
    show_welcome()
    question.focus_set()
