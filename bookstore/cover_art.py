from io import BytesIO
from pathlib import Path
from tkinter import Misc
from zlib import crc32

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageTk

from .cover_fetch import cached_cover
from .image_search import IMAGE_DIR, IMAGE_EXTENSIONS, read_image
from .models import Book


PALETTES = (
    ("#26483c", "#dfc58d"),
    ("#443b58", "#e5c9df"),
    ("#784534", "#f1d7a5"),
    ("#27465e", "#c3dbe2"),
)


def _font(size: int, name: str) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.load_default(size=size)


def _local_paths(book: Book) -> list[Path]:
    if book.id != Path(book.id).name:
        return []
    return [IMAGE_DIR / (book.id + suffix) for suffix in sorted(IMAGE_EXTENSIONS)]


def has_cover_image(book: Book) -> bool:
    """True if the book already has a real cover, so nothing needs downloading."""
    return (book.cover is not None or cached_cover(book.id) is not None
            or any(path.is_file() for path in _local_paths(book)))


def cover_image(parent: Misc, book: Book, width: int, height: int) -> ImageTk.PhotoImage:
    for source in (book.cover, *_local_paths(book), cached_cover(book.id)):
        if source is None:
            continue
        try:
            data = source if isinstance(source, bytes) else read_image(source)
            with Image.open(BytesIO(data), formats=["JPEG", "PNG", "GIF"]) as image:
                if image.width * image.height <= 20_000_000:
                    # Crop to fill so every cover in a grid lines up.
                    fitted = ImageOps.fit(ImageOps.exif_transpose(image).convert("RGB"),
                                          (width, height), Image.LANCZOS)
                    return ImageTk.PhotoImage(fitted, master=parent)
        except (OSError, ValueError, Image.DecompressionBombError):
            continue

    base, accent = PALETTES[crc32(book.id.encode()) % len(PALETTES)]
    image = Image.new("RGB", (width, height), base)
    draw = ImageDraw.Draw(image)
    draw.rectangle((5, 5, width - 6, height - 6), outline=accent)
    draw.line((11, 13, width - 12, 13), fill=accent)
    draw.line((11, height - 14, width - 12, height - 14), fill=accent)
    text_width = width - 20

    def fits(text: str, font: ImageFont.FreeTypeFont) -> bool:
        return draw.textlength(text, font=font) <= text_width

    def ellipsize(text: str, font: ImageFont.FreeTypeFont) -> str:
        while text and not fits(text + "…", font):
            text = text[:-1].rstrip()
        return text + "…"

    def wrap_lines(text: str, font: ImageFont.FreeTypeFont, lines: int) -> list[str]:
        # Word-wrap by measured pixel width, so long titles and non-Latin scripts fit.
        wrapped: list[str] = []
        current = ""
        for word in text.split():
            candidate = f"{current} {word}".strip()
            if fits(candidate, font):
                current = candidate
                continue
            if current:
                wrapped.append(current)
            while not fits(word, font) and len(word) > 1:
                cut = len(word) - 1
                while cut > 1 and not fits(word[:cut] + "-", font):
                    cut -= 1
                wrapped.append(word[:cut] + "-")
                word = word[cut:]
            current = word
        if current:
            wrapped.append(current)
        if len(wrapped) > lines:
            wrapped = wrapped[:lines - 1] + [ellipsize(" ".join(wrapped[lines - 1:]), font)]
        return wrapped

    def cover_text(text: str, name: str, size: int, y: int, lines: int) -> None:
        # Shrink slightly rather than split a word across lines.
        words = text.split()
        for candidate in range(size, max(7, size - 3) - 1, -1):
            font = _font(candidate, name)
            if all(fits(word, font) for word in words):
                break
        for index, line in enumerate(wrap_lines(text, font, lines)):
            draw.text((width // 2, y + index * (font.size + 3)), line,
                      fill="#fff8e8", font=font, anchor="mt")

    cover_text(book.title, "georgia.ttf", max(9, width // 8), height // 4, 3)
    cover_text(book.author, "segoeui.ttf", max(8, width // 11), height * 2 // 3, 2)
    return ImageTk.PhotoImage(image, master=parent)
