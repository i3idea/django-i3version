"""Minimal Django settings used to run the package's own test suite.

Run with:
    DJANGO_SETTINGS_MODULE=test_settings python -m django test django_i3version
"""

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

INSTALLED_APPS = [
    'django.contrib.contenttypes',
    'django.contrib.auth',
    'simple_history',
    'django_i3version',
]

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

SECRET_KEY = 'test-only-not-secret'
USE_TZ = True
