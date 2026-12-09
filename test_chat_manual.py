from bookstore.integrations import Chat
from bookstore.models import Role
from bookstore.ollama_provider import OllamaChatProvider
from bookstore.storage import demo_store


store = demo_store()

store.store_info = """
VIP customers receive a 10 percent discount.
A negative account balance causes suspension.
The bookstore is open Monday through Friday.
"""

store.team_info = """
The team name is JWD.
Steve is one of the team members.
"""

provider = OllamaChatProvider(store)
chat = Chat(provider)

tests = [
    (
        Role.CUSTOMER,
        "What discount do VIP customers receive?",
    ),
    (
        Role.CUSTOMER,
        "What is the team name?",
    ),
    (
        Role.ADMIN,
        "What is the team name?",
    ),
    (
        Role.VISITOR,
        "Who wrote Frankenstein?",
    ),
    (
    Role.VISITOR,
    "Recommend a book involving time travel.",
    ),
    (
    Role.VISITOR,
    "Explain how photosynthesis works.",
    ),
]

for role, question in tests:
    print("\n" + "=" * 50)
    print(f"Role: {role.value}")
    print(f"Question: {question}")

    try:
        answer = chat.answer(role, question)
    except PermissionError as error:
        print(f"BLOCKED: {error}")
    except ConnectionError:
        print("ERROR: Ollama is not running.")
    else:
        print(f"Answer: {answer.text}")
        print(f"Source: {answer.source}")