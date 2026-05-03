from django.contrib import admin

from .models import Version, VersionUserNotified, VersionAttachment

# Register your models here.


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
        # "markdown",
        "microservice_commits",
    )
    search_fields = [
        "name",
        "numeric_version",
        "str_version",
        "uuid_version",
        "tier",
    ]
    filter_fields = ["tier"]
    list_display_links = (
        "id",
        "name",
        "numeric_version",
        "str_version",
        "uuid_version",
    )

    inlines = [
        AttachmentsInline,
    ]


admin.site.register(VersionUserNotified)
admin.site.register(VersionAttachment)
