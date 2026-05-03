import logging

from django.conf import settings

from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response

from .authentication import VersionPublisherApiKeyAuthentication
from .models import Version, VersionPublisher, VersionUserNotified
from .serializers import PublisherVersionSerializer, UserVersionSerializer


logger = logging.getLogger(__name__)


try:
    from drf_spectacular.utils import extend_schema, extend_schema_view
except ImportError:
    def extend_schema(*args, **kwargs):
        return lambda f: f

    def extend_schema_view(*args, **kwargs):
        return lambda c: c


class IsVersionPublisher(BasePermission):
    """Permission class that requires the request to carry a VersionPublisher
    API key (set on `request.auth` by `VersionPublisherApiKeyAuthentication`).
    """

    message = "Valid VersionPublisher API key required."

    def has_permission(self, request, view):
        return isinstance(getattr(request, "auth", None), VersionPublisher)


@extend_schema_view(
    list=extend_schema(tags=["i3version-user"]),
    retrieve=extend_schema(tags=["i3version-user"]),
    mark_as_read=extend_schema(tags=["i3version-user"]),
    mark_all_as_read=extend_schema(tags=["i3version-user"]),
)
class UserVersionViewSet(viewsets.ReadOnlyModelViewSet):
    """End-user notification feed: lists versions the authenticated user has a
    `VersionUserNotified` row for, optionally narrowed by `settings.TIER`.
    """
    queryset = Version.objects.all()
    serializer_class = UserVersionSerializer
    filterset_fields = {"user_notifications__is_read": ["exact"]}
    ordering = "-created_at"

    def get_queryset(self):
        queryset = self.queryset
        tier = getattr(settings, "TIER", None)
        if tier is not None:
            queryset = queryset.filter(tier=tier)
        user = self.request.user
        if user.is_authenticated:
            return queryset.filter(user_notifications__user=user).distinct()
        return queryset.none()

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def mark_as_read(self, request, pk):
        VersionUserNotified.objects.filter(
            user=request.user, version=self.get_object()
        ).update(is_read=True)
        return Response({"detail": "Version marked as read."}, status=200)

    @action(detail=False, methods=["post"], permission_classes=[IsAuthenticated])
    def mark_all_as_read(self, request):
        VersionUserNotified.objects.filter(user=request.user).update(is_read=True)
        return Response({"detail": "All versions marked as read."}, status=200)


@extend_schema_view(
    list=extend_schema(tags=["i3version-publisher"]),
    retrieve=extend_schema(tags=["i3version-publisher"]),
    create=extend_schema(tags=["i3version-publisher"]),
)
class PublisherVersionViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Machine-to-machine endpoint for CI / external systems to publish new
    release rows and read existing ones via an API key.

    Auth: ``Authorization: Bearer i3v_pk_<random>`` — see the README for how
    to provision keys.
    """
    queryset = Version.objects.all().order_by("-created_at")
    serializer_class = PublisherVersionSerializer
    authentication_classes = [VersionPublisherApiKeyAuthentication]
    permission_classes = [IsVersionPublisher]
