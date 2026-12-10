from datetime import datetime, timezone
import unittest

from bookstore import local_date
from bookstore.accounts import Accounts
from bookstore.models import Account, Book, PurchaseRecord, Role
from tests.helpers import make_store


class LocalDateTests(unittest.TestCase):
    def test_late_evening_purchase_keeps_its_local_date(self):
        # 10:30 PM local time can already be the next day in UTC.
        local = datetime(2026, 12, 9, 22, 30).astimezone()
        stored = local.astimezone(timezone.utc).isoformat()
        self.assertEqual(local_date(stored), "2026-12-09")

    def test_early_morning_purchase_keeps_its_local_date(self):
        local = datetime(2026, 12, 9, 0, 30).astimezone()
        stored = local.astimezone(timezone.utc).isoformat()
        self.assertEqual(local_date(stored), "2026-12-09")

    def test_unparseable_text_falls_back_to_the_first_ten_characters(self):
        self.assertEqual(local_date("2026-12-09 not a timestamp"), "2026-12-09")

    def test_checkout_records_a_timestamp_that_round_trips_to_today(self):
        store = make_store(accounts=[Account("c", Role.CUSTOMER, balance_cents=5000)])
        Accounts(store).checkout("c", "B001")
        self.assertEqual(local_date(store.purchases[0].purchased_at),
                         datetime.now().astimezone().strftime("%Y-%m-%d"))


if __name__ == "__main__":
    unittest.main()
