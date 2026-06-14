from django.contrib import admin

from .models import Currency, Expense, ExpenseSplit, Settlement


@admin.register(Currency)
class CurrencyAdmin(admin.ModelAdmin):
    list_display = ("code", "symbol", "name")


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "group",
        "paid_by",
        "total_inr_paise",
        "currency",
        "split_type",
        "expense_date",
        "is_deleted",
    )
    list_filter = ("group", "split_type", "currency", "is_deleted")
    readonly_fields = ("id", "created_at")


@admin.register(ExpenseSplit)
class ExpenseSplitAdmin(admin.ModelAdmin):
    list_display = ("expense", "user", "amount_paise", "percentage", "shares")
    list_filter = ("expense__group",)
    readonly_fields = ("id",)


@admin.register(Settlement)
class SettlementAdmin(admin.ModelAdmin):
    list_display = (
        "paid_by",
        "paid_to",
        "amount_paise",
        "group",
        "settlement_date",
    )
    list_filter = ("group",)
    readonly_fields = ("id", "created_at")
