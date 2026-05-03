import hashlib
import logging
import secrets
import uuid
# from typing import Iterable, Optional

from simple_history.models import HistoricalRecords

from django.conf import settings

from django.db import models
from django.db import transaction

from django.contrib.auth import get_user_model


API_KEY_PREFIX = "i3v_pk_"


# Create your models here.
logger = logging.getLogger(__name__)


class CreatedUpdatedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


def version_markdown_file_upload_to(instance, filename):
    """
    Custom upload_to function for markdown files.
    This function can be customized to change the upload path.
    """
    # Example: return f"versions/markdowns/{instance.human_name}/{filename}"
    return f"media/i3versions/{instance.uuid_version}/markdowns/{filename}"


def version_attachment_file_upload_to(instance, filename):
    """
    Custom upload_to function for version attachments.
    This function can be customized to change the upload path.
    """
    # Example: return f"versions/attachments/{instance.version.human_name}/{filename}"
    return f"media/i3versions/{instance.version.uuid_version}/attachments/{filename}"


class Version(CreatedUpdatedModel):

    LOCAL = "local"
    STAGE = "stage"
    PROD = "prod"

    TIER_CHOICES = (
        (LOCAL, LOCAL),
        (STAGE, STAGE),
        (PROD, PROD),
    )

    name = models.TextField(max_length=32, null=False, blank=True)
    numeric_version = models.CharField(max_length=64, null=False, blank=True)
    str_version = models.CharField(max_length=64, null=False, blank=True)
    uuid_version = models.UUIDField(
        null=False,
        blank=False,
        unique=True,
        default=uuid.uuid4
    )

    tier = models.CharField(
        max_length=16,
        choices=TIER_CHOICES,
        default=LOCAL,
        null=False,
        blank=False,
    )

    short_description = models.TextField(max_length=512, null=False, blank=True)
    description = models.TextField(
        max_length=1024 * 4,
        null=True,
        blank=True,
        help_text="Version description can be html"
    )

    markdown = models.TextField(max_length=1024, null=False, blank=True)

    # markdown_file = models.FileField(
    #     upload_to=version_markdown_file_upload_to,
    #     null=False,
    #     blank=False,
    # )

    microservice_commits = models.JSONField(
        null=False,
        blank=True,
        default=dict,
    )

    user_group_filter = models.JSONField(
        null=False,
        blank=True,
        default=dict,
    )

    user_group_exclude = models.JSONField(
        null=False,
        blank=True,
        default=dict,
    )

    history = HistoricalRecords()

    # attachments = models.FileField(
    #     upload_to="versions/attachments/",
    #     null=True,
    #     blank=True,
    # )

    def ensure_valid_dictionary(self, field_value):
        """
        Ensure that the field value is a dictionary.
        If it's not, return an empty dictionary.
        """
        if isinstance(field_value, dict):
            return field_value
        else:
            logger.warning(  # noqa: W1203 # pylint:disable=logging-fstring-interpolation
                f"Field value {field_value} is not a dictionary. Returning empty dictionary."
            )
            raise ValueError(
                f"Field value {field_value} is not a dictionary. Returning empty dictionary."
            )

    # def save(self, force_insert, force_update, using, update_fields):
    @transaction.atomic
    def save(self, *args, **kwargs) -> None:
        is_creating = False
        if self.pk is None:
            is_creating = True
        super().save(*args, **kwargs)

        if is_creating:
            # Perform any additional actions needed after creating a new version

            logger.info(  # noqa: W1203  # pylint:disable=logging-fstring-interpolation
                f"New version created: ({self.numeric_version})"
            )
            user_group_filter = self.user_group_filter if isinstance(self.user_group_filter, dict) else {}
            user_group_exclude = self.user_group_exclude if isinstance(self.user_group_exclude, dict) else {}
            users = get_user_model().objects.filter(
                **self.ensure_valid_dictionary(user_group_filter)
            ).exclude(
                **self.ensure_valid_dictionary(user_group_exclude)
            )
            for user in users:
                VersionUserNotified.objects.get_or_create(
                    user=user,
                    version=self,
                    defaults={'is_notified': False, 'is_read': False}
                )

        # super().save(force_insert, force_update, using, update_fields)

    def __str__(self):
        return f"<(version ID:{self.id}) ({self.numeric_version})>"


class VersionAttachment(CreatedUpdatedModel):
    version = models.ForeignKey(
        Version,
        on_delete=models.CASCADE,
        related_name="attachments",
    )
    file = models.FileField(
        upload_to=version_attachment_file_upload_to,
        null=False,
        blank=False,
    )
    history = HistoricalRecords()

    def __str__(self):
        return f"<(version attachment ID:{self.id}) {self.file.name} for {self.version}>"


class VersionUserNotified(CreatedUpdatedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="version_notifications",
    )
    version = models.ForeignKey(
        Version,
        on_delete=models.CASCADE,
        related_name="user_notifications",
    )

    is_notified = models.BooleanField(
        default=False,
        null=False,
        blank=False,
    )

    is_read = models.BooleanField(
        default=False,
        null=False,
        blank=False,
    )
    history = HistoricalRecords()

    class Meta:
        unique_together = ('user', 'version')

    def __str__(self):
        return f"<(version notification ID:{self.id}) {self.user.username} notified for {self.version}>"


class VersionPublisher(CreatedUpdatedModel):
    """A holder of an API key allowed to read versions and publish new ones.

    Only the SHA-256 hash of the raw key is stored. Generate a key via
    `VersionPublisher.generate_key()` (returns the raw key once) and persist
    the hash with `api_key_hash`.
    """

    name = models.CharField(max_length=128, null=False, blank=False)
    api_key_hash = models.CharField(max_length=64, unique=True)
    is_active = models.BooleanField(default=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    history = HistoricalRecords()

    @classmethod
    def generate_key(cls):
        raw = API_KEY_PREFIX + secrets.token_urlsafe(32)
        hashed = hashlib.sha256(raw.encode()).hexdigest()
        return raw, hashed

    @staticmethod
    def hash_key(raw_key: str) -> str:
        return hashlib.sha256(raw_key.encode()).hexdigest()

    def __str__(self):
        return f"<(version publisher ID:{self.id}) {self.name}>"
