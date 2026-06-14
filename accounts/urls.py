"""
Auth URL routes — mounted at /api/auth/ by config/urls.py.

Endpoints:
    POST /api/auth/register/  → RegisterView      (AllowAny)
    POST /api/auth/login/     → TokenObtainPair    (AllowAny, returns access+refresh)
    POST /api/auth/refresh/   → TokenRefresh       (AllowAny, returns new access)
    POST /api/auth/logout/    → LogoutView         (IsAuthenticated, blacklists refresh)
"""

from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import LogoutView, RegisterView

urlpatterns = [
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("login/", TokenObtainPairView.as_view(), name="auth-login"),
    path("refresh/", TokenRefreshView.as_view(), name="auth-refresh"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
]
