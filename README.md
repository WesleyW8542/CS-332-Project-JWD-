# CS-332-Project-JWD-
Desktop bookstore with Project Gutenberg titles, keyword and image search, personalized recommendations, voice sign-in, checkout, reviews, and an Ollama-powered chat assistant.

## Run the bookstore

Install Python 3.10 or newer. After cloning or pulling the project, open PowerShell in the repository root.

### First launch on each computer

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m bookstore --sync-gutenberg
.\.venv\Scripts\python.exe -m bookstore
```

The sync command needs an internet connection and saves `pg_catalog.csv` on your computer. Git ignores this file, so each teammate downloads it once. Every loaded title receives a stable store price from $4.99 through $9.99, while its Project Gutenberg source link remains available. Everyone running the same code gets the same app features. The exact titles and counts can vary if Project Gutenberg updates its catalog between downloads. [Project Gutenberg offline catalogs](https://www.gutenberg.org/ebooks/offline_catalogs.html)

### Later launches

Run `.\.venv\Scripts\python.exe -m bookstore` to reuse your local catalog. The shorter `python` commands below assume you have activated the environment with `.\.venv\Scripts\Activate.ps1` (the prompt then starts with `(.venv)`) or selected it in VS Code. If you see `No module named 'ollama'`, the environment is not active. If PowerShell blocks the activation script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once. Search and browse work offline. The year filter uses the ebook release year for Gutenberg titles and the publication year for locally added books. Priced titles can be purchased, and **Open Project Gutenberg source** opens the title’s source page when one is available. Run the sync command again whenever you want to refresh the catalog.

### Sign in and register

The specification calls for biometric sign-in for registered customers, VIPs, and super-users. The app supports both a local password and an optional voice sample. Visitors can browse without signing in. Click **Register**, choose a username and password, and decide whether to record three voice samples too. Use **Sign in → Password** or **Sign in → Voice** afterward. Passwords are stored only as salted PBKDF2 hashes. Registration starts a customer with a $0 balance. For a local super-user, run `python -m bookstore --provision-admin USERNAME`, choose a password, and record three samples. To add a password to an older saved account, run `python -m bookstore --set-password USERNAME`. Voice matching is a course prototype and has no replay detection.

The main app saves account roles, password hashes, balances, purchase receipts, recommendations, ratings, warnings, voice features, and store/team notes locally in `bookstore_activity.sqlite3`. Demo account activity resets each time.

### Image search and reviews

Use **Search by image** to select a JPEG or PNG. Text in the search box narrows the image matches. An SU can attach a searchable cover in **Add book**. For Gutenberg covers or interior images, put reference files under `book_images/` with names such as `PG-84.jpg` or `PG-84__figure.png`, using the ebook ID from its Gutenberg page. Covers the app has downloaded into `cover_cache/` are searchable too, so a photo of a cover shown in the catalog can find that book. Image search covers the entries that have a stored, reference, or downloaded cover.

Select a book for **Ratings & reviews** or **Similar books**. Anyone can read reviews. Only a signed-in registered customer or VIP can post one, and only once per title. The default prohibited words are `awful`, `bad`, `dumb`, `hate`, `horrible`, `idiot`, `nasty`, `stupid`, `terrible`, `trash`, `ugly`, and `worst`. Each matching whole word is replaced with the same number of `*` characters, regardless of capitalization. More than three prohibited-word occurrences block the review and add a warning. Super-users open the **Admin tools** menu to add or remove **Prohibited words**, inspect **Order lists**, or update **Store and team info**. **My account** shows the balance, warnings, and purchase history.

### Recommendations

Select a book in the catalog to record a view, then click **Recommendations** to refresh the top three. Customers and VIPs get results based on their own views and purchases. Visitors and super-users get results based on overall activity in the local catalog. The main app saves activity across launches. Demo activity is session-only.

### Shopping cart

Signed-in customers and VIPs can select a priced book and choose **Add to cart**. The top bar shows **Cart (n)** for the current account. Open it to inspect the account's current prices, remove a title, or buy the selected title using the normal confirmation, VIP discount, fine, suspension, and promotion rules. A successful purchase removes that title from the cart. Main-app carts persist across launches; demo carts last for the current demo session.

### Customer checkout demos

Open `python -m bookstore` to browse Gutenberg as a visitor. To try checkout, use one of these demo modes.

| Role | Launch command |
| --- | --- |
| Registered customer | `python -m bookstore --demo` |
| VIP customer | `python -m bookstore --demo-vip` |

Both demos start with the same sixteen sample books and a fresh $12 balance without a Gutenberg download. The VIP demo shows and applies a 10% discount. For example, an $8.00 book costs $7.20. Add `--list-books` to a launch command to list the books in the terminal.

Click **Add funds** to make a demo deposit. If you confirm a purchase above your balance, the app charges the purchase price plus a $1 fine and suspends the resulting negative account.

Every demo window has **Sign out**. After signing out, use the **Sign in** menu to continue as the registered customer, VIP customer, or super-user without restarting the app. All three roles share the same in-memory demo store, so a customer suspended by a purchase appears immediately under **Admin tools → Reopen account** when you switch to the super-user. After reopening the customer, sign out again and select that customer from the menu. Demo activity still resets when the app closes.

### Super-user demo

```powershell
python -m bookstore --demo-admin
```

1. Open **Admin tools** and choose **Add book**.
2. Enter a title, author, category, publication year, and price in dollars, such as `9.50`.
3. Click **Save book**. The app displays the new entry, and you can find it using search or browse.

This mode opens with a demo super-user for testing the admin controls. The **Admin tools** menu is available to active super-users. Books you save are stored in `local_catalog.sqlite3` and appear on later launches in super-user demo mode and in the main catalog. Git ignores this database, so each computer keeps its own additions.

To try reopening an account, open **Admin tools**, choose **Reopen account**, select `demo-suspended`, and deposit more than $0.50. This demo account starts at −$0.50. You can also sign out, sign in as a customer, suspend that account with an underfunded purchase, and then switch back to the super-user to reopen it. Account balances and status reset when the app closes.


## Chatbot setup

The chatbot uses Ollama, Chroma, and local bookstore information. Answers are labeled `RAG` when retrieved from local information and `LLM` when generated from general model knowledge.

Install and open Ollama, then download the required models:

```bash
ollama pull llama3.2:3b
ollama pull nomic-embed-text
```

Run a demo:

```bash
python -m bookstore --demo
```

Select **Chat assistant** in the desktop application.

### Browsing and using the chat assistant

- The bookstore opens on a cover grid: recommendations, top-rated titles, and the rest of the collection, 24 at a time with **Show more books**. Use the nav bar for **All books**, **Recommendations**, **Top rated**, and **Categories**.
- Narrow any view with the sidebar filters (category, free or for sale, author, year), the category chips under the title, or **Sort by**. The grid and list buttons switch between covers and a table.
- Select a book to open its details panel with price, rating, and actions. Press **Esc** or the close button to hide it, and **Ctrl+F** to jump to the search box.
- Select **Ask the assistant about it** to open the assistant with an editable question about the selected title.
- Real covers are downloaded in the background from Open Library, with the Project Gutenberg cover as a fallback, and cached in `cover_cache/` (ignored by Git). Only the title and author are sent. A generated cover shows until the download finishes or when no cover exists. Set the environment variable `BOOKSTORE_COVERS=off` to keep the app offline.

- Type a question and press **Enter** or click **Send**. A "Thinking" indicator shows while the assistant answers, and the input is disabled until the answer arrives.
- Your messages and the assistant's answers have different colors and alignment. Each message shows a timestamp, and assistant answers carry a `RAG` or `LLM` badge.
- Access-denied, Ollama-unavailable, and other error messages appear in red. The window stays usable after an error.
- **Clear** empties the transcript. An answer that is still loading when you clear is discarded.
- The assistant opens beside the catalog so you can keep browsing. **Close** (or **Esc**) brings back the book details. Reopen the assistant to continue the conversation.

Current chatbot features:

- Public store-information retrieval
- Restricted team information for super-users
- Exact book lookup
- Exact RAG answers for a title's list price and VIP price
- Semantic book recommendations
- General Ollama fallback
- Role-based access checks
- `RAG` and `LLM` source labels
- Private answers about your own balance, purchases, and warnings for signed-in customers
- Super-user finance report covering revenue, fines, purchases, top sellers, and suspended accounts
- Chat window with a thinking indicator, timestamps, a scrollbar, a clear button, example questions, a Copy answer link, and Shift+Enter for new lines

Super-users can add knowledge through **Store and team info**. Detailed book descriptions improve semantic recommendations.

The semantic vector index is stored on disk in `chroma_db/` (ignored by Git), is built in batches, and reuses stored vectors on later runs, so the complete Gutenberg catalog is not re-embedded each time. When a super-user saves a book, only the new title is indexed.


## Run the tests

```powershell
python -m unittest discover -s tests -t .
```

Install `requirements.txt` first. The tests cover checkout, fines, VIP pricing and promotion, reopening, who can post reviews, warnings, order lists, recommendations, read-alikes, the SQLite activity store, the finance report, and the chat and cover helpers. They do not need a microphone, a Gutenberg download, or a running Ollama server.

## Code guide

| File | Starting point |
| --- | --- |
| `models.py` and `storage.py` | Shared records, sample data, and SQLite storage for added books |
| `catalog.py` | Browse, keyword search, recommendations, book entry, and combined keyword and image search |
| `account_ui.py` | Desktop account summary, deposits, and reopening |
| `cart.py` and `cart_ui.py` | Per-account persistent carts and the cart window |
| `accounts.py` | Deposits, purchases, fines, VIP promotion, and account reopening |
| `reviews.py` | Ratings, purchaser weighting, taboo terms, warnings, and order status |
| `integrations.py` | Authentication and role-aware RAG/LLM interfaces |
| `__main__.py` and `desktop.py` | Terminal commands and desktop interface |
| `theme.py` | Colors, ttk styles, and shared widgets (rounded buttons, scrolling frames) |
| `cover_art.py` and `cover_fetch.py` | Cover images: real covers downloaded in the background and cached, with generated covers as a fallback |
| `admin.py` | Super-user book entry, cover attachment, and store/team information |
| `activity.py` | Transactional local account and activity storage |
| `auth_ui.py` and `voice.py` | Microphone enrollment and voice matching |
| `image_search.py` | Matching against stored covers and interior images |
| `review_ui.py` | Ratings, reviews, prohibited words, and order lists |
| `gutenberg.py` | Download and parse the official catalog |
| `ollama_provider.py` | Role authorization, RAG retrieval, catalog routing, and Ollama fallback |
| `catalog_vectors.py` | Chroma semantic catalog indexing and search |
| `chat_ui.py` | Docked chat panel with timestamped messages, a thinking indicator, conversation controls, and background responses |

UC-05 (chat) includes the docked assistant, account-aware private answers, the super-user finance report, persistent catalog indexing that updates when a book is added, and automated tests. Run the tests with `python -m unittest discover -s tests -t .`.
