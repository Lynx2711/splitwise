from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Group, GroupMembership

User = get_user_model()


class GroupMembershipSerializer(serializers.ModelSerializer):
    """
    Serializer for GroupMembership — shows who is in the group and when
    they joined/left. The username is included as a read-friendly field
    alongside the user UUID.
    """

    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = GroupMembership
        fields = ("id", "user", "username", "joined_at", "left_at", "is_active")
        read_only_fields = ("id", "is_active")


class GroupSerializer(serializers.ModelSerializer):
    """
    Group serializer with nested memberships (read-only).

    created_by is read-only — it's set server-side to the requesting
    user in perform_create(), not accepted from the client. This
    prevents a user from creating a group "as" someone else.

    memberships are nested and read-only so a single GET /api/groups/{id}/
    returns the group details and its full member list without a second
    request.
    """

    memberships = GroupMembershipSerializer(many=True, read_only=True)
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Group
        fields = (
            "id",
            "name",
            "description",
            "created_by",
            "created_at",
            "memberships",
        )
        read_only_fields = ("id", "created_by", "created_at")
