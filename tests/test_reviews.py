import unittest

from bookstore.models import Account, Book, Review, Role
from bookstore.reviews import Reviews
from tests.helpers import admin, make_store


def setup(role=Role.CUSTOMER, taboo=("bad", "ugly", "awful", "worst", "dumb")):
    customer = Account("cust", role, balance_cents=1000)
    store = make_store(accounts=[customer])
    store.taboo_terms = set(taboo)
    return store, Reviews(store), customer


BLOCKED = "bad ugly awful worst"


class SubmitTests(unittest.TestCase):
    def test_taboo_words_are_replaced_with_star(self):
        _, reviews, _ = setup()
        review = reviews.submit("cust", "B001", 4, "A Bad but good read")
        self.assertEqual(review.comment, "A *** but good read")

    def test_matching_ignores_case(self):
        _, reviews, _ = setup()
        self.assertEqual(reviews.submit("cust", "B001", 3, "UGLY cover").comment, "**** cover")

    def test_exactly_three_taboo_words_is_allowed(self):
        store, reviews, _ = setup()
        review = reviews.submit("cust", "B001", 2, "bad ugly awful")
        self.assertEqual(review.comment, "*** **** *****")
        self.assertEqual(len(store.reviews), 1)

    def test_more_than_three_taboo_words_is_blocked_with_warning(self):
        store, reviews, _ = setup()
        with self.assertRaises(ValueError):
            reviews.submit("cust", "B001", 1, BLOCKED)
        self.assertEqual(store.reviews, [])
        self.assertEqual(store.warnings["cust"], 1)

    def test_third_warning_suspends_registered_customer(self):
        _, reviews, customer = setup()
        for _ in range(2):
            with self.assertRaises(ValueError):
                reviews.submit("cust", "B001", 1, BLOCKED)
        self.assertFalse(customer.suspended)
        with self.assertRaises(ValueError):
            reviews.submit("cust", "B001", 1, BLOCKED)
        self.assertTrue(customer.suspended)

    def test_third_warning_demotes_vip_but_does_not_suspend(self):
        _, reviews, customer = setup(role=Role.VIP)
        for _ in range(3):
            with self.assertRaises(ValueError):
                reviews.submit("cust", "B001", 1, BLOCKED)
        self.assertIs(customer.role, Role.CUSTOMER)
        self.assertFalse(customer.suspended)

    def test_suspended_account_cannot_review(self):
        _, reviews, customer = setup()
        customer.suspended = True
        with self.assertRaises(PermissionError):
            reviews.submit("cust", "B001", 5, "nice")

    def test_stars_must_be_one_to_five(self):
        _, reviews, _ = setup()
        for stars in (0, 6, 3.5, True):
            with self.assertRaises(ValueError):
                reviews.submit("cust", "B001", stars, "ok")

    def test_unknown_book_is_rejected(self):
        _, reviews, _ = setup()
        with self.assertRaises(ValueError):
            reviews.submit("cust", "NOPE", 5, "ok")

    def test_purchaser_review_is_verified(self):
        store, reviews, _ = setup()
        store.accounts["buyer"] = Account("buyer", Role.CUSTOMER)
        store.purchase_counts[("buyer", "B001")] = 1
        self.assertFalse(reviews.submit("cust", "B001", 5, "ok").verified_purchase)
        self.assertTrue(reviews.submit("buyer", "B001", 5, "ok").verified_purchase)


class ReviewerTests(unittest.TestCase):
    def test_visitors_unknown_ids_and_admins_cannot_review(self):
        store, reviews, _ = setup()
        store.accounts["root"] = admin()
        for reviewer in ("@visitor", "nobody", "", "root"):
            with self.assertRaises(PermissionError):
                reviews.submit(reviewer, "B001", 5, "Great")
        self.assertEqual(store.reviews, [])

    def test_registered_customer_and_vip_can_review(self):
        store, reviews, _ = setup()
        store.accounts["vip"] = Account("vip", Role.VIP)
        reviews.submit("cust", "B001", 5, "Great")
        reviews.submit("vip", "B001", 4, "Good")
        self.assertEqual(len(store.reviews), 2)

    def test_one_review_per_customer_and_book(self):
        store, reviews, _ = setup()
        store.books["B002"] = Book("B002", "Other Book", "B. Author", "Fiction", 1901, 500)
        reviews.submit("cust", "B001", 5, "Great")
        with self.assertRaises(ValueError):
            reviews.submit("cust", "B001", 1, "Changed my mind")
        reviews.submit("cust", "B002", 4, "Good")
        self.assertEqual(len(store.reviews), 2)

    def test_has_reviewed_tracks_each_customer_and_book(self):
        store, reviews, _ = setup()
        store.books["B002"] = Book("B002", "Other Book", "B. Author", "Fiction", 1901, 500)
        self.assertFalse(reviews.has_reviewed("cust", "B001"))
        reviews.submit("cust", "B001", 5, "Great")
        self.assertTrue(reviews.has_reviewed("cust", "B001"))
        self.assertFalse(reviews.has_reviewed("cust", "B002"))
        self.assertFalse(reviews.has_reviewed("someone-else", "B001"))

    def test_blocked_review_does_not_count_as_the_one_review(self):
        store, reviews, _ = setup()
        with self.assertRaises(ValueError):
            reviews.submit("cust", "B001", 1, BLOCKED)
        reviews.submit("cust", "B001", 4, "Fine after all")
        self.assertEqual(len(store.reviews), 1)


def add(store, stars, count, verified=False):
    for i in range(count):
        store.reviews.append(Review("B001", f"r{stars}{verified}{i}", stars, "x", verified))


class OrderStatusTests(unittest.TestCase):
    def test_three_ratings_are_not_enough(self):
        store, reviews, _ = setup()
        add(store, 1, 3)
        self.assertEqual(reviews.order_status("B001"), "standard")

    def test_four_low_ratings_go_on_no_order_list(self):
        store, reviews, _ = setup()
        add(store, 1, 4)
        self.assertEqual(reviews.order_status("B001"), "no-order")

    def test_four_high_ratings_go_on_to_order_list(self):
        store, reviews, _ = setup()
        add(store, 5, 4)
        self.assertEqual(reviews.order_status("B001"), "to-order")

    def test_average_of_exactly_two_or_four_is_standard(self):
        store, reviews, _ = setup()
        add(store, 2, 4)
        self.assertEqual(reviews.order_status("B001"), "standard")
        store.reviews.clear()
        add(store, 4, 4)
        self.assertEqual(reviews.order_status("B001"), "standard")

    def test_purchaser_ratings_count_double(self):
        store, reviews, _ = setup()
        add(store, 1, 3, verified=True)
        add(store, 5, 1)
        # Unweighted average is 2.0 (standard); weighted average is about 1.57.
        self.assertEqual(reviews.order_status("B001"), "no-order")


class TabooListTests(unittest.TestCase):
    def test_admin_adds_and_removes_terms(self):
        store, reviews, _ = setup(taboo=())
        reviews.update_taboo_term(admin(), " Rude ")
        self.assertIn("rude", store.taboo_terms)
        reviews.update_taboo_term(admin(), "rude", remove=True)
        self.assertNotIn("rude", store.taboo_terms)

    def test_non_admin_cannot_change_list(self):
        _, reviews, customer = setup()
        with self.assertRaises(PermissionError):
            reviews.update_taboo_term(customer, "rude")

    def test_term_must_be_one_word(self):
        _, reviews, _ = setup()
        with self.assertRaises(ValueError):
            reviews.update_taboo_term(admin(), "two words")


if __name__ == "__main__":
    unittest.main()
