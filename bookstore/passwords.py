"""Local username and password enrollment using salted PBKDF2 hashes."""

from hashlib import pbkdf2_hmac
import hmac
import re
from secrets import token_bytes

from .models import Account, Role
from .storage import Store

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 200_000


def normalize_username(username: str) -> str:
    account_id = username.strip().casefold()
    if not re.fullmatch(r"[a-z0-9_]{3,24}", account_id):
        raise ValueError("Use 3 to 24 letters, digits, or underscores for the username.")
    return account_id


def hash_password(password: str) -> str:
    if not 8 <= len(password) <= 128:
        raise ValueError("Use a password between 8 and 128 characters.")
    salt = token_bytes(16)
    digest = pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return f"{ALGORITHM}${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations, salt, expected = encoded.split("$", 3)
        if algorithm != ALGORITHM:
            return False
        actual = pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iterations)
        )
        return hmac.compare_digest(actual.hex(), expected)
    except (TypeError, ValueError):
        return False


def register_password_account(store: Store, username: str, password: str) -> Account:
    account_id = normalize_username(username)
    if account_id in store.accounts:
        raise ValueError("That username already exists.")
    account = Account(account_id, Role.CUSTOMER, password_hash=hash_password(password))
    with store.change_activity():
        store.accounts[account_id] = account
    return account


def set_account_password(store: Store, username: str, password: str) -> Account:
    account_id = username.strip().casefold()
    account = store.accounts.get(account_id)
    if account is None or account.role is Role.VISITOR:
        raise ValueError("That account does not exist.")
    password_hash = hash_password(password)
    with store.change_activity():
        account.password_hash = password_hash
    return account
