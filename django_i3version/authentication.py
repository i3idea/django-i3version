"""DRF authentication backend for VersionPublisher API keys.

Header format:
    Authorization: Bearer i3v_pk_<random>

The raw key is hashed (SHA-256) and looked up against `VersionPublisher.api_key_hash`.
On success returns `(AnonymousUser, publisher)` so the publisher row lands in
`request.auth` and downstream views/permissions can scope behavior on it.
"""
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone

from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from .models import API_KEY_PREFIX, VersionPublisher


class VersionPublisherApiKeyAuthentication(BaseAuthentication):
    keyword = "Bearer"

    def authenticate(self, request):
        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        prefix_in_header = f"{self.keyword} {API_KEY_PREFIX}"
        if not auth_header.startswith(prefix_in_header):
            return None

        raw_key = auth_header.split(" ", 1)[1]
        key_hash = VersionPublisher.hash_key(raw_key)

        try:
            publisher = VersionPublisher.objects.get(api_key_hash=key_hash)
        except VersionPublisher.DoesNotExist:
            raise AuthenticationFailed("Invalid API key.")

        if not publisher.is_active:
            raise AuthenticationFailed("Publisher disabled.")

        VersionPublisher.objects.filter(pk=publisher.pk).update(
            last_used_at=timezone.now()
        )

        return (AnonymousUser(), publisher)

    def authenticate_header(self, request):
        return f'{self.keyword} realm="{API_KEY_PREFIX.rstrip("_")}"'
