from django.contrib.auth import get_user_model
from rest_framework import serializers

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    """
    Accepts username, email, and password for new user registration.

    password is write_only — it appears in the request body but is never
    included in any response. create() uses create_user() (not create())
    so the password is hashed via Django's PBKDF2 hasher before storage.
    If you used create(), the raw password string would be saved and
    login would silently fail because check_password() would compare a
    hash against a plaintext string.
    """

    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ("id", "username", "email", "password")
        read_only_fields = ("id",)

    def create(self, validated_data):
        return User.objects.create_user(
            username=validated_data["username"],
            email=validated_data.get("email", ""),
            password=validated_data["password"],
        )


class UserSerializer(serializers.ModelSerializer):
    """
    Read-only representation of a User. Used in responses where we need
    to show who a user is (e.g. group members, expense payer) without
    ever exposing the password hash.
    """

    class Meta:
        model = User
        fields = ("id", "username", "email")
        read_only_fields = fields
