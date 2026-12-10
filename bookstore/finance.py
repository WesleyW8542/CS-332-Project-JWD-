"""Finance report for the super-user (spec item 3).

Pure functions over the in-memory Store so they can be unit tested and
called from the chat layer without any UI or Ollama dependency.
"""

import re
from dataclasses import dataclass

from .models import Account, Role
from .storage import Store

# Deliberately narrow: public policy questions such as "what is the fine for
# overspending" or "how do I add money" must not be treated as finance reports.
FINANCE_QUERY = re.compile(
    r"\b(?:financ(?:e|es|ial)|revenue|profits?|earnings|"
    r"(?:total|store|net|gross) (?:sales|income|revenue)|"
    r"sales (?:figures|report|numbers|total)|fines collected|balances held)\b"
)


@dataclass(frozen=True)
class FinanceReport:
    revenue_cents: int
    fines_cents: int
    purchase_count: int
    top_sellers: tuple[tuple[str, int], ...]
    customer_count: int
    vip_count: int
    suspended_ids: tuple[str, ...]
    customer_balance_cents: int

    @property
    def total_income_cents(self) -> int:
        return self.revenue_cents + self.fines_cents


def money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    return f"{sign}${abs(cents) // 100}.{abs(cents) % 100:02d}"


def is_finance_question(question: str) -> bool:
    return FINANCE_QUERY.search(question.casefold().replace("\u2019", "'")) is not None


def build_report(store: Store, actor: Account, top_n: int = 3) -> FinanceReport:
    if actor.role is not Role.ADMIN or actor.suspended:
        raise PermissionError("Only an active super-user can view the finance report.")

    sold: dict[str, int] = {}
    for purchase in store.purchases:
        sold[purchase.book_id] = sold.get(purchase.book_id, 0) + 1
    ranked = sorted(sold.items(), key=lambda item: (-item[1], item[0]))[:top_n]
    top_sellers = tuple(
        (store.books[book_id].title if book_id in store.books else book_id, count)
        for book_id, count in ranked
    )

    customers = [
        account for account in store.accounts.values()
        if account.role in (Role.CUSTOMER, Role.VIP)
    ]
    return FinanceReport(
        revenue_cents=sum(p.price_cents for p in store.purchases),
        fines_cents=sum(p.fine_cents for p in store.purchases),
        purchase_count=len(store.purchases),
        top_sellers=top_sellers,
        customer_count=len(customers),
        vip_count=sum(1 for account in customers if account.role is Role.VIP),
        suspended_ids=tuple(sorted(a.id for a in customers if a.suspended)),
        customer_balance_cents=sum(a.balance_cents for a in customers),
    )


def format_report(report: FinanceReport) -> str:
    lines = [
        "Finance report",
        f"Book revenue: {money(report.revenue_cents)}",
        f"Fines collected: {money(report.fines_cents)}",
        f"Total income: {money(report.total_income_cents)}",
        f"Purchases: {report.purchase_count}",
        f"Customers: {report.customer_count} ({report.vip_count} VIP)",
        f"Customer balances held: {money(report.customer_balance_cents)}",
        "Suspended accounts: " + (", ".join(report.suspended_ids) or "none"),
    ]
    if report.top_sellers:
        lines.append("Top sellers: " + "; ".join(
            f"{title} ({count})" for title, count in report.top_sellers
        ))
    else:
        lines.append("Top sellers: no purchases yet")
    return "\n".join(lines)
