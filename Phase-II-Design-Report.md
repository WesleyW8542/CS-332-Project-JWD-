# Phase II Design Report

| Item | Details |
| --- | --- |
| Course | CS 322 |
| Project | AI-Enabled Multimodal Smart Bookstore |
| Team | JWD |
| Team members | Wesley Wu, Steve Corea, Mohammed Ibrahim, Abeih Hamani, Mohammed Islam |
| Deadline | Tuesday, November 24, 2026, at 11:59 p.m. |
| Submission | 322 report upload portal |

## 1. Introduction

### System Overview

The desktop bookstore brings together the Gutenberg catalog, locally added books, customer checkout, reviews, and super-user management. The desktop sends catalog, account, and review actions to `Catalog`, `Accounts`, and `Reviews`. These services share the working `Store`. The local catalog and account activity are stored in separate SQLite files. `Authentication` checks the session account against a microphone-based voice classifier; `Chat` sends each question through `OllamaChatProvider`, which checks role access, retrieves matching store and catalog information with Chroma, and falls back to a local Ollama model.

### Collaboration Class Diagram

The first diagram shows the classes as implemented. The second is the team's original design, kept for comparison.

**Current implementation.**

![Smart Bookstore class diagram as implemented](./diagrams/class-diagram.png)

**Original design.**

![Smart Bookstore original design class diagram](./diagrams/class-diagram-original.png)

## 2. Use Cases

The numbers match the team’s existing diagram exports. Alternate and exceptional flows are included in the paired sequence diagrams where available.

| Use case | Normal scenario | Exceptional or alternate scenario | Figures |
| --- | --- | --- | --- |
| UC-01 Registration and sign-in | A visitor enrolls three microphone samples as an RC. A returning RC, VC, or SU signs in with a voice sample. | Cancelled or unusable enrollment leaves no account. Unknown, ambiguous, or suspended accounts cannot sign in. A microphone error leaves the visitor session open. | [Sign-in](diagrams/useCase1.svg), [enrollment](diagrams/useCase1_2.svg) |
| UC-02 Browse | Choose a category, author, or year, then open a title. Selecting a title records a view. | No matches gives an empty state. Visitors can open details and contribute to overall activity. | [Sequence](diagrams/useCase2.svg) |
| UC-03 Search | Search by keywords, JPEG/PNG, or both. Image results rank by similarity against locally available references. | An unreadable image gives feedback. No matches leaves the search criteria available. | [Keyword](diagrams/useCase3.svg), [image](diagrams/useCase3_2.svg) |
| UC-04 Recommendations | Return the top three based on personal activity for RC/VC and overall activity for VS/SU. | An RC/VC without history gets overall results. A small catalog returns fewer than three. | [Personal](diagrams/useCase4.svg), [overall](diagrams/useCase4_2.svg) |
| UC-05 Chat | Implemented. Check role access, retrieve relevant local material, and label the answer RAG or LLM. The assistant opens docked beside the catalog and shows example questions, a thinking indicator, timestamped messages, a RAG or LLM badge, a Copy answer link, and a Clear button. Signed-in customers can ask about their own balance, purchases, and warnings, and the super-user can ask for a finance report. | Implemented. Restricted team questions from non-super-users are rejected with an access-denied message. Finance-report questions from any other role are rejected the same way, and private account questions require a signed-in customer. An unavailable Ollama service or any other failure appears as an error message, and the chat stays usable. | [RAG](diagrams/useCase5.svg), [LLM](diagrams/useCase5_2.svg) |
| UC-06 Purchase | Show the price and ask for confirmation, then record the purchase and debit the balance. VIPs receive 10% off. | Cancel leaves the balance alone. As shown in the team diagram, confirmed underfunded purchases charge the price plus a $1 fine and suspend the account if the resulting balance is negative. | [Petri net](diagrams/PN_UC6.svg), [normal](diagrams/useCase6.svg), [underfunded](diagrams/useCase6_2.svg) |
| UC-07 Account and deposits | An active customer views balance, purchase history and warnings, then deposits a positive amount. | Invalid deposits leave the balance alone. A suspended customer needs a super-user to reopen the account. | [Sequence](diagrams/useCase7.svg) |
| UC-08 Ratings and reviews | A signed-in RC or VC submits 1–5 stars and a comment, once per title. Mask prohibited terms, weight verified purchases at 2×, and derive the order-list status. | More than three prohibited words blocks the review and records a warning. Visitors, super-users, and suspended accounts can read reviews but not post them. A second review of the same title is rejected. | [Petri net](diagrams/PN_UC8.svg), [submission](diagrams/useCase8.svg), [order lists](diagrams/useCase8_2.svg) |
| UC-09 Account status | Promote an eligible RC to VC unless the RC has more than two warnings. An SU can reopen a suspended account as RC with a deposit that restores a positive balance. | An RC with three warnings is suspended and a VC with three warnings is demoted. An insufficient reopening deposit leaves the account suspended. | [Petri net](diagrams/PN_UC9.svg), [status checks](diagrams/useCase9.svg), [reopening](diagrams/useCase9_2.svg) |
| UC-10 Add book | An SU enters bibliographic details and price, optionally attaches a JPEG/PNG cover, and saves. | Invalid fields or an unreadable cover produce feedback. Cancel leaves the catalog alone. | [Sequence](diagrams/useCase10.svg) |
| UC-11 Store and team information | An SU updates store and team notes and maintains the prohibited-word list. | The editing controls are restricted to an active SU. A failed save keeps the previous information. The chat assistant reads the current store and team notes when it answers. When an SU saves a book, the catalog index adds the new title without rebuilding the existing entries. | [Sequence](diagrams/useCase11.svg) |
| Creative feature | Select a title and choose **Similar books** in the details panel to see up to five matches ranked by category and author. | If no similar titles exist, the catalog shows an empty state. | See the sequence diagram below. |

### Creative feature sequence

```mermaid
sequenceDiagram
    actor Reader
    participant Desktop
    participant Catalog
    participant Store
    Reader->>Desktop: Select a book and choose Similar books
    Desktop->>Catalog: read_alikes(book)
    Catalog->>Store: Read catalog entries
    Store-->>Catalog: Available titles
    Catalog->>Catalog: Score shared category and author
    alt Related titles exist
        Catalog-->>Desktop: Up to five ranked titles
        Desktop-->>Reader: Display similar books
    else No related titles
        Catalog-->>Desktop: Empty list
        Desktop-->>Reader: Display no matches
    end
```

### Implementation choices reflected in the code

The current class diagram is drawn from the code; its source is `diagrams/class-diagram.mmd`. The original design also planned a face path, stored sample files, and a `BiometricStore`. `Authentication` accepts a face or voice modality, but only the voice path (`VoiceClassifier`) is implemented for UC-01. The app stores only derived voice features in the local activity database and does not implement face capture. Monetary fields use integer cents. Browse history stores an aggregate count per viewer and title. Purchase records separately preserve timestamps, amounts, and fines. Store/team notes and prohibited terms persist now; the chat assistant (UC-05) reads them when it answers. Gutenberg entries link to their free ebook pages, and checkout applies to local paid entries.

## 3. E-R Diagram

### System-wide E-R Diagram

```mermaid
erDiagram
    ACCOUNT ||--o| VOICE_PROFILE : enrolls
    ACCOUNT ||--o{ PURCHASE : makes
    BOOK ||--o{ PURCHASE : recorded_for
    ACCOUNT o|--o{ BOOK_VIEW : generates
    BOOK ||--o{ BOOK_VIEW : receives
    ACCOUNT ||--o{ REVIEW : writes
    BOOK ||--o{ REVIEW : receives
    ACCOUNT ||--o| WARNING_COUNT : accumulates
    BOOK {
        string id PK
        string title
        string author
        string category
        int year
        int price_cents
        string source_url
        string description
        blob cover
    }
    ACCOUNT {
        string id PK
        string role
        int balance_cents
        int purchases
        int spent_cents
        boolean suspended
    }
    VOICE_PROFILE {
        string account_id PK, FK
        list feature_vectors
    }
    PURCHASE {
        string id PK
        string account_id FK
        string book_id FK
        datetime purchased_at
        int price_cents
        int fine_cents
    }
    BOOK_VIEW {
        string viewer_id PK
        string book_id PK, FK
        int count
    }
    REVIEW {
        int activity_position PK
        string reviewer_id FK
        string book_id FK
        int stars
        string comment
        boolean verified_purchase
    }
    WARNING_COUNT {
        string reviewer_id PK, FK
        int count
    }
    PROHIBITED_TERM {
        string term PK
    }
    STORE_INFORMATION {
        int activity_id PK
        string store_info
        string team_info
    }
```

### Entities, Attributes, and Keys

| Logical entity | Identifier and fields |
| --- | --- |
| Book | PK `id`; title, author, category, optional year, price cents, optional source URL, description, optional cover bytes |
| Account | PK `id`; role, balance cents, purchase count, total spent cents, suspended flag |
| VoiceProfile | PK/FK `account_id`; three feature vectors |
| Purchase | PK `id`; FK `account_id`, FK `book_id`, UTC purchase time, price cents, fine cents |
| BookView | Composite key `viewer_id` and `book_id`; count. The visitor key identifies the local visitor role. |
| Review | Logical key `activity_position` (the position in the review list), FK `reviewer_id` (an RC or VC account), FK `book_id`, stars, masked comment, verified-purchase flag. The pair `reviewer_id` and `book_id` is unique, because a customer reviews a title once. |
| WarningCount | PK/FK `reviewer_id`; count |
| ProhibitedTerm | PK normalized term |
| StoreInformation | Singleton with logical key `activity_id` equal to 1, store notes, and team notes |

Purchased-book counts are cached for recommendations and verified reviews. The E-R diagram is logical. Account activity records are serialized together in a revisioned SQLite row, and local books use their own SQLite table.

## 4. Detailed Design

### Method pseudocode

The signatures show each routine's input and output. `UI` means the routine updates widgets or opens a dialog. `None` denotes either cancellation or a routine with no return value, depending on the signature. Monetary arguments ending in `_cents` are integers. Nested handlers read the widgets and session state created by their enclosing routine. Record fields are listed in Section 3. Python generates field-assignment constructors for the data classes.

#### Application startup and catalog import

```text
money(cents) -> string
  Split absolute cents into dollars and remainder
  Format with a dollar sign, two decimal places, and a leading minus if negative

main(command-line arguments) -> terminal output or desktop
  Parse mutually exclusive sync, demo, VIP demo, admin demo, and admin enrollment modes
  If sync requested, download and validate Gutenberg CSV, print count, and exit
  Build sample store for demo modes, otherwise load Gutenberg books and persisted activity
  Merge locally added books for the normal app and admin demo
  If setup fails, report the error and exit with failure
  If provisioning an admin, record three samples, enroll the username as SU, and exit
  If listing books, print title, author, and price or Free, then exit
  Select the demo actor if requested, or start as visitor in the normal app
  In the admin demo, seed one suspended account for reopening
  Launch the desktop with the store and selected actor

load_books(path) -> book ID to Book map
  Open the UTF-8 CSV and require the Gutenberg catalog columns
  For each row, skip non-text items and invalid IDs or missing titles
  Parse the ebook release year when available
  Choose the first category shelf, then any shelf, then Uncategorized
  Construct a free entry with PG-prefixed ID and Gutenberg ebook URL
  Reject a catalog with no usable records, otherwise return the map

download_catalog(path) -> imported book count
  Download to a temporary file in the destination directory
  Verify the advertised byte count when supplied
  Parse the temporary CSV to validate it and count valid entries
  Replace the old cache only after the checks pass
  Remove the temporary file if it remains and propagate errors
```

#### Catalog and image matching

```text
Catalog.__init__(store) -> Catalog
  Keep the shared Store reference

Catalog.browse(category, author, year) -> list of Book
  Visit all catalog entries
  Keep case-insensitive exact category, case-insensitive author substring,
    and exact year matches for the filters supplied
  Return the matching entries in catalog order

Catalog.search(keywords, image) -> list of Book
  Case-fold and split keywords into terms
  Keep entries whose title, author, category, or description collectively contain every term
  If image bytes were provided, rank those entries by image similarity
  Otherwise return the text matches in catalog order

Catalog.open_book(book_id, viewer_id) -> Book
  Find the book by ID and increment the view count keyed by viewer and book
  Return the book or propagate a missing ID error

Catalog.add_book(actor, book) -> None
  Require an active super-user and a unique nonblank book ID
  Require title, author, and category and reject a negative price
  If local storage is configured, save the entry before adding it to memory
  Insert it into the working catalog

Catalog.recommendations(account) -> up to 3 Books
  Use that account's activity for RC or VC and all activity for VS or SU
  Sum browse and purchase counts for titles that still exist
  If a customer has zero personal activity, use the overall ranking
  Sort by descending count and then ascending book ID and return the first three

Catalog.read_alikes(book) -> up to 5 Books
  Skip the selected title itself
  Score two points for matching category and one for matching known author
  Exclude zero scores and sort by descending score, title, then ID

read_image(path) -> bytes
  Read at most 10 MiB plus one byte and reject a file over the limit
  Return bytes or propagate a file read error

image_signature(data) -> 64-bit edge hash and 48 color values
  Decode only JPEG or PNG and reject images above 20 million pixels
  Apply EXIF orientation and resize grayscale pixels to 9 by 8
  Compare each horizontally adjacent pair to form 64 bits
  Resize RGB pixels to 4 by 4 and flatten the channels

rank_images(query, books, directory, cover_directory) -> ordered list of Book
  Compute the query signature and group supported local files by book ID in the filename
  Index the covers downloaded into the cover cache by their cache key
  Compare each candidate's stored cover, its local reference files, and its downloaded cover
  Skip unreadable local reference files
  Keep the best distance per book if it is at most 0.22
  Return books sorted by ascending distance and book ID

rank_images.distance(data) -> number
  Compute the reference signature
  Return 0.7 times normalized edge differences plus 0.3 times normalized RGB error
```

#### Accounts, checkout, and reviews

```text
Accounts.__init__(store) -> Accounts
  Keep the shared Store reference

Accounts._active_customer(account_id) -> Account
  Look up the account and reject suspended accounts and roles outside RC or VC

Accounts._validate_amount(amount_cents) -> None
  Require a positive integer number of cents

Accounts.deposit(account_id, amount_cents) -> balance cents
  Require an active customer and a valid amount
  Add the deposit and return the new balance

Accounts.reopen(actor, account_id, amount_cents) -> balance cents
  Require an active SU and a valid deposit
  Load the target account and require suspension and a resulting positive balance
  Apply the deposit, reactivate the account as RC, and return the balance

Accounts.purchase_price(price_cents, role) -> cents
  For VC return floor((90 * price_cents + 50) / 100), otherwise return list price

Accounts.checkout(account_id, book_id) -> CheckoutResult
  Require an active customer and a purchasable entry
  Compute the price and set a 100-cent fine if price exceeds current balance
  Debit price plus fine and increment purchase count and total paid, excluding the fine from spend
  Add a dated purchase record and increment the account's count for the book
  Suspend if the new balance is negative
  Otherwise promote an RC if purchases exceed 3 or total spent exceeds 20000 cents
  Return purchase status, price, balance, fine, suspension flag, and role

Reviews.__init__(store) -> Reviews
  Keep the shared Store reference

Reviews.reviewer(reviewer_id) -> Account
  Look up the account and reject a missing, suspended, or non-customer account

Reviews.submit(reviewer_id, book_id, stars, comment) -> Review
  Require an active RC or VC reviewer, an existing book, and integer stars 1 through 5
  Reject a second review of the same book by the same reviewer
  Count whole-word matches in the normalized prohibited set
  If more than three matches, increment warnings and apply role rules above two warnings
    Demote VC to RC or suspend RC, then signal a blocked review
  Otherwise mask matched words, determine whether the reviewer purchased the book,
    append the accepted review, and return it

Reviews.order_status(book_id) -> standard, to-order, or no-order
  Select the book's reviews and return standard if count is at most three
  Weight each verified review twice and every other review once
  Compare weighted points to 2 times total weight and 4 times total weight
  Return no-order below the lower bound, to-order above the upper bound, otherwise standard

Reviews.update_taboo_term(actor, term, remove) -> None
  Require an active SU and one valid term after trimming and case-folding
  If remove is true, discard the term if present, otherwise add it to the set
```

#### Voice authentication and chat

```text
BiometricClassifier.identify(modality, sample) -> account ID or None
  Interface contract: classify a supported sample and return a matching account ID or no match

Authentication.__init__(store, classifier) -> Authentication
  Keep references to the working store and classifier

Authentication.sign_in(modality, sample) -> Account
  Require a supported modality and nonempty sample
  Resolve the classifier's account ID and load its account
  Reject no match, a missing account, a visitor role, or suspension
  Return the matched active account

record_sample() -> WAV bytes
  Open the default microphone and record three seconds of mono 16-bit audio at 16 kHz
  Report an unavailable device or missing dependency
  Encode the recording as PCM WAV bytes

voice_features(sample) -> normalized numeric vector
  Decode a mono 16-bit, 16-kHz WAV and reject short, quiet, or unreadable samples
  Split into overlapping frames and remove frames below the energy threshold
  Compute a windowed FFT and mean energy in each frequency band
  Log and center band energies, combine per-band median and spread, and normalize

VoiceClassifier.__init__(store) -> VoiceClassifier
  Keep the shared store and use its enrolled voice profiles

VoiceClassifier.identify(modality, sample) -> account ID or None
  For voice, compute the sample feature vector
  Score each enrolled account by its strongest dot product with a saved vector
  Reject a missing score, a best score below 0.88, or a lead below 0.025 over the runner-up
  Return the best account ID if it passes all checks

VoiceClassifier.enroll(username, samples, role) -> Account
  Normalize username, validate its format, and reject a duplicate
  Require exactly three recordings and extract every feature vector before writing
  In one activity update, create a zero-balance account and save its feature vectors
  Return the enrolled account

Chat.__init__(provider) -> Chat
  Keep a reference to the supplied provider

Chat.answer(role, question, account) -> ChatAnswer
  Trim the question, reject blank input, and call the authorization check
  Ask the provider for a relevant local answer
  If a local answer exists, return it with source RAG
  Otherwise request a generated answer and return it with source LLM

ChatProvider.authorize(role, question, account) -> None or access error
  Ollama provider: reject finance questions from every role except an active super-user
  Ollama provider: pass a super-user immediately
  For other roles, embed the question and compare it with descriptions of restricted team information and with public store passages
  Raise an access error when the closest match is restricted team information within the distance limit
  Deny restricted information before retrieval or generation

ChatProvider.retrieve(role, question, account) -> string or None
  Ollama provider: for a super-user finance question, return the finance report built from purchases and accounts
  Ollama provider: for a customer question about their own balance, purchases, or warnings, answer from the signed-in account without calling a model
  Ollama provider: return a book summary when a catalog title appears in the question
  For book-related questions return the closest catalog match from the Chroma index
  Otherwise search the role-permitted store passages, plus team notes for a super-user, with Chroma
  Return the closest passage within the distance limit or None when no passage meets the relevance rule

ChatProvider.generate(role, question) -> string or provider error
  Ollama provider: send the allowed question to the local llama3.2:3b model
  Return the generated answer or surface a service failure to the chat screen

example_questions(role) -> list of (label, question)
  Return the recommendation and store-hours examples
  Add the team question for an SU, otherwise the VIP question

build_chat_panel(dock, chat, role, account, close) -> focus function
  Build the docked assistant with Clear and Close, a scrolling transcript, example questions,
    a multi-line input field (Enter sends, Shift+Enter adds a line), and a Send button
  Show the welcome note and the examples, then return a function that focuses the input
    and fills in an editable draft question

build_chat_panel.submit() -> UI
  Ignore blank input or a pending answer
  Show the question with a timestamp, hide the examples, disable the input, and show a thinking indicator
  Ask the chat service in a background thread with the signed-in account

build_chat_panel.check_response() -> UI
  Poll for the background answer and discard answers from before the last Clear
  Show the answer with its timestamp, a RAG or LLM badge, and a Copy answer link
  Show access, Ollama-unavailable, validation, or unexpected errors as error messages
  Re-enable the input

build_chat_panel.clear_conversation() -> UI
  Discard any pending answer, empty the transcript, and show the welcome note and examples again
```

#### Catalog vector index

```text
CatalogVectorSearch.__init__(store, index_path, query_embedding) -> CatalogVectorSearch
  Keep the shared store and use the on-disk chroma_db folder when the Gutenberg catalog is loaded
  Otherwise use a temporary in-memory collection, and mark the index as needing a refresh

CatalogVectorSearch.invalidate() -> None
  Mark the index as needing a refresh after a super-user adds a book

CatalogVectorSearch.build() -> None
  Skip if no refresh is needed
  Lock the index folder so only one app updates it at a time, then sync the catalog
  If the sync fails, mark the index as needing a refresh again and propagate the error

CatalogVectorSearch.sync(books) -> None
  Read the stored digest for every indexed book
  Describe each book by title, author, category, year, and description and hash the text
  Embed only new or changed books with nomic-embed-text in batches of 100 and save them
  Delete entries for books no longer in the catalog

CatalogVectorSearch.search(question, limit) -> list of (Book, distance)
  Return nothing for a blank question or an empty catalog
  Refresh the index first: in a background thread for catalogs over 250 books, otherwise immediately
  Embed the question and query the closest books
  Keep only books still in the catalog within distance 0.45
```

#### Finance report

```text
is_finance_question(question) -> boolean
  Case-fold the question and match finance terms such as revenue, profit, or fines collected
  Leave public policy questions, such as the overspending fine, to the normal chat path

build_report(store, actor, top_n) -> FinanceReport
  Require an active SU
  Sum book revenue, fines, and purchases from the purchase records
  Rank the top sellers by purchase count and then book ID
  Count customers and VIPs, list suspended customer IDs, and total customer balances

FinanceReport.total_income_cents() -> cents
  Return book revenue plus fines

format_report(report) -> string
  List revenue, fines, total income, purchases, customers and VIPs,
    balances held, suspended accounts, and top sellers or no purchases yet
```

#### Local storage and rollback

```text
LocalCatalog.__init__(path) -> LocalCatalog
  Keep the path to the local SQLite catalog

LocalCatalog.prepare(connection) -> None
  Create the books table if needed
  Inspect existing columns and add description or cover columns if missing

LocalCatalog.load() -> book ID to Book map
  Return an empty map for a missing database file
  Otherwise open a transaction, prepare the schema, and select saved rows
  Rebuild each row as a Book and return the map

LocalCatalog.save(book) -> None
  Open a write transaction and prepare the schema
  Insert the book metadata and cover bytes by ID, then commit
  Propagate SQL errors so the catalog can keep its existing entries

Store.change_activity() -> context manager
  Return the activity transaction context if persistence is configured
  Otherwise return a no-op context for demo data

demo_store() -> Store
  Build the fixed sixteen-book catalog, each title with a description for semantic search
  Add one RC with an opening balance of 1200 cents and sample store and team notes
  Return their in-memory store

Activity.__init__(path) -> Activity
  Keep the SQLite path and start at revision 0

Activity.prepare(connection) -> None
  Create the single-row activity table if absent

Activity.load(store) -> None
  Prepare the table and read the current revision and state if present
  Decode saved JSON and restore it into the store

Activity.snapshot(store) -> serializable dictionary
  Copy accounts, counts, receipts, reviews, terms, warnings, voice profiles, and store/team notes
  Convert dataclasses and composite keys to serializable values

Activity.restore(store, state) -> None
  Convert saved role strings to enum values and rebuild account objects
  Reuse existing account objects where possible so GUI references remain valid
  Restore counts, receipts, reviews, terms, warnings, profiles, and notes

Activity.change(store) -> context manager
  Capture the previous snapshot and run the calling operation
  If the snapshot changed, save the new state
  On a raised error, restore the previous snapshot and re-raise the error

Activity.save(state) -> None
  Start a SQLite write transaction and read the saved revision
  Reject a stale writer to avoid overwriting a newer client's state
  Store serialized state with the incremented revision and commit
  Update the in-memory revision after the commit succeeds
```

#### Desktop window and event handlers

```text
launch(store, demo, actor) -> None
  Run the desktop window for the current actor
  If it returned a session change, reopen with the returned actor
  Otherwise exit

run_window(store, demo, actor) -> (session changed, next actor)
  Build a BookstoreWindow for the actor and run it until it closes

BookstoreWindow.__init__(store, demo, actor) -> BookstoreWindow
  Create Catalog, Accounts, Reviews, and Chat services on the shared store
  Record the chat role, the signed-in customer if any, and the viewer ID (@visitor when signed out)
  Apply the shared styles and start the background cover loader
  Build the top bar, navigation bar, page header, status line, sidebar, results area,
    details panel, and docked assistant
  Bind Ctrl+F to the search box and Esc to closing the open side panel
  Show the balance box, fill the filter options, and open the home view

BookstoreWindow.run() -> (session changed, next actor)
  Run the Tk event loop, stop the cover loader, and return the session result

BookstoreWindow.build_topbar() -> UI
  Add the logo, the keyword box with Search and Search by image, and the account controls
  Show Register and Sign in to a visitor, My account and Add funds to a customer,
    and Sign out to any signed-in user outside demo mode
  Add a box showing who is signed in and the customer's balance

BookstoreWindow.build_nav() -> UI
  Add Home, All books, Recommendations, Top rated, and a Categories menu
  For an active SU add an Admin tools menu with Add book, Reopen account,
    Prohibited words, Order lists, and Store and team info
  Add the Chat assistant button

BookstoreWindow.build_filters(parent) -> UI
  Add collapsible sidebar sections for the top categories, Free ebooks and For sale,
    and author and year selectors, followed by Clear all filters

BookstoreWindow.build_details(panel) -> UI
  Add a scrolling summary, a buy button, Ratings & reviews, Similar books,
    and Ask the assistant about it

BookstoreWindow.refresh_filter_options() -> UI
  Count titles per category and keep the eight largest for the sidebar and six for the chips
  Show free and for-sale counts and fill the author and year selectors with sorted values
  Fill the Categories menu with the fifteen largest categories

BookstoreWindow.filtered(books) -> list of Book
  Keep books in a checked category, with the selected author and year,
    and matching Free ebooks or For sale when only one is checked

BookstoreWindow.sorted_books(books) -> list of Book
  Apply the chosen sort: recommended order, title, author, price either way,
    newest first, or purchase-weighted rating

BookstoreWindow.set_view(view, title, books, crumb) -> UI
  Record the view and its books, set the title and breadcrumb, show the first 24, and render

BookstoreWindow.show_home() -> UI
  Clear filters and keywords and render the home shelves

BookstoreWindow.show_all() / recommend() / top_rated() -> UI
  Show every title, the actor's top three, or reviewed titles by weighted rating and count

BookstoreWindow.search(event) -> UI
  Show the home view for blank text, otherwise clear filters and show the keyword matches

BookstoreWindow.search_image() -> UI
  Ask for a JPEG or PNG and stop if cancelled
  Search with its bytes and the current keywords and show the ranked matches
  Report an unreadable or oversized image

BookstoreWindow.similar_books() -> UI
  If a book is selected, show its read-alike results

BookstoreWindow.pick_category(name) / toggle_category(name) -> UI
  Select a category from the menu or a chip and refresh the results

BookstoreWindow.filters_changed() -> UI
  Leave the home view for All books, update the title, and render from the first page

BookstoreWindow.reset_filters() / clear_filters() -> UI
  Uncheck every filter and set author and year to Any, then refresh unless on the home view

BookstoreWindow.render() -> UI
  Highlight the active nav item and chips, then filter and sort the current books
  Show the count or No books match and draw the grid, or the table in list mode
  Refresh the details panel

BookstoreWindow.render_table(books) -> UI
  Fill the table with up to 250 rows and keep the selected row selected
  Ask the user to narrow the results when more titles match

BookstoreWindow.render_grid(books) -> UI
  Draw the home shelves, an empty state, or a cover card per book up to the shown count
  Add Show more books when titles remain

BookstoreWindow.render_home(inner) -> UI
  Show Recommended for you (Popular right now for a visitor or SU), topped up with read-alikes
  Show Top rated by readers when any reviews exist, then the rest of the collection

BookstoreWindow.make_card(parent, book) -> card
  Draw the cover, title, author, price (with the list price struck through for a VIP),
    and a Read, Buy, or View button
  Request the real cover in the background when no local cover exists

BookstoreWindow.select(book_id) -> UI
  Highlight the card and record a view in an activity transaction if the book changed
  Report a storage error, open the details panel unless the assistant is open, and refresh it

BookstoreWindow.update_details() -> UI
  Show the cover, title, author, category, year, weighted rating, price, and description
  Show Read free ebook for Gutenberg entries and the VIP price for a VIP
  Enable the buy button for free ebooks and for an active customer

BookstoreWindow.update_balance() -> UI
  Show the customer's role and balance, marking a suspended account and disabling Add funds
  Otherwise show the super-user or visitor label

BookstoreWindow.checkout() -> UI
  Stop if nothing is selected
  If the book has a Gutenberg URL, open it and report browser failure
  Otherwise calculate the customer's price, explain any fine, and request confirmation
  If confirmed, run checkout inside an activity transaction
  On success display the purchase, fine, and suspension when applicable, and refresh the balance
  On a service or storage error display feedback and keep the saved balance unchanged

BookstoreWindow.open_reviews() -> UI
  If a book is selected, open its review dialog for the current viewer
  Refresh the balance and details after the dialog closes

BookstoreWindow.add_book() -> UI
  Open the SU form and stop if cancelled
  Mark the chat's catalog index for an update, refresh the filters, and show and select the new book

BookstoreWindow.switch_session(new_actor) -> UI
  Save the replacement actor, flag a session change, and close the current window

BookstoreWindow.sign_in() -> UI
  Run the voice dialog and switch sessions only if it returns an account

BookstoreWindow.add_funds() -> UI
  Run the customer's deposit dialog, show its success message, and refresh the balance

BookstoreWindow.manage_reopening() -> UI
  Run the SU reopening dialog and display the result if completed

BookstoreWindow.open_assistant(draft) / close_assistant() -> UI
  Show the docked assistant in place of the details panel, with an optional draft question
  On close, return to the details panel if a book is selected

BookstoreWindow.ask_assistant_about_book(similar) -> UI
  Open the assistant with an editable question about the selected book or similar books
```

#### Covers and shared styles

```text
configure_styles(root) -> UI
  Use the clam theme and set the shared fonts, colors, and spacing
  Define styles for the top bar, navigation, cards, badges, buttons, tables, and feedback

cover_image(parent, book, width, height) -> image
  Try the stored cover, local reference images, and the downloaded cover in that order
  Skip unreadable or oversized images and crop the first usable one to fill the card
  Otherwise draw a generated cover with the title and author on a palette chosen from the book ID

has_cover_image(book) -> boolean
  Report whether a stored, local, or downloaded cover already exists

cover_urls(book) -> list of URLs
  Search Open Library by the short title and the first author, and use the first cover found
  Add the Project Gutenberg cover for a Gutenberg ebook

fetch_cover(book) -> cached path or None
  Return the cached cover, or None if an earlier search found nothing
  Download candidates up to 2 MiB and keep the first valid image of at least 40 by 40 pixels
  Save it in cover_cache, or record that no cover exists

CoverLoader.request(book, callback) -> None
  Skip when covers are turned off, the cover is cached or known missing,
    or three network failures have happened in a row
  Otherwise download it on one of three worker threads

CoverLoader.poll() -> UI
  Every 150 ms, pass each downloaded cover to the waiting widgets on the Tk thread
  Count consecutive network failures and reset the count after a success
```

#### Dialogs and administrative controls

```text
voice_session(parent, store, register) -> Account or None
  For registration ask for a username and capture three microphone samples
  Cancel without enrolling if any prompt is cancelled
  Enroll the new customer, display confirmation, and leave the user in the visitor session
  For sign-in capture one sample and authenticate it
  Display error feedback for invalid samples, access failures, or SQLite errors

capture(parent, title, label) -> WAV bytes or None
  Ask the user to start or cancel
  Show the recording prompt in a temporary window
  Read the microphone and close the temporary window even if capture fails

parse_amount(entry) -> cents or None
  Accept a positive dollar amount with up to two decimal places and an optional dollar sign
  Convert it to cents, or return None for invalid input

minimum_reopen_cents(balance_cents) -> cents
  Return the smallest deposit that brings the balance above zero

purchase_rows(store, account_id) -> list of (date, title, price, fine)
  List the account's purchases newest first, with the local date and any fine

ask_amount(parent, title, prompt) -> cents or None
  Ask for a dollar amount and return None if cancelled
  Parse it and re-prompt after invalid input

deposit_funds(parent, accounts, customer) -> success text or None
  Ask for the deposit, then update the account within an activity transaction
  Show errors, or return the new balance and deposited amount as text

reopen_account(parent, accounts, admin) -> success text or None
  Report when no accounts are suspended
  Otherwise open a modal listing each suspended account's balance, warnings, and minimum deposit
  Fill the deposit field with the selected account's minimum
  Call the super-user reopening operation within an activity transaction
  Show invalid amounts or failures in the dialog, or close and return the reopened account ID and balance

show_account(parent, accounts, customer) -> UI
  Open a modal with the account ID, role, status, balance, and warnings
  Explain how to reopen a suspended account
  Show the purchase history as a table of date, title, price, and fine, or No purchases yet

add_book_dialog(parent, catalog, actor) -> Book or None
  Open a modal with title, author, category, year, price, description, and cover controls
  Return the saved book or None when closed without saving

add_book_dialog.choose_cover() -> UI
  Ask for a JPEG or PNG, validate decoding and size, and retain the bytes on success
  Report failure without replacing the previous selected cover

add_book_dialog.save(event) -> UI
  Validate the year and decimal price and convert price to cents
  Generate a local ID and assemble a Book from the entered fields and optional cover
  Submit to Catalog.add_book and keep the dialog open if validation or storage fails
  Otherwise store the return value and close the dialog

edit_store_information(parent, store, actor) -> UI
  Require an active SU and display editable store and team notes

edit_store_information.save() -> UI
  Save both trimmed notes in one activity transaction
  Show a storage error or close on success

show_reviews(parent, service, book, reviewer_id) -> UI
  Open a modal with the current reviews
  Add the stars selector, comment field, and posting controls if Reviews.reviewer accepts the session
  Otherwise show a sign-in prompt in place of the posting controls

show_reviews.refresh() -> UI
  Display reviews for the book and calculate its purchase-weighted average when available

show_reviews.submit() -> UI
  Call Reviews.submit inside an activity transaction
  Catch a blocked-comment rejection inside the transaction so the warning is saved
  Show validation or storage errors; otherwise clear the comment and refresh the reviews

manage_terms(parent, service, admin) -> UI
  Open a modal with the current prohibited words and add/remove controls

manage_terms.refresh() -> UI
  Clear the list and display terms in sorted order

manage_terms.change(remove) -> UI
  Read the selected term to remove or prompt for a new term
  Update the list within an activity transaction and refresh it
  Display validation, permission, or storage errors

show_order_lists(parent, service) -> UI
  Evaluate each reviewed book's order status
  Show sorted to-order and no-order titles and omit standard titles
```

## 5. System Screens and Prototype

### Major GUI Screens

| Screen | Controls and visible results |
| --- | --- |
| Visitor catalog | Keyword and image search, Home, All books, Recommendations, Top rated, and Categories, sidebar filters, category chips, sort, grid or list view, Register and Sign in |
| Book details | Cover, rating, description, price or Read free ebook, Buy book, Ratings & reviews, Similar books, and Ask the assistant about it |
| Customer desktop | Balance box, My account, Add funds, VIP prices and badges when applicable, and purchase confirmation |
| Super-user desktop | Admin tools menu with Add book, Reopen account, Prohibited words, Order lists, and Store and team info |
| Chat assistant | Docked beside the catalog with example questions, RAG or LLM badges, Copy answer, Clear, and Close |

**Figure 1. Visitor catalog.** The main app opens in visitor mode on a cover grid of popular titles and the collection, with search, navigation, sidebar filters, voice registration, and sign-in.

![Visitor catalog and recommendations](docs/screenshots/visitor-catalog.png)

**Figure 2. Ratings and reviews.** **Ratings & reviews** in the details panel opens the reviews for a book. A signed-in customer can post one review per title; other users see a sign-in prompt.

![Book review dialog](docs/screenshots/ratings-and-reviews.png)

**Figure 3. Super-user desktop and book entry.** The **Admin tools** menu groups catalog management, account reopening, moderation, order lists, and store or team notes. The **Add book** form accepts metadata, a price, and an optional cover.

![Super-user catalog controls](docs/screenshots/super-user-catalog.png)

![Super-user add book form](docs/screenshots/add-book-form.png)

### Sample Prototype

Run `python -m bookstore --demo` from the repository root to start with a $12.00 balance.

1. Select *Pride and Prejudice* to open its details panel. Review the $8.00 price before clicking **Buy book**.

   ![Book details and checkout button at the starting balance](docs/screenshots/checkout-book-details.png)

2. Confirm the purchase. The confirmation message appears and the balance becomes $4.00.

   ![Successful purchase and remaining balance](docs/screenshots/checkout-success.png)

3. Select the $6.50 *Frankenstein*. Cancel once to verify the $4.00 balance stays in place. Try again and confirm. The app charges $6.50 plus the $1.00 fine. The balance becomes −$3.50, the account is suspended, **Buy book** and **Add funds** are disabled, and the cards show **View** instead of **Buy**.

   ![Negative balance and suspended account following checkout](docs/screenshots/checkout-suspended.png)

Use the separate super-user demo (`python -m bookstore --demo-admin`) and choose **Admin tools** › **Reopen account** to test reopening `demo-suspended`, which begins at −$0.50. Depositing $0.50 leaves the account suspended; depositing $0.75 reopens it at $0.25. The main app persists these account changes across sessions.

## 6. Group Meetings and Teamwork

### Meeting Memos

The team generally met every two weeks through Discord calls. Abeih organized the calls by checking everyone’s availability and arranging a suitable meeting day. The following summarizes the recurring meeting topics and agreements.

System planning and design: Meetings focused on how to build the AI-Enabled Multimodal Smart Bookstore and translate the project requirements into a workable design. The group discussed the use case diagrams, the E-R diagram, and the organization of the system’s functionality. Some meetings focused specifically on developing and reviewing diagrams. Major design decisions were discussed collectively so that members understood the direction of the project.

Division of responsibilities: The group agreed to divide the work among implementation, report preparation, and presentation preparation:

Wesley and Mohammed were responsible for coding and implementing the system.

Abeih, Steve, and Mohammed Ibrahim were responsible for preparing the report and preparing for the presentation.

Mohammed and Mohammed Ibrahim are separate team members. The agreed division established clear responsibilities while allowing everyone to contribute to project discussions and decisions.

### Teamwork Concerns

The team experienced occasional communication delays. Scheduling calls also required coordination around members’ availability. Abeih helped manage scheduling by checking with the group before arranging meetings, and the Discord calls provided opportunities to clarify questions and agree on the next steps.

Overall, collaboration proceeded smoothly. The workload was divided fairly, and members were comfortable with their assigned responsibilities. No major concerns about unfair task distribution or ongoing conflict were reported.

A continuing concern is maintaining consistency between the implementation, diagrams, report, and presentation. Since different members prepare these materials, changes should be communicated to the entire group. Reviewing the materials together can help ensure that the written design and presentation accurately describe the system.

## 7. Git Repository

### Repository URL

[Team GitHub repository](https://github.com/WesleyW8542/CS-332-Project-JWD-)
