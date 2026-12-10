import unittest

from bookstore.integrations import Authentication, PasswordAuthentication
from bookstore.models import Account, Role
from bookstore.passwords import hash_password, register_password_account, verify_password
from tests.helpers import make_store


class ClassifierStub:
    def __init__(self, matches=True):
        self.matches = matches
        self.checked = []

    def identify(self, modality, sample):
        raise AssertionError("Username-based sign-in should not identify across every account.")

    def verify(self, account_id, modality, sample):
        self.checked.append((account_id, modality, sample))
        return self.matches


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.customer = Account("steve_test", Role.CUSTOMER)
        self.admin = Account("steve_admin", Role.ADMIN)
        self.store = make_store(accounts=[self.customer, self.admin])

    def test_username_selects_one_account_before_voice_verification(self):
        classifier = ClassifierStub()
        account = Authentication(self.store, classifier).sign_in_as(
            "  STEVE_ADMIN  ", "voice", b"sample"
        )
        self.assertIs(account, self.admin)
        self.assertEqual(classifier.checked, [("steve_admin", "voice", b"sample")])

    def test_wrong_voice_is_rejected(self):
        with self.assertRaises(PermissionError):
            Authentication(self.store, ClassifierStub(False)).sign_in_as(
                "steve_admin", "voice", b"sample"
            )

    def test_suspended_account_is_rejected_before_voice_verification(self):
        self.customer.suspended = True
        classifier = ClassifierStub()
        with self.assertRaises(PermissionError):
            Authentication(self.store, classifier).sign_in_as(
                "steve_test", "voice", b"sample"
            )
        self.assertEqual(classifier.checked, [])


class PasswordAuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.store = make_store()
        self.account = register_password_account(self.store, "Reader_1", "correct horse")

    def test_password_is_hashed_and_correct_password_signs_in(self):
        self.assertNotIn("correct horse", self.account.password_hash)
        self.assertIs(
            PasswordAuthentication(self.store).sign_in(" READER_1 ", "correct horse"),
            self.account,
        )

    def test_wrong_password_and_suspended_account_are_rejected(self):
        with self.assertRaises(PermissionError):
            PasswordAuthentication(self.store).sign_in("reader_1", "wrong password")
        self.account.suspended = True
        with self.assertRaises(PermissionError):
            PasswordAuthentication(self.store).sign_in("reader_1", "correct horse")

    def test_hashes_use_random_salts(self):
        first = hash_password("abcdefgh")
        second = hash_password("abcdefgh")
        self.assertNotEqual(first, second)
        self.assertTrue(verify_password("abcdefgh", first))
        self.assertFalse(verify_password("abcdefgi", first))

    def test_short_password_is_rejected(self):
        with self.assertRaises(ValueError):
            hash_password("short")

    def test_unknown_username_is_rejected(self):
        classifier = ClassifierStub()
        with self.assertRaises(PermissionError):
            Authentication(self.store, classifier).sign_in_as(
                "missing", "voice", b"sample"
            )
        self.assertEqual(classifier.checked, [])


if __name__ == "__main__":
    unittest.main()
