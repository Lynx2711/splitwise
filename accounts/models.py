import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Custom User model with a UUID primary key (decision #8).

    Subclasses AbstractUser so we keep Django's built-in username,
    email, password hashing, and permission system. The only change
    is swapping the auto-incrementing integer PK for a UUID — this
    must be done before the first migration because AUTH_USER_MODEL
    cannot be changed after tables exist without a database reset.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    class Meta:
        db_table = "users"  # explicit table name for clarity in raw SQL

    def __str__(self):
        return self.username
