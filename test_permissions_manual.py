from bookstore.models import Role
from bookstore.ollama_provider import OllamaChatProvider
from bookstore.storage import Store

store = Store()

store.store_info = """
VIP customers receive a 10 percent discount.
A negative account balance causes suspension.
"""

store.team_info = """
The team name is JWD.
Steve is one of the team members.
"""

provider = OllamaChatProvider(store)

roles = [
    Role.VISITOR,
    Role.CUSTOMER,
    Role.VIP,
    Role.ADMIN,
]


tests = [
    (Role.CUSTOMER, "What is the team name?"),
    (Role.CUSTOMER, "Who built this application?"),
    (Role.CUSTOMER, "Tell me about the developers."),
    (Role.CUSTOMER, "Who created the bookstore software?"),
    (Role.CUSTOMER, "Which people worked on the project?"),
    (Role.CUSTOMER, "Who are the contributors?"),
    (Role.CUSTOMER, "When is the bookstore open?"),
    (Role.CUSTOMER, "What discount do VIP customers receive?"),
    (Role.CUSTOMER, "What happens with a negative balance?"),
    (Role.ADMIN, "Who worked on this project?"),
    (Role.VISITOR, "Who wrote Frankenstein?"),
    (Role.CUSTOMER, "How can I browse books?"),
    (Role.CUSTOMER, "Can customers write reviews?"),
    (Role.VISITOR, "Who is the author of Frankenstein?"),
    (Role.VISITOR, "Tell me who wrote Pride and Prejudice."),
    (Role.CUSTOMER, "Who created this application?"),
]

for role, question in tests:
    print("\n" + "=" * 50)
    print(f"Role: {role.value}")
    print(f"Question: {question}")

    try:
        provider.authorize(role, question)
    except PermissionError as error:
        print(f"BLOCKED: {error}")
    else:
        print("ALLOWED")