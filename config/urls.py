"""
URL configuration for config project.

All API endpoints live under /api/ to cleanly separate them from
the admin site. Each app registers its own urls.py; this file
just mounts them at the right prefixes.
"""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/groups/", include("groups.urls")),
]
