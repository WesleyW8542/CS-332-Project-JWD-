"""Shared colors, ttk styles, and small widgets for the desktop UI."""
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

INK = "#1f1d1a"
MUTED = "#6b6760"
PAPER = "#f4f3ef"
WHITE = "#ffffff"
BORDER = "#dcdad3"
ACCENT = "#e0581c"
ACCENT_HOVER = "#c64a12"
ACCENT_SOFT = "#fbe6da"
GREEN = "#0f4d2c"
RED = "#c8102e"
SUCCESS = "#1d6b3f"
WARNING = "#b3261e"
FIELD = "#e9e7e1"

BODY_FONT = ("Segoe UI", 10)
SMALL_FONT = ("Segoe UI", 9)
HEADING_FONT = "Georgia"


def configure_styles(root: tk.Misc) -> None:
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=BODY_FONT, foreground=INK, background=PAPER,
                    bordercolor=BORDER, focuscolor=ACCENT)
    style.configure("TFrame", background=PAPER)
    style.configure("Page.TFrame", background=PAPER)
    style.configure("Card.TFrame", background=WHITE, borderwidth=1, relief="solid", bordercolor=BORDER)
    style.configure("Line.TFrame", background=BORDER)
    style.configure("Underline.TFrame", background=ACCENT)

    style.configure("Logo.TLabel", font=(HEADING_FONT, 20, "bold"))
    style.configure("Title.TLabel", font=(HEADING_FONT, 22, "bold"))
    style.configure("Section.TLabel", font=(HEADING_FONT, 15, "bold"))
    style.configure("SidebarHeading.TLabel", font=(HEADING_FONT, 11, "bold"))
    style.configure("PanelHeading.TLabel", font=("Segoe UI", 11, "bold"))
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("Crumb.TLabel", foreground=MUTED, font=SMALL_FONT)
    style.configure("CardTitle.TLabel", font=("Segoe UI", 10, "bold"))
    style.configure("CardAuthor.TLabel", foreground=MUTED, font=SMALL_FONT)
    style.configure("Price.TLabel", foreground=ACCENT, font=("Segoe UI", 13))
    style.configure("Balance.TLabel", font=("Segoe UI", 10, "bold"))
    style.configure("BalanceRole.TLabel", foreground=MUTED, font=SMALL_FONT)
    style.configure("Badge.TLabel", background=GREEN, foreground=WHITE,
                    font=("Segoe UI", 8), padding=(7, 2))
    style.configure("Sale.Badge.TLabel", background=RED)
    style.configure("Success.TLabel", foreground=SUCCESS)
    style.configure("Warning.TLabel", foreground=WARNING)
    style.configure("CardText.TLabel", background=WHITE, foreground=MUTED,
                    font=("Segoe UI", 9, "bold"))

    style.configure("TButton", padding=(12, 6), background=PAPER, bordercolor="#bdbab2",
                    lightcolor=PAPER, darkcolor=PAPER)
    style.map("TButton", background=[("active", "#ebe9e3")],
              lightcolor=[("active", "#ebe9e3")], darkcolor=[("active", "#ebe9e3")],
              foreground=[("disabled", "#a7a39b")], bordercolor=[("disabled", BORDER)])
    style.configure("Small.TButton", padding=(9, 4), font=SMALL_FONT, width=0)
    style.configure("Accent.TButton", background=ACCENT, foreground=WHITE,
                    lightcolor=ACCENT, darkcolor=ACCENT, bordercolor=ACCENT)
    style.map("Accent.TButton",
              background=[("disabled", "#efd9cc"), ("pressed", ACCENT_HOVER), ("active", ACCENT_HOVER)],
              lightcolor=[("disabled", "#efd9cc"), ("active", ACCENT_HOVER)],
              darkcolor=[("disabled", "#efd9cc"), ("active", ACCENT_HOVER)],
              bordercolor=[("disabled", "#efd9cc"), ("active", ACCENT_HOVER)],
              foreground=[("disabled", WHITE)])
    # Flat text buttons for the nav bar and inline links.
    for name, color in (("Nav", INK), ("ActiveNav", ACCENT), ("Link", ACCENT), ("AccentNav", ACCENT)):
        style.configure(f"{name}.TButton", background=PAPER, lightcolor=PAPER, darkcolor=PAPER,
                        bordercolor=PAPER, foreground=color, padding=(4, 8), width=0,
                        font=("Segoe UI", 10, "bold") if name == "ActiveNav" else BODY_FONT)
        style.map(f"{name}.TButton", background=[("active", PAPER)],
                  lightcolor=[("active", PAPER)], darkcolor=[("active", PAPER)],
                  bordercolor=[("active", PAPER)],
                  foreground=[("disabled", "#a7a39b"),
                              ("active", ACCENT_HOVER if color == ACCENT else ACCENT)])
    style.configure("Link.TButton", padding=(0, 2), font=SMALL_FONT)
    style.configure("Icon.TButton", padding=(8, 4), width=0, background=PAPER,
                    lightcolor=PAPER, darkcolor=PAPER, bordercolor=PAPER, foreground=MUTED,
                    font=("Segoe UI", 12))
    style.map("Icon.TButton", foreground=[("selected", INK), ("active", ACCENT)],
              background=[("selected", FIELD), ("active", PAPER)],
              lightcolor=[("selected", FIELD)], darkcolor=[("selected", FIELD)],
              bordercolor=[("selected", FIELD)])
    style.configure("Search.TButton", background=ACCENT, foreground=WHITE, bordercolor=ACCENT,
                    lightcolor=ACCENT, darkcolor=ACCENT, padding=(14, 7))
    style.map("Search.TButton", background=[("active", ACCENT_HOVER)],
              lightcolor=[("active", ACCENT_HOVER)], darkcolor=[("active", ACCENT_HOVER)])
    # Nav-bar dropdowns: plain text with a "▾" in the label instead of clam's large arrow.
    style.layout("Nav.TMenubutton", [
        ("Menubutton.border", {"sticky": "nswe", "children": [
            ("Menubutton.padding", {"sticky": "nswe", "children": [
                ("Menubutton.label", {"sticky": ""}),
            ]}),
        ]}),
    ])
    style.configure("Nav.TMenubutton", background=PAPER, bordercolor=PAPER, lightcolor=PAPER,
                    darkcolor=PAPER, padding=(4, 8))
    style.map("Nav.TMenubutton", background=[("active", PAPER)], foreground=[("active", ACCENT)])
    style.layout("Accent.TMenubutton", style.layout("Nav.TMenubutton"))
    style.configure("Accent.TMenubutton", background=ACCENT, foreground=WHITE,
                    bordercolor=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT,
                    padding=(12, 6))
    style.map("Accent.TMenubutton",
              background=[("pressed", ACCENT_HOVER), ("active", ACCENT_HOVER)],
              lightcolor=[("active", ACCENT_HOVER)], darkcolor=[("active", ACCENT_HOVER)],
              bordercolor=[("active", ACCENT_HOVER)])

    style.configure("TEntry", fieldbackground=FIELD, padding=8, bordercolor=FIELD,
                    lightcolor=FIELD, darkcolor=FIELD)
    style.map("TEntry", bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)])
    style.configure("TCombobox", padding=5, arrowsize=14, bordercolor=FIELD, lightcolor=FIELD,
                    darkcolor=FIELD, background=FIELD, arrowcolor=INK)
    style.map("TCombobox",
              fieldbackground=[("readonly", FIELD)],
              background=[("readonly", FIELD), ("active", "#dedbd3")],
              selectbackground=[("readonly", FIELD)],
              selectforeground=[("readonly", INK)],
              bordercolor=[("focus", ACCENT)])
    style.configure("TCheckbutton", padding=(0, 3), indicatorbackground=WHITE,
                    indicatorforeground=WHITE, upperbordercolor="#8a867e",
                    lowerbordercolor="#8a867e", indicatormargin=(0, 0, 8, 0))
    style.map("TCheckbutton",
              indicatorbackground=[("selected", ACCENT), ("active", "#f6eee8")],
              upperbordercolor=[("selected", ACCENT)], lowerbordercolor=[("selected", ACCENT)],
              background=[("active", PAPER)], foreground=[("active", ACCENT)])

    style.configure("Treeview", background=WHITE, fieldbackground=WHITE, rowheight=36,
                    bordercolor=BORDER, borderwidth=1)
    style.configure("Treeview.Heading", background=FIELD, padding=(6, 8), relief="flat",
                    borderwidth=0, font=("Segoe UI", 10, "bold"))
    style.map("Treeview.Heading", background=[("active", "#dedbd3")])
    style.map("Treeview", background=[("selected", ACCENT_SOFT)], foreground=[("selected", INK)])

    # Slim scrollbars without arrow buttons.
    for orient in ("Vertical", "Horizontal"):
        style.layout(f"{orient}.TScrollbar", [
            (f"{orient}.Scrollbar.trough", {"sticky": "nswe", "children": [
                (f"{orient}.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"}),
            ]}),
        ])
    style.configure("TScrollbar", troughcolor=PAPER, background="#cfccc4", bordercolor=PAPER,
                    lightcolor="#cfccc4", darkcolor="#cfccc4", gripcount=0, arrowsize=9)
    style.map("TScrollbar", background=[("active", "#b3afa6")])
    style.configure("TSeparator", background=BORDER)
    style.configure("TProgressbar", background=ACCENT, troughcolor=FIELD, bordercolor=FIELD,
                    lightcolor=ACCENT, darkcolor=ACCENT)


def autohide_scrollbar(scrollbar: ttk.Scrollbar, before: tk.Misc, side: str = "right"):
    """Return a yscrollcommand that shows the packed scrollbar only when needed."""
    def update(first: str, last: str) -> None:
        if float(first) <= 0.0 and float(last) >= 1.0:
            scrollbar.pack_forget()
        elif not scrollbar.winfo_manager():
            scrollbar.pack(side=side, fill="y", before=before)
        scrollbar.set(first, last)
    return update


def text_box(parent: tk.Misc, **options) -> tk.Text:
    """A flat white text widget matching the entry fields."""
    settings = dict(
        wrap="word", background=WHITE, foreground=INK, insertbackground=INK,
        relief="flat", borderwidth=0, highlightthickness=1, highlightbackground=BORDER,
        highlightcolor=ACCENT, font=BODY_FONT, padx=8, pady=6,
    )
    settings.update(options)
    return tk.Text(parent, **settings)


class Pill(tk.Canvas):
    """A rounded outline button, used for chips and the Buy buttons on cards."""

    def __init__(self, parent: tk.Misc, text: str, command=None, *, background: str = PAPER,
                 font=BODY_FONT, padx: int = 14, pady: int = 4, filled: bool = False):
        self._font = tkfont.Font(root=parent, font=font)
        self._text = text
        self._padx, self._pady = padx, pady
        self._command = command
        self._filled = filled
        self._enabled = True
        self._selected = False
        self._hover = False
        self._focused = False
        super().__init__(parent, highlightthickness=0, borderwidth=0, background=background,
                         cursor="hand2", takefocus=1)
        self._resize()
        self.bind("<Enter>", lambda _e: self._set("_hover", True))
        self.bind("<Leave>", lambda _e: self._set("_hover", False))
        self.bind("<FocusIn>", lambda _e: self._set("_focused", True))
        self.bind("<FocusOut>", lambda _e: self._set("_focused", False))
        self.bind("<ButtonRelease-1>", self._click)
        self.bind("<Return>", self._click)
        self.bind("<space>", self._click)

    def _resize(self) -> None:
        width = self._font.measure(self._text) + 2 * self._padx + 2
        height = self._font.metrics("linespace") + 2 * self._pady + 2
        self.configure(width=width, height=height)
        self._draw()

    def _set(self, name: str, value: bool) -> None:
        setattr(self, name, value)
        self._draw()

    def _click(self, event=None) -> str | None:
        if self._enabled and self._command:
            if event is not None and event.type == tk.EventType.ButtonRelease:
                inside = 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height()
                if not inside:
                    return None
            self._command()
        return "break"

    def _draw(self) -> None:
        self.delete("all")
        width, height = int(self["width"]), int(self["height"])
        radius = (height - 2) / 2
        x1, y1, x2, y2 = 1, 1, width - 1, height - 1
        active = self._selected or (self._filled and self._enabled)
        if not self._enabled:
            outline, fill, color = BORDER, self["background"], "#a7a39b"
        elif active:
            outline = fill = ACCENT_HOVER if self._hover else ACCENT
            color = WHITE
        else:
            outline = ACCENT if (self._hover or self._focused) else "#8a867e"
            fill = "#fbf3ee" if self._hover else self["background"]
            color = ACCENT if self._hover else INK
        points = [x1 + radius, y1, x2 - radius, y1, x2, y1, x2, y1 + radius, x2, y2 - radius,
                  x2, y2, x2 - radius, y2, x1 + radius, y2, x1, y2, x1, y2 - radius,
                  x1, y1 + radius, x1, y1]
        self.create_polygon(points, smooth=True, outline=outline, fill=fill,
                            width=2 if self._focused else 1)
        self.create_text(width / 2, height / 2, text=self._text, fill=color, font=self._font)

    def set_text(self, text: str) -> None:
        self._text = text
        self._resize()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        self._draw()

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        self._draw()


class ScrollFrame(ttk.Frame):
    """A vertically scrolling frame. Put children in .inner."""

    def __init__(self, parent: tk.Misc, background: str = PAPER, **options):
        super().__init__(parent, **options)
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0, background=background)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.configure(yscrollcommand=autohide_scrollbar(self.scrollbar, self.canvas))
        self.inner = ttk.Frame(self.canvas)
        self._window = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._update_region)
        self.canvas.bind("<Configure>", self._fit_width)
        self.canvas._scroll_owner = self  # found by the shared mouse-wheel handler

    def _update_region(self, _event=None) -> None:
        self.canvas.configure(scrollregion=(0, 0, self.inner.winfo_reqwidth(),
                                            self.inner.winfo_reqheight()))

    def _fit_width(self, event) -> None:
        self.canvas.itemconfigure(self._window, width=event.width)

    def scroll_to_top(self) -> None:
        self.canvas.yview_moveto(0)

    def scroll(self, units: int) -> None:
        if self.inner.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(units, "units")


def install_mouse_wheel(root: tk.Misc) -> None:
    """Route the mouse wheel to whichever ScrollFrame is under the pointer."""
    def on_wheel(event) -> None:
        widget = event.widget
        while widget is not None and not isinstance(widget, str):
            owner = getattr(widget, "_scroll_owner", None)
            if owner is not None:
                owner.scroll(-1 * (event.delta // 120 or (1 if event.delta > 0 else -1)) * 3)
                return
            widget = getattr(widget, "master", None)
    root.bind_all("<MouseWheel>", on_wheel, add="+")
