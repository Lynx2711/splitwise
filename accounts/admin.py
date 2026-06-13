from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    """
    Register our custom User with Django admin using the built-in
    UserAdmin (which provides the password hashing form, permissions
    UI, etc.). The only addition is displaying the UUID id in the
    list view for easy copy-paste during development.
    """

    list_display = ("username", "email", "first_name", "last_name", "is_staff")
    readonly_fields = ("id",)
