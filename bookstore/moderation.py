"""Default review-moderation policy shared by new and migrated stores."""

TABOO_POLICY_VERSION = 2
BASE_TABOO_TERMS = frozenset({"awful", "bad", "dumb", "ugly", "worst"})
ADDED_TABOO_TERMS_V2 = frozenset({
    "hate", "horrible", "idiot", "nasty", "stupid", "terrible", "trash",
})
DEFAULT_TABOO_TERMS = BASE_TABOO_TERMS | ADDED_TABOO_TERMS_V2
