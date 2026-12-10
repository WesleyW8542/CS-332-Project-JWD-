from contextlib import closing, nullcontext
from dataclasses import dataclass, field
from pathlib import Path
import sqlite3

from .activity import Activity
from .models import Account, Book, PurchaseRecord, Review, Role
from .moderation import DEFAULT_TABOO_TERMS


LOCAL_CATALOG_PATH = Path(__file__).resolve().parent.parent / "local_catalog.sqlite3"


class LocalCatalog:
    def __init__(self, path: Path = LOCAL_CATALOG_PATH):
        self.path = path

    def load(self) -> dict[str, Book]:
        if not self.path.exists():
            return {}
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            self.prepare(connection)
            rows = connection.execute(
                "SELECT id, title, author, category, year, price_cents, NULL, description, cover "
                "FROM books ORDER BY rowid"
            )
            return {row[0]: Book(*row) for row in rows}

    @staticmethod
    def prepare(connection: sqlite3.Connection) -> None:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS books (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                category TEXT NOT NULL,
                year INTEGER,
                price_cents INTEGER NOT NULL CHECK (price_cents >= 0)
            )
        """)
        columns = {row[1] for row in connection.execute("PRAGMA table_info(books)")}
        if "description" not in columns:
            connection.execute("ALTER TABLE books ADD COLUMN description TEXT NOT NULL DEFAULT ''")
        if "cover" not in columns:
            connection.execute("ALTER TABLE books ADD COLUMN cover BLOB")

    def save(self, book: Book) -> None:
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            self.prepare(connection)
            connection.execute(
                "INSERT INTO books (id, title, author, category, year, price_cents, description, cover) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (book.id, book.title, book.author, book.category, book.year, book.price_cents,
                 book.description, book.cover),
            )


@dataclass
class Store:
    """Working records for the current session."""

    books: dict[str, Book] = field(default_factory=dict)
    accounts: dict[str, Account] = field(default_factory=dict)
    browse_counts: dict[tuple[str, str], int] = field(default_factory=dict)
    purchase_counts: dict[tuple[str, str], int] = field(default_factory=dict)
    carts: dict[str, list[str]] = field(default_factory=dict)
    purchases: list[PurchaseRecord] = field(default_factory=list)
    reviews: list[Review] = field(default_factory=list)
    taboo_terms: set[str] = field(default_factory=lambda: set(DEFAULT_TABOO_TERMS))
    warnings: dict[str, int] = field(default_factory=dict)
    local_catalog: LocalCatalog | None = None
    activity: Activity | None = None
    store_info: str = ""
    team_info: str = ""
    voice_profiles: dict[str, list[list[float]]] = field(default_factory=dict)

    def change_activity(self):
        return self.activity.change(self) if self.activity else nullcontext()


def demo_store() -> Store:
    books = [
        Book(
            "B001",
            "Pride and Prejudice",
            "Jane Austen",
            "Literature",
            1813,
            800,
            description=(
                "A novel of manners about love, marriage, family, "
                "social expectations, and class."
            ),
        ),
        Book(
            "B002",
            "Frankenstein",
            "Mary Shelley",
            "Science fiction",
            1818,
            650,
            description=(
                "A scientist creates a living creature in a story "
                "about ambition, responsibility, and isolation."
            ),
        ),
        Book(
            "B003",
            "The Time Machine",
            "H. G. Wells",
            "Science fiction",
            1895,
            500,
            description=(
                "A scientist invents a machine and travels through "
                "time into the distant future."
            ),
        ),
        Book(
            "B004",
            "The Souls of Black Folk",
            "W. E. B. Du Bois",
            "Essays",
            1903,
            700,
            description=(
                "A collection of essays about race, African American "
                "life, history, inequality, and civil rights."
            ),
        ),
        Book(
            "B005",
            "Moby-Dick",
            "Herman Melville",
            "Adventure",
            1851,
            900,
            description=(
                "Captain Ahab leads the whaling ship Pequod on an "
                "obsessive hunt for the white whale that took his leg. "
                "Narrated by the sailor Ishmael, it is an epic of the sea, "
                "revenge, fate, and the limits of human obsession."
            ),
        ),
        Book(
            "B006",
            "Dracula",
            "Bram Stoker",
            "Horror",
            1897,
            750,
            description=(
                "A solicitor travels to Transylvania and discovers that "
                "his client, Count Dracula, is a vampire planning to move "
                "to England. Told through letters, diaries, and newspaper "
                "clippings, it follows a group of friends who hunt the "
                "Count across Europe."
            ),
        ),
        Book(
            "B007",
            "The Adventures of Sherlock Holmes",
            "Arthur Conan Doyle",
            "Mystery",
            1892,
            650,
            description=(
                "Twelve short detective stories in which Sherlock Holmes "
                "and his friend Dr. Watson solve puzzling crimes in "
                "Victorian London using observation and deduction. "
                "A good starting point for fans of mysteries and "
                "clever detectives."
            ),
        ),
        Book(
            "B008",
            "Alice's Adventures in Wonderland",
            "Lewis Carroll",
            "Fantasy",
            1865,
            450,
            description=(
                "A bored girl follows a white rabbit down a rabbit hole "
                "into a strange world of talking animals, the Mad Hatter, "
                "and the Queen of Hearts. A playful story full of "
                "wordplay, logic puzzles, and nonsense, loved by "
                "children and adults."
            ),
        ),
        Book(
            "B009",
            "Narrative of the Life of Frederick Douglass",
            "Frederick Douglass",
            "Autobiography",
            1845,
            600,
            description=(
                "The firsthand account of Frederick Douglass, who was born "
                "into slavery in Maryland, taught himself to read, and "
                "escaped to freedom. A powerful memoir about slavery, "
                "literacy, resistance, and human dignity."
            ),
        ),
        Book(
            "B010",
            "The Wonderful Wizard of Oz",
            "L. Frank Baum",
            "Fantasy",
            1900,
            550,
            description=(
                "A tornado carries Dorothy and her dog Toto from Kansas to "
                "the magical Land of Oz. On the Yellow Brick Road she meets "
                "the Scarecrow, the Tin Woodman, and the Cowardly Lion, "
                "and seeks the Wizard to find a way home."
            ),
        ),
        Book(
            "B011",
            "Walden",
            "Henry David Thoreau",
            "Essays",
            1854,
            700,
            description=(
                "Thoreau describes two years spent living simply in a "
                "cabin by Walden Pond in Massachusetts. A reflective work "
                "on nature, self-reliance, solitude, and living "
                "deliberately away from the pressures of society."
            ),
        ),
        Book(
            "B012",
            "The War of the Worlds",
            "H. G. Wells",
            "Science fiction",
            1898,
            550,
            description=(
                "Martians invade Victorian England with towering fighting "
                "machines and a deadly heat-ray. Seen through the eyes of "
                "an ordinary narrator, it is a classic alien invasion "
                "story about survival, fear, and the fragility of "
                "civilization."
            ),
        ),
        Book(
            "B013",
            "Treasure Island",
            "Robert Louis Stevenson",
            "Adventure",
            1883,
            600,
            description=(
                "Young Jim Hawkins finds a treasure map and sails to a "
                "remote island with a crew that includes the charming and "
                "dangerous pirate Long John Silver. A fast-moving tale "
                "of pirates, buried treasure, mutiny, and loyalty."
            ),
        ),
        Book(
            "B014",
            "Great Expectations",
            "Charles Dickens",
            "Literature",
            1861,
            800,
            description=(
                "Pip, an orphan raised in the English marshes, comes into "
                "a mysterious fortune and moves to London to become a "
                "gentleman. A coming-of-age novel about ambition, social "
                "class, guilt, loyalty, and love."
            ),
        ),
        Book(
            "B015",
            "The Prince",
            "Niccolò Machiavelli",
            "Political philosophy",
            1532,
            500,
            description=(
                "A short guide for rulers on how to gain and keep "
                "political power, written in Renaissance Italy. Famous "
                "for its blunt discussion of leadership, strategy, "
                "fear versus love, and the gap between ideals and "
                "real politics."
            ),
        ),
        Book(
            "B016",
            "Jane Eyre",
            "Charlotte Brontë",
            "Literature",
            1847,
            750,
            description=(
                "An orphaned girl grows into an independent governess and "
                "falls in love with her employer, Mr. Rochester, whose "
                "house hides a dark secret. A gothic romance about "
                "equality, moral courage, and self-respect."
            ),
        ),
    ]
    customer = Account("demo-customer", Role.CUSTOMER, balance_cents=1200)
    return Store(
        books={
            book.id: book
            for book in books
        },
        accounts={
            customer.id: customer
        },
        store_info=(
            "The bookstore is open Monday through Friday.\n"
            "Visitors can browse, search, and read book details without "
            "signing in. Visitors cannot buy books or write reviews.\n"
            "Registered customers, VIP customers, and super-users sign in "
            "with a voice sample.\n"
            "Books can be found by browsing categories, authors, or "
            "years, by keyword search, or by searching with a cover "
            "image.\n"
            "Recommendations for customers are based on their own views "
            "and purchases. Visitors see recommendations based on overall "
            "activity in the store.\n"
            "Project Gutenberg titles include a source link and a store "
            "price. Every priced title can be purchased in the app.\n"
            "Only super-users can add books to the catalog.\n"
            "Customers can deposit funds into an active account at any "
            "time.\n"
            "The My account page shows a customer's balance, warnings, "
            "and purchase history.\n"
            "VIP customers receive a 10 percent discount on paid books.\n"
            "A registered customer becomes a VIP customer after more than "
            "three purchases or more than $200 in total spending.\n"
            "If a customer cannot afford a purchase, a $1.00 fine is "
            "charged in addition to the purchase price.\n"
            "If a customer owes money or has a negative account balance, "
            "the customer's account is suspended.\n"
            "A super-user can reopen a suspended account when a deposit "
            "brings the balance above zero. The reopened account is a "
            "registered customer account.\n"
            "Signed-in customers can rate books from one to five stars "
            "and write a comment.\n"
            "Reviews from customers who bought the book count twice as "
            "much as other reviews.\n"
            "Prohibited words in a review are replaced with an asterisk. "
            "A review with more than three prohibited words is blocked "
            "and the reviewer receives a warning.\n"
            "Three warnings suspend a registered customer and demote a "
            "VIP customer to a registered customer."
        ),
        team_info=(
            "The team name is JWD.\n"
            "The team members are Wesley Wu, Steve Corea, Mohammed "
            "Ibrahim, Abeih Hamani, and Mohammed Islam.\n"
            "Steve Corea is one of the team members.\n"
            "The team built the AI-Enabled Multimodal Smart Bookstore as "
            "a course project."
        ),
    )
