"""Minimal Django settings used to run the package's own test suite and to
generate the OpenAPI schema artifacts.

Run tests:
    DJANGO_SETTINGS_MODULE=test_settings python -m django test django_i3version

Generate schema:
    DJANGO_SETTINGS_MODULE=test_settings python -m django spectacular --file openapi.yaml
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
    'rest_framework',
    'drf_spectacular',
    'simple_history',
    'django_i3version',
]

REST_FRAMEWORK = {
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'django-i3version',
    'DESCRIPTION': 'Reusable Django app to track release versions and notify users.',
    'VERSION': '0.0.2',
    'SERVE_INCLUDE_SCHEMA': False,
}

ROOT_URLCONF = 'django_i3version.urls'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

SECRET_KEY = 'test-only-not-secret'
USE_TZ = True
