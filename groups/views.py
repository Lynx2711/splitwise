from datetime import date

from django.contrib.auth import get_user_model
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Group, GroupMembership
from .serializers import GroupMembershipSerializer, GroupSerializer

User = get_user_model()


class GroupViewSet(viewsets.ModelViewSet):
    """
    CRUD for groups, scoped to groups the requesting user is an
    active member of.

    GET    /api/groups/              → list groups (only those user is active in)
    POST   /api/groups/              → create group (auto-adds creator as member)
    GET    /api/groups/{id}/         → retrieve group detail with memberships
    PUT    /api/groups/{id}/         → update group
    DELETE /api/groups/{id}/         → delete group

    POST   /api/groups/{id}/add_member/    → add a user to the group
    POST   /api/groups/{id}/remove_member/ → set left_at on active membership
    """

    serializer_class = GroupSerializer

    def get_queryset(self):
        """
        Only return groups where the requesting user has an active
        membership (left_at is NULL). This means:
        - You can't see groups you've never joined.
        - You can't see groups you've left.
        - The admin can still see everything via /admin/.
        """
        return Group.objects.filter(
            memberships__user=self.request.user,
            memberships__left_at__isnull=True,
        ).distinct()

    def perform_create(self, serializer):
        """
        On group creation:
        1. Set created_by to the requesting user (not from client data).
        2. Auto-create a GroupMembership for the creator with joined_at=today.

        Without step 2, the creator wouldn't be able to see their own group
        (because get_queryset filters by active membership).
        """
        group = serializer.save(created_by=self.request.user)
        GroupMembership.objects.create(
            group=group,
            user=self.request.user,
            joined_at=date.today(),
        )

    @action(detail=True, methods=["post"], url_path="add_member")
    def add_member(self, request, pk=None):
        """
        POST /api/groups/{id}/add_member/
        Body: {"user_id": "<uuid>"}

        Creates a new GroupMembership with joined_at=today.
        Does NOT check for prior memberships — a user who left and
        rejoins gets a new row (decision #3: temporal membership).
        """
        group = self.get_object()
        user_id = request.data.get("user_id")

        if not user_id:
            return Response(
                {"detail": "user_id is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return Response(
                {"detail": "User not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Check if user already has an active membership in this group
        if GroupMembership.objects.filter(
            group=group, user=user, left_at__isnull=True
        ).exists():
            return Response(
                {"detail": "User is already an active member of this group."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        membership = GroupMembership.objects.create(
            group=group,
            user=user,
            joined_at=date.today(),
        )
        serializer = GroupMembershipSerializer(membership)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="remove_member")
    def remove_member(self, request, pk=None):
        """
        POST /api/groups/{id}/remove_member/
        Body: {"user_id": "<uuid>"}

        Sets left_at=today on the user's active membership.
        Does NOT delete the row — per decision #3, membership changes
        are non-destructive so we keep a full audit trail. The
        membership row stays with joined_at and left_at timestamps
        recording exactly when the person was a member.
        """
        group = self.get_object()
        user_id = request.data.get("user_id")

        if not user_id:
            return Response(
                {"detail": "user_id is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            membership = GroupMembership.objects.get(
                group=group, user_id=user_id, left_at__isnull=True
            )
        except GroupMembership.DoesNotExist:
            return Response(
                {"detail": "No active membership found for this user in this group."},
                status=status.HTTP_404_NOT_FOUND,
            )

        membership.left_at = date.today()
        membership.save()

        serializer = GroupMembershipSerializer(membership)
        return Response(serializer.data)
