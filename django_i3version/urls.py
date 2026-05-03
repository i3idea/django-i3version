from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import PublisherVersionViewSet, UserVersionViewSet

user_router = DefaultRouter()
user_router.register(r"", UserVersionViewSet, basename="user-version-viewset")

publisher_router = DefaultRouter()
publisher_router.register(
    r"", PublisherVersionViewSet, basename="publisher-version-viewset"
)


urlpatterns = [
    path(r"publisher/", include(publisher_router.urls)),
    path(r"", include(user_router.urls)),
]
