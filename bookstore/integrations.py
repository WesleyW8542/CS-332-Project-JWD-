from typing import Protocol

from .models import Account, ChatAnswer, Role
from .passwords import verify_password
from .storage import Store


class BiometricClassifier(Protocol):
    def identify(self, modality: str, sample: bytes) -> str | None:
        """Return an enrolled account ID if the sample matches."""
        ...

    def verify(self, account_id: str, modality: str, sample: bytes) -> bool:
        """Return whether the sample matches the selected account."""
        ...


class Authentication:
    def __init__(self, store: Store, classifier: BiometricClassifier):
        self.store = store
        self.classifier = classifier

    def sign_in(self, modality: str, sample: bytes) -> Account:
        if modality not in {"face", "voice"} or not sample:
            raise ValueError("Provide a face or voice sample.")
        account_id = self.classifier.identify(modality, sample)
        account = self.store.accounts.get(account_id) if account_id else None
        if account is None or account.suspended or account.role is Role.VISITOR:
            raise PermissionError("Sign-in failed.")
        return account

    def sign_in_as(self, account_id: str, modality: str, sample: bytes) -> Account:
        """Verify a biometric sample against the username the person selected."""
        if modality not in {"face", "voice"} or not sample:
            raise ValueError("Provide a face or voice sample.")
        account = self.store.accounts.get(account_id.strip().casefold())
        if (
            account is None
            or account.suspended
            or account.role is Role.VISITOR
            or not self.classifier.verify(account.id, modality, sample)
        ):
            raise PermissionError("Sign-in failed.")
        return account


class PasswordAuthentication:
    def __init__(self, store: Store):
        self.store = store

    def sign_in(self, account_id: str, password: str) -> Account:
        account = self.store.accounts.get(account_id.strip().casefold())
        if (
            account is None
            or account.suspended
            or account.role is Role.VISITOR
            or not account.password_hash
            or not verify_password(password, account.password_hash)
        ):
            raise PermissionError("Sign-in failed.")
        return account


class ChatProvider(Protocol):
    def authorize(self, role: Role, question: str, account: Account | None = None) -> None:
        """Reject requests for information outside the role's permissions."""
        ...

    def retrieve(self, role: Role, question: str, account: Account | None = None) -> str | None:
        """Return an answer from permitted local material when relevant."""
        ...

    def generate(self, role: Role, question: str) -> str:
        """Answer a general question through an LLM."""
        ...


class Chat:
    def __init__(self, provider: ChatProvider):
        self.provider = provider

    def answer(self, role: Role, question: str, account: Account | None = None) -> ChatAnswer:
        question = question.strip()
        if not question:
            raise ValueError("Enter a question.")
        context = {"account": account} if account is not None else {}
        self.provider.authorize(role, question, **context)
        local_answer = self.provider.retrieve(role, question, **context)
        if local_answer is not None:
            return ChatAnswer(local_answer, "RAG")
        return ChatAnswer(self.provider.generate(role, question), "LLM")
