# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A standalone, reusable Django app distributed as a PyPI package (`django-i3version`). It tracks application release versions / changelogs and fans out per-user notification rows. There is no host Django project here — only the package source plus a minimal `test_settings.py` used to run its own tests against in-memory sqlite.

## Common commands

```bash
make virtualenv_create        # python3 -m venv venv
source venv/bin/activate
make install_dev              # pip install -r requirements.txt

make test                     # DJANGO_SETTINGS_MODULE=test_settings python -m django test django_i3version

# Run a single test:
DJANGO_SETTINGS_MODULE=test_settings python -m django test django_i3version.tests.VersionLifecycleTest.test_version_str_includes_numeric_version

make package_build            # cleans dist/build/egg-info, then sdist + bdist_wheel
make package_upload           # twine upload dist/*
```

There is no lint config in the repo. The package has no runtime entry point — it only runs inside a host Django project that adds `django_i3version` to `INSTALLED_APPS`.

## Architecture notes that aren't obvious from one file

### App label is `i3version`, not `django_i3version` (load-bearing)

`apps.py` sets `label = 'i3version'` deliberately so DB tables stay `i3version_*`. This package is intended as a drop-in replacement for projects that previously had a local `i3version/` Django app — preserving the label means **no DB rename, no `--fake-initial`, no FK string rewrites**. Migrations in `django_i3version/migrations/` reference the model as `'i3version.version'` (the label, not the module path). Do not change `label`, do not rename tables, and treat the existing migration chain (0001–0007) as historical — if you need a schema change, add a new migration on top.

`migrate` invocations target the label: `python manage.py migrate i3version`.

### `Version.save()` has a fan-out side effect

When a `Version` is **created** (not on update), the overridden `save()` in `models.py` runs inside a `transaction.atomic` and creates a `VersionUserNotified` row for every user matching:

```python
get_user_model().objects.filter(**user_group_filter).exclude(**user_group_exclude)
```

`user_group_filter` and `user_group_exclude` are **`JSONField` dicts splatted directly as ORM `**kwargs`**. This is by design (lets release rows target groups via raw ORM lookups) but it means whatever writes to those fields effectively controls a Django ORM query. Treat them as trusted input — never expose them to unauthenticated POSTs without validation.

`ensure_valid_dictionary()` raises `ValueError` if either field isn't a dict at save time.

### simple_history is a hard dependency

Every concrete model carries `history = HistoricalRecords()`. `simple_history` must be in `INSTALLED_APPS` of the host project **before** `django_i3version`, otherwise migrations that reference `HistoricalVersion` etc. will fail.

### View layer (DRF)

`UserVersionViewSet` (in `views.py`) is a `ReadOnlyModelViewSet` exposed via `urls.py` under whatever prefix the host project mounts (README suggests `api/i3version/`). It:

- filters versions to those the **authenticated user** has a `VersionUserNotified` row for (anonymous → empty queryset);
- additionally filters by `settings.TIER` (`local`/`stage`/`prod`) when that setting is defined in the host project;
- adds two custom actions: `POST {id}/mark_as_read/` (per-version) and `POST mark_all_as_read/` (collection).

The commented-out `VersionViewSet` at the top of `views.py` is the older unfiltered variant — leave it commented unless you're intentionally exposing an admin endpoint.

### Known stale reference

`VersionAttachment.__str__` references `self.version.human_name`, but `human_name` was removed in migration `0006_remove_historicalversion_human_name_and_more.py`. Calling `str()` on an attachment will currently raise `AttributeError`. If you touch that area, fix it (probably swap to `numeric_version` or `uuid_version`).

## Settings the host project can define

| Setting | Effect |
|---------|--------|
| `TIER` (str: `"local"`/`"stage"`/`"prod"`) | If set, `UserVersionViewSet` filters versions to that tier. Unset → no tier filter. |
| `AUTH_USER_MODEL` | Standard Django setting; `VersionUserNotified.user` FKs to it. |

## Versioning / release

`setup.py` is the single source of truth for the package version (`version='0.0.1'`). `requirements.txt` pins `django>=4.2,<5.0` for development; `setup.py`'s `install_requires` only says `django>=4.2` (no upper bound) — keep these in sync when bumping Django support.
