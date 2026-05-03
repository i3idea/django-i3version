# from django.shortcuts import render
import logging

from django_i3version.models import Version
from django_i3version.models import VersionUserNotified

from django.conf import settings

# Create your views here.
from rest_framework import viewsets
from rest_framework import serializers
# from rest_framework import mixins
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from rest_framework.response import Response


logger = logging.getLogger(__name__)

# class VersionViewSet(viewsets.ReadOnlyModelViewSet):
#     """
#     A simple ViewSet for viewing and editing versions.
#     """
#     queryset = Version.objects.all()
#     # serializer_class = VersionSerializer

#     def get_queryset(self):
#         """
#         Optionally restricts the returned versions to a given tier,
#         by filtering against a `tier` query parameter in the URL.
#         """
#         queryset = self.queryset
#         tier = getattr(settings, 'TIER', None)
#         if tier is not None:
#             queryset = queryset.filter(tier=tier)
#         return queryset


class UserVersionSerializer(serializers.ModelSerializer):

    def get_is_read(self, obj):
        """
        Returns whether the version is read by the user.
        """
        user = self.context['request'].user
        if user.is_authenticated:
            return VersionUserNotified.objects.filter(user=user, version=obj, is_read=True).exists()
        return False

    # def get_is_notified(self, obj):
    #     """
    #     Returns whether the user has been notified about the version.
    #     """
    #     user = self.context['request'].user
    #     if user.is_authenticated:
    #         return VersionUserNotified.objects.filter(user=user, version=obj, is_notified=True).exists()
    #     return False

    # source='user_notifications__is_read', read_only=True)
    is_read = serializers.SerializerMethodField(
        method_name='get_is_read',
    )

    # is_notified = serializers.SerializerMethodField(
    #     method_name='get_is_notified',
    # )
    # is_notified = serializers.BooleanField(source='user_notifications__is_notified', read_only=True)

    class Meta:
        model = Version
        fields = [
            'id',
            'created_at',
            'updated_at',
            'name',
            'numeric_version',
            'str_version',
            'uuid_version',
            'tier',
            'short_description',
            'description',
            'markdown',
            'is_read',
            # 'is_notified',
            'microservice_commits',
        ]
        read_only_fields = [
            'id',
            'created_at',
            'updated_at',
            'name',
            'numeric_version',
            'str_version',
            'uuid_version',
            'tier',
            'short_description',
            'description',
            'markdown',
            'microservice_commits',
        ]


class UserVersionViewSet(viewsets.ReadOnlyModelViewSet):

    """
    A simple ViewSet for viewing and editing user versions.
    """
    # queryset = UserVersion.objects.filter(tier=settings.TIER)
    queryset = Version.objects.all()
    serializer_class = UserVersionSerializer

    filterset_fields = {
        'user_notifications__is_read': ['exact'],
    }

    ordering = "-created_at"

    def get_queryset(self):
        """
        Optionally restricts the returned versions to a given tier,
        by filtering against a `tier` query parameter in the URL.
        """
        queryset = self.queryset
        tier = getattr(settings, 'TIER', None)
        if tier is not None:
            queryset = queryset.filter(tier=tier)
        user = self.request.user
        if user.is_authenticated:
            queryset = queryset.filter(user_notifications__user=user).distinct()
        else:
            queryset = queryset.none()
        return queryset

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def mark_as_read(self, request, pk):
        """
        Marks all versions as read for the authenticated user.
        """
        user = request.user
        if not user.is_authenticated:
            return Response({"detail": "Authentication credentials were not provided."}, status=401)

        VersionUserNotified.objects.filter(user=user, version=self.get_object()).update(is_read=True)
        return Response({"detail": "Version marked as read."}, status=200)

    @action(detail=False, methods=["post"], permission_classes=[IsAuthenticated])
    def mark_all_as_read(self, request):
        """
        Marks all versions as read for the authenticated user.
        """
        user = request.user
        if not user.is_authenticated:
            return Response({"detail": "Authentication credentials were not provided."}, status=401)

        VersionUserNotified.objects.filter(user=user).update(is_read=True)
        return Response({"detail": "All versions marked as read."}, status=200)
