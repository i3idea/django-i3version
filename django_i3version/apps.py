from django.apps import AppConfig


class I3VersionConfig(AppConfig):
    """The label is intentionally set to `i3version` (instead of the default
    `django_i3version`) so the database tables remain `i3version_*`.

    This lets a project that previously had a local `i3version/` Django app
    swap to this package without renaming any DB table, regenerating
    migrations, or rewriting historical FK references — see migrations
    that point to e.g. `'i3version.version'`.
    """

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'django_i3version'
    label = 'i3version'
    verbose_name = 'i3 Version'
