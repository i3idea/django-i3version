from django.contrib import admin, messages
from django.utils.html import format_html

from .models import (
    Version,
    VersionAttachment,
    VersionPublisher,
    VersionUserNotified,
)


class AttachmentsInline(admin.TabularInline):
    model = VersionAttachment


@admin.register(Version)
class VersionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "numeric_version",
        "str_version",
        "uuid_version",
        "tier",
        "description",
        "microservice_commits",
    )
    search_fields = [
        "name",
        "numeric_version",
        "str_version",
        "uuid_version",
        "tier",
    ]
    list_filter = ["tier"]
    list_display_links = (
        "id",
        "name",
        "numeric_version",
        "str_version",
        "uuid_version",
    )
    inlines = [AttachmentsInline]


@admin.register(VersionPublisher)
class VersionPublisherAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "is_active", "last_used_at", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name",)
    readonly_fields = ("api_key_hash", "last_used_at", "created_at", "updated_at")
    actions = ["regenerate_key"]

    @admin.action(description="(Re)generate API key — shown ONCE")
    def regenerate_key(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(
                request,
                "Select exactly one publisher to regenerate its key.",
                level=messages.ERROR,
            )
            return
        publisher = queryset.first()
        raw, hashed = VersionPublisher.generate_key()
        publisher.api_key_hash = hashed
        publisher.save(update_fields=["api_key_hash", "updated_at"])
        self.message_user(
            request,
            format_html(
                "New API key for <b>{}</b> (copy now — it is not stored): "
                "<code>{}</code>",
                publisher.name,
                raw,
            ),
            level=messages.SUCCESS,
        )


admin.site.register(VersionUserNotified)
admin.site.register(VersionAttachment)
