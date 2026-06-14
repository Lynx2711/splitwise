from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .serializers import RegisterSerializer


class RegisterView(APIView):
    """
    POST /api/auth/register/
    Creates a new user account. Returns 201 with user data (no token —
    the client should follow up with a login request to get tokens).

    permission_classes = [AllowAny] because you can't have a JWT token
    before you have an account. Every other endpoint defaults to
    IsAuthenticated via settings.py.
    """

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class LogoutView(APIView):
    """
    POST /api/auth/logout/
    Expects {"refresh": "<refresh_token>"} in the request body.
    Blacklists the refresh token so it can't be used to mint new
    access tokens.

    Note: the access token itself remains valid until it expires
    (ACCESS_TOKEN_LIFETIME = 30 min in settings). This is the inherent
    tradeoff of stateless JWT — the server doesn't check a revocation
    list on every request. For this project the 30-minute window is
    acceptable; if it weren't, you'd shorten ACCESS_TOKEN_LIFETIME
    or switch to a database-backed token scheme.
    """

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if not refresh_token:
            return Response(
                {"detail": "Refresh token is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except Exception:
            return Response(
                {"detail": "Invalid or already blacklisted token."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_205_RESET_CONTENT)
