import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models


class Currency(models.Model):
    """
    Small static lookup table for ISO 4217 currency codes.

    Exception to the project-wide UUID primary key rule (decision #14):
    this table uses the 3-letter currency code as its PK because it's a
    small, stable reference table — not an API resource whose ID needs
    to be opaque. "INR" and "USD" are more readable than UUIDs in foreign
    key references, admin displays, and raw SQL during the live demo.
    """

    code = models.CharField(
        max_length=3,
        primary_key=True,
        help_text="ISO 4217 code, e.g. INR, USD",
    )
    symbol = models.CharField(max_length=5)  # ₹, $, €
    name = models.CharField(max_length=50)   # Indian Rupee, US Dollar

    class Meta:
        db_table = "currencies"
        verbose_name_plural = "currencies"

    def __str__(self):
        return f"{self.code} ({self.symbol})"


class Expense(models.Model):
    """
    Core record of money spent (decision #5, #6).

    Stores both the original currency amount and the computed INR total
    so balance calculations never re-derive currency conversion. The
    split_type determines how ExpenseSplit rows are generated.

    Fields suffixed with _paise store integer counts of the smallest
    currency unit (paise for INR, cents for USD — see decision #15).
    This avoids all floating-point precision issues (decision #1).

    No non-negative constraint on original_amount_paise: negative values
    represent refunds (CSV anomaly #7 — parasailing refund of -30 USD).
    """

    class SplitType(models.TextChoices):
        EQUAL = "equal", "Equal"
        EXACT = "exact", "Exact"
        PERCENTAGE = "percentage", "Percentage"
        SHARES = "shares", "Shares"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    group = models.ForeignKey(
        "groups.Group",
        on_delete=models.CASCADE,
        related_name="expenses",
    )
    title = models.CharField(max_length=255)
    paid_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="expenses_paid",
    )
    # --- currency & conversion (decision #6) ---
    original_amount_paise = models.IntegerField(
        help_text="Amount in the smallest unit of the original currency",
    )
    currency = models.ForeignKey(
        Currency,
        on_delete=models.PROTECT,
        related_name="expenses",
    )
    exchange_rate_to_inr = models.DecimalField(
        max_digits=10,
        decimal_places=6,
        default=Decimal("1.000000"),
        help_text="1 unit of original currency = X INR",
    )
    total_inr_paise = models.IntegerField(
        help_text="Computed at write time: original_amount_paise * exchange_rate_to_inr",
    )
    # --- metadata ---
    expense_date = models.DateField()
    split_type = models.CharField(
        max_length=20,
        choices=SplitType.choices,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="expenses_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    is_deleted = models.BooleanField(default=False)

    class Meta:
        db_table = "expenses"

    def __str__(self):
        return f"{self.title} — ₹{self.total_inr_paise / 100:.2f}"


class ExpenseSplit(models.Model):
    """
    One participant's share of an Expense (decision #5).

    amount_paise is always filled at write time, regardless of split_type:
      - equal:      total / member_count (with remainder to payer, decision #9)
      - exact:      directly from user input
      - percentage: total * pct / 100 (rounded, remainder to payer)
      - shares:     total * user_shares / total_shares (remainder to payer)

    percentage and shares columns are retained alongside amount_paise for
    audit display ("Rohan's 30% of the pizza" vs just "₹450").

    amount_paise >= 0 is enforced at the database level — a split can't
    assign a negative share to a participant.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    expense = models.ForeignKey(
        Expense,
        on_delete=models.CASCADE,
        related_name="splits",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="expense_splits",
    )
    amount_paise = models.IntegerField(
        help_text="This user's computed share in INR paise (always filled)",
    )
    percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Only populated for percentage splits, for audit display",
    )
    shares = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Only populated for shares splits, for audit display",
    )

    class Meta:
        db_table = "expense_splits"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount_paise__gte=0),
                name="split_amount_non_negative",
            ),
        ]

    def __str__(self):
        return f"{self.user} owes ₹{self.amount_paise / 100:.2f} on {self.expense.title}"


class Settlement(models.Model):
    """
    A direct payment from one person to another to reduce a debt (decision #4).

    Separate from Expense because they have fundamentally different shapes:
    an expense has splits across multiple participants; a settlement is a
    single transfer between exactly two people. The CSV conflates them
    (rows 14 and 38 are settlements logged as expenses — anomalies #3, #4).

    amount_paise > 0 is enforced (a settlement of zero is meaningless).
    paid_by != paid_to is enforced (can't settle a debt with yourself).
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    group = models.ForeignKey(
        "groups.Group",
        on_delete=models.CASCADE,
        related_name="settlements",
    )
    paid_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="settlements_paid",
    )
    paid_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="settlements_received",
    )
    amount_paise = models.IntegerField(
        help_text="Settlement amount in INR paise (must be positive)",
    )
    settlement_date = models.DateField()
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "settlements"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount_paise__gt=0),
                name="settlement_amount_positive",
            ),
            models.CheckConstraint(
                condition=~models.Q(paid_by=models.F("paid_to")),
                name="settlement_not_self",
            ),
        ]

    def __str__(self):
        return (
            f"{self.paid_by} → {self.paid_to}: "
            f"₹{self.amount_paise / 100:.2f}"
        )
