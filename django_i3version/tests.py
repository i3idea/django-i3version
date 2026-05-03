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
