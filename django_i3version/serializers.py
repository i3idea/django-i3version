from rest_framework import serializers

from .models import Version, VersionUserNotified


class UserVersionSerializer(serializers.ModelSerializer):
    """Read-only view of a Version for the end-user notification feed.

    `is_read` is computed against the request user's `VersionUserNotified` row.
    """

    is_read = serializers.SerializerMethodField()

    def get_is_read(self, obj) -> bool:
        user = self.context["request"].user
        if user.is_authenticated:
            return VersionUserNotified.objects.filter(
                user=user, version=obj, is_read=True
            ).exists()
        return False

    class Meta:
        model = Version
        fields = [
            "id",
            "created_at",
            "updated_at",
            "name",
            "numeric_version",
            "str_version",
            "uuid_version",
            "tier",
            "short_description",
            "description",
            "markdown",
            "is_read",
            "microservice_commits",
        ]
        read_only_fields = fields


class PublisherVersionSerializer(serializers.ModelSerializer):
    """Writable serializer used by API-key publishers to create/list versions.

    `user_group_filter` and `user_group_exclude` are passed verbatim as
    ORM `**kwargs` to `User.objects.filter()/exclude()` inside `Version.save()`.
    Treat the API key as trusted and never expose this endpoint to end users.
    """

    class Meta:
        model = Version
        fields = [
            "id",
            "created_at",
            "updated_at",
            "name",
            "numeric_version",
            "str_version",
            "uuid_version",
            "tier",
            "short_description",
            "description",
            "markdown",
            "microservice_commits",
            "user_group_filter",
            "user_group_exclude",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "uuid_version"]
