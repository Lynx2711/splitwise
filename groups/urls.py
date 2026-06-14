"""
Group URL routes — mounted at /api/groups/ by config/urls.py.

Uses a DRF DefaultRouter which auto-generates:
    GET    /api/groups/                     → list
    POST   /api/groups/                     → create
    GET    /api/groups/{id}/                → retrieve
    PUT    /api/groups/{id}/                → update
    DELETE /api/groups/{id}/                → destroy
    POST   /api/groups/{id}/add_member/     → add_member action
    POST   /api/groups/{id}/remove_member/  → remove_member action
"""

from rest_framework.routers import DefaultRouter

from .views import GroupViewSet

router = DefaultRouter()
router.register(r"", GroupViewSet, basename="group")

urlpatterns = router.urls
