"""Download real book covers in the background and cache them on disk.

Covers come from Open Library (searched by title and author), with the
Project Gutenberg cover as a fallback for Gutenberg ebooks. Only catalog
data (title and author) is sent. Set BOOKSTORE_COVERS=off to stay offline.
"""
import json
import os
import re
import tkinter as tk
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from queue import Empty, Queue
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .models import Book

CACHE_DIR = Path(__file__).resolve().parent.parent / "cover_cache"
USER_AGENT = "SmartBookstore/1.0 (desktop catalog app)"
MAX_COVER_BYTES = 2 * 1024 * 1024
SEARCH_URL = "https://openlibrary.org/search.json"
OPEN_LIBRARY_COVER = "https://covers.openlibrary.org/b/id/{}-M.jpg?default=false"
GUTENBERG_COVER = "https://www.gutenberg.org/cache/epub/{0}/pg{0}.cover.medium.jpg"
# Stop trying for the rest of the session after this many network failures in a row.
MAX_NETWORK_FAILURES = 3


def covers_enabled() -> bool:
    return os.environ.get("BOOKSTORE_COVERS", "on").strip().lower() not in ("off", "0", "false", "no")


def _key(book_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", book_id)


def cached_cover(book_id: str, directory: Path = CACHE_DIR) -> Path | None:
    path = directory / f"{_key(book_id)}.jpg"
    return path if path.is_file() else None


def known_missing(book_id: str, directory: Path = CACHE_DIR) -> bool:
    return (directory / f"{_key(book_id)}.none").is_file()


def search_title(title: str) -> str:
    """Drop Gutenberg-style subtitles: 'Frankenstein; Or, The Modern Prometheus' -> 'Frankenstein'."""
    return re.split(r"[;:\n\r]", title, maxsplit=1)[0].strip()


def search_author(author: str) -> str:
    """'Shelley, Mary Wollstonecraft, 1797-1851; Other' -> 'Mary Wollstonecraft Shelley'."""
    first = re.split(r";", author, maxsplit=1)[0]
    first = re.sub(r"\[[^\]]*\]|\([^)]*\)", "", first)
    parts = [part.strip() for part in first.split(",")]
    parts = [part for part in parts if part and not re.search(r"\d", part)]
    if not parts or parts[0].casefold() in ("unknown author", "anonymous", "various"):
        return ""
    if len(parts) >= 2:
        return f"{parts[1]} {parts[0]}"
    return parts[0]


def _get(url: str) -> bytes:
    with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=12) as response:
        data = response.read(MAX_COVER_BYTES + 1)
    if len(data) > MAX_COVER_BYTES:
        raise ValueError("Cover image is too large.")
    return data


def cover_urls(book: Book) -> list[str]:
    """Candidate cover URLs, best first. Raises OSError if Open Library is unreachable."""
    urls = []
    title = search_title(book.title)
    if title:
        params = {"title": title, "limit": 3, "fields": "cover_i"}
        author = search_author(book.author)
        if author:
            params["author"] = author
        docs = json.loads(_get(f"{SEARCH_URL}?{urlencode(params)}")).get("docs", [])
        urls += [OPEN_LIBRARY_COVER.format(doc["cover_i"]) for doc in docs if doc.get("cover_i")][:1]
    number = book.id.removeprefix("PG-")
    if book.id.startswith("PG-") and number.isdecimal():
        urls.append(GUTENBERG_COVER.format(number))
    return urls


def _valid_image(data: bytes) -> bool:
    from PIL import Image

    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "GIF"]) as image:
            return image.width >= 40 and image.height >= 40
    except (OSError, ValueError, Image.DecompressionBombError):
        return False


def fetch_cover(book: Book, directory: Path = CACHE_DIR) -> Path | None:
    """Return a cached cover path, downloading it if needed; None if no cover exists."""
    cached = cached_cover(book.id, directory)
    if cached or known_missing(book.id, directory):
        return cached
    for url in cover_urls(book):
        try:
            data = _get(url)
        except (OSError, ValueError):
            continue
        if _valid_image(data):
            directory.mkdir(parents=True, exist_ok=True)
            path = directory / f"{_key(book.id)}.jpg"
            partial = path.with_suffix(".part")
            partial.write_bytes(data)
            partial.replace(path)
            return path
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{_key(book.id)}.none").touch()
    return None


class CoverLoader:
    """Fetch covers on worker threads; run callbacks on the Tk thread."""

    def __init__(self, widget: tk.Misc, workers: int = 3):
        self._widget = widget
        self._pool = ThreadPoolExecutor(workers, thread_name_prefix="covers")
        self._done: Queue = Queue()
        self._pending: dict[str, list[Callable[[Path], None]]] = {}
        self._failures = 0
        self._job = widget.after(150, self._poll)

    def request(self, book: Book, callback: Callable[[Path], None]) -> None:
        if (not covers_enabled() or self._failures >= MAX_NETWORK_FAILURES
                or cached_cover(book.id) or known_missing(book.id)):
            return
        if book.id in self._pending:
            self._pending[book.id].append(callback)
            return
        self._pending[book.id] = [callback]
        self._pool.submit(self._work, book)

    def _work(self, book: Book) -> None:
        if self._failures >= MAX_NETWORK_FAILURES:
            self._done.put((book.id, None, False))
            return
        try:
            self._done.put((book.id, fetch_cover(book), False))
        except (OSError, ValueError):
            self._done.put((book.id, None, True))

    def _poll(self) -> None:
        try:
            if not self._widget.winfo_exists():
                return
        except tk.TclError:
            return
        while True:
            try:
                book_id, path, network_error = self._done.get_nowait()
            except Empty:
                break
            self._failures = self._failures + 1 if network_error else 0
            for callback in self._pending.pop(book_id, []):
                if path is not None:
                    try:
                        callback(path)
                    except tk.TclError:
                        pass  # the widget went away while the cover downloaded
        self._job = self._widget.after(150, self._poll)

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
