import tkinter as tk
from tkinter import ttk
from queue import Empty, Queue
from threading import Thread
from .integrations import Chat
from .models import Role


def show_chat(
    parent: tk.Misc,
    chat: Chat,
    role: Role,
) -> None:
    window = tk.Toplevel(parent)
    window.title("Bookstore Assistant")
    window.geometry("620x460")
    window.minsize(480, 360)
    window.transient(parent)

    body = ttk.Frame(window, padding=18)
    body.pack(fill="both", expand=True)

    ttk.Label(
        body,
        text="Bookstore Assistant",
        style="Section.TLabel",
    ).pack(anchor="w")

    ttk.Label(
        body,
        text=f"Current role: {role.value}",
        style="Muted.TLabel",
    ).pack(anchor="w", pady=(2, 12))

    transcript = tk.Text(
        body,
        wrap="word",
        state="disabled",
        padx=12,
        pady=12,
    )
    transcript.pack(fill="both", expand=True)

    input_row = ttk.Frame(body)
    input_row.pack(fill="x", pady=(12, 0))

    question = ttk.Entry(input_row)
    question.pack(side="left", fill="x", expand=True)
    responses = Queue()

    def append_message(label: str, message: str) -> None:
        transcript.configure(state="normal")
        transcript.insert(
            "end",
            f"{label}\n{message}\n\n",
        )
        transcript.configure(state="disabled")
        transcript.see("end")

    def finish_response(label: str, message: str) -> None:
        append_message(label, message)

        question.configure(state="normal")
        send_button.state(["!disabled"])
        question.focus_set()


    def check_response() -> None:
        try:
            label, message = responses.get_nowait()
        except Empty:
            window.after(100, check_response)
            return

        finish_response(label, message)


    def ask_in_background(text: str) -> None:
        try:
            answer = chat.answer(role, text)
        except PermissionError as error:
            result = (
                "Access denied",
                str(error),
            )
        except ConnectionError:
            result = (
                "Bookstore Assistant",
                "Ollama is unavailable. Start Ollama and try again.",
            )
        except ValueError as error:
            result = (
                "Bookstore Assistant",
                str(error),
            )
        else:
            result = (
                f"Bookstore Assistant [{answer.source}]",
                answer.text,
            )

        responses.put(result)


    def submit(_event=None) -> None:
        text = question.get().strip()

        if not text:
            return

        question.delete(0, tk.END)
        append_message("You", text)

        question.configure(state="disabled")
        send_button.state(["disabled"])

        worker = Thread(
            target=ask_in_background,
            args=(text,),
            daemon=True,
        )
        worker.start()

        window.after(100, check_response)

    send_button = ttk.Button(
        input_row,
        text="Send",
        style="Accent.TButton",
        command=submit,
    )
    send_button.pack(side="left", padx=(8, 0))

    question.bind("<Return>", submit)
    question.focus_set()