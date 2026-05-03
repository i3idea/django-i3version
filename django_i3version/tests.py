"""Smoke tests for django_i3version. Real coverage lives in the consumer
project until the package owns more behavior.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase

from django_i3version.models import Version, VersionUserNotified


class VersionLifecycleTest(TestCase):
    def test_create_version_creates_user_notifications_for_filtered_users(self):
        User = get_user_model()
        User.objects.create_user(username='match', password='x', is_active=True)
        User.objects.create_user(username='exclude', password='x', is_active=False)

        v = Version.objects.create(
            numeric_version='1.0.0',
            str_version='1.0.0',
            user_group_filter={'is_active': True},
        )

        notified_users = VersionUserNotified.objects.filter(version=v).values_list('user__username', flat=True)
        self.assertIn('match', list(notified_users))
        self.assertNotIn('exclude', list(notified_users))

    def test_version_str_includes_numeric_version(self):
        v = Version.objects.create(numeric_version='2.0.0', str_version='2.0.0')
        self.assertIn('2.0.0', str(v))


import hashlib

from django.test import RequestFactory
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.test import APIClient

from django_i3version.authentication import VersionPublisherApiKeyAuthentication
from django_i3version.models import API_KEY_PREFIX, VersionPublisher


def _mk_publisher(name="ci"):
    raw, hashed = VersionPublisher.generate_key()
    publisher = VersionPublisher.objects.create(name=name, api_key_hash=hashed)
    return publisher, raw


class VersionPublisherKeyTest(TestCase):
    def test_generate_key_returns_prefixed_raw_and_matching_hash(self):
        raw, hashed = VersionPublisher.generate_key()
        self.assertTrue(raw.startswith(API_KEY_PREFIX))
        self.assertEqual(hashed, hashlib.sha256(raw.encode()).hexdigest())
        self.assertNotEqual(raw, hashed)

    def test_hash_key_is_deterministic(self):
        raw, hashed = VersionPublisher.generate_key()
        self.assertEqual(VersionPublisher.hash_key(raw), hashed)


class VersionPublisherAuthenticationTest(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.auth = VersionPublisherApiKeyAuthentication()

    def test_valid_key_returns_publisher_and_updates_last_used_at(self):
        publisher, raw = _mk_publisher()
        self.assertIsNone(publisher.last_used_at)
        request = self.factory.post('/', HTTP_AUTHORIZATION=f'Bearer {raw}')
        user, returned_publisher = self.auth.authenticate(request)
        self.assertEqual(returned_publisher.pk, publisher.pk)
        publisher.refresh_from_db()
        self.assertIsNotNone(publisher.last_used_at)

    def test_invalid_key_raises(self):
        request = self.factory.post('/', HTTP_AUTHORIZATION=f'Bearer {API_KEY_PREFIX}invalid')
        with self.assertRaises(AuthenticationFailed):
            self.auth.authenticate(request)

    def test_inactive_publisher_raises(self):
        publisher, raw = _mk_publisher()
        publisher.is_active = False
        publisher.save()
        request = self.factory.post('/', HTTP_AUTHORIZATION=f'Bearer {raw}')
        with self.assertRaises(AuthenticationFailed):
            self.auth.authenticate(request)

    def test_missing_or_wrong_scheme_returns_none(self):
        self.assertIsNone(self.auth.authenticate(self.factory.post('/')))
        self.assertIsNone(
            self.auth.authenticate(
                self.factory.post('/', HTTP_AUTHORIZATION='Bearer not_our_prefix_xxx')
            )
        )


class PublisherVersionViewSetTest(TestCase):
    """The publisher endpoint is mounted at /publisher/ in the package urls."""

    URL = '/publisher/'

    def setUp(self):
        self.client = APIClient()
        self.publisher, self.raw = _mk_publisher()

    def _auth(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.raw}')

    def test_list_requires_api_key(self):
        resp = self.client.get(self.URL)
        self.assertEqual(resp.status_code, 401)

    def test_create_with_valid_key_creates_version_and_user_notifications(self):
        User = get_user_model()
        User.objects.create_user(username='alice', password='x', is_active=True)
        self._auth()
        resp = self.client.post(self.URL, {
            'numeric_version': '3.0.0',
            'str_version': '3.0.0',
            'name': 'Big release',
            'user_group_filter': {'is_active': True},
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        version_id = resp.data['id']
        self.assertEqual(
            VersionUserNotified.objects.filter(version_id=version_id).count(),
            1,
        )

    def test_uuid_version_is_read_only_on_create(self):
        self._auth()
        resp = self.client.post(self.URL, {
            'numeric_version': '4.0.0',
            'str_version': '4.0.0',
            'uuid_version': '00000000-0000-0000-0000-000000000000',
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        # The server-generated UUID must differ from the one the client tried to set
        self.assertNotEqual(resp.data['uuid_version'], '00000000-0000-0000-0000-000000000000')
