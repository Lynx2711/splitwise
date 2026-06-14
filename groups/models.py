import uuid

from django.conf import settings
from django.db import models


class Group(models.Model):
    """
    A shared expense context — e.g. the flat that Aisha, Rohan, Priya,
    Meera, Dev, and Sam share. Membership is tracked separately via
    GroupMembership (see decision #3 in DECISIONS.md).
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,  # don't cascade-delete a group's history
        related_name="groups_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "groups"

    def __str__(self):
        return self.name


class GroupMembership(models.Model):
    """
    Temporal junction between User and Group (decision #3).

    Each row represents one membership span: joined_at to left_at.
    left_at = None means the user is currently active in the group.

    No unique constraint on (group, user) — a user can leave and rejoin,
    producing multiple rows over time. For example, Meera left at the end
    of March; if she rejoined later, a second row would be created rather
    than nulling out left_at on the first.

    This design lets us answer "was this user a member on this date?" by
    checking: joined_at <= date AND (left_at IS NULL OR left_at >= date).
    That query is what powers the MEMBERSHIP_VIOLATION anomaly check
    during CSV import (anomaly #15 in SCOPE.md).
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="group_memberships",
    )
    joined_at = models.DateField()
    left_at = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "group_memberships"

    @property
    def is_active(self):
        """True if the user has not left this group (left_at is None)."""
        return self.left_at is None

    def __str__(self):
        status = "active" if self.is_active else f"left {self.left_at}"
        return f"{self.user} in {self.group} ({status})"
