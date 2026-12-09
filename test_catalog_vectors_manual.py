from bookstore.catalog_vectors import CatalogVectorSearch
from bookstore.storage import demo_store


store = demo_store()
vector_search = CatalogVectorSearch(store)

vector_search.build()

if vector_search.collection is None:
    print("No catalog index was created.")
else:
    print(
        "Books stored in catalog index: "
        f"{vector_search.collection.count()}"
    )

questions = [
    "Find a classic science-fiction book about time travel.",
    "Recommend an early science-fiction novel.",
    "I want a book about society and race.",
    "What is the project team name?",
    "When is the bookstore open?",
    "What happens when a customer has a negative balance?",
]

for question in questions:
    print("\n" + "=" * 60)
    print(f"Question: {question}")
    print("Semantic matches:")

    matches = vector_search.search(
        question,
        limit=3,
    )

    for book, distance in matches:
        print(
            f"{distance:.4f} | "
            f"{book.title} by {book.author}"
        )