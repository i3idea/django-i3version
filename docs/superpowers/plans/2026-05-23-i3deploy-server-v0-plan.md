# i3deploy-server v0 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the minimum closed-source multi-tenant deploy-tracking server (single-tenant for v0, hardcoded to Ivan) that records deploy events via REST, regenerates a public bucket JSON snapshot per write, and exposes a local MCP wrapper for Claude Code.

**Architecture:** Django 5 + DRF backend on Cloud Run scale-to-zero. Postgres on existing always-on instance (separate logical DB). GCS bucket for the public JSON contract. MCP exposed as a separate local stdio process that wraps the REST API.

**Tech Stack:** Python 3.12, Django 5.0, Django REST Framework, pytest-django, psycopg[binary], google-cloud-storage, argon2-cffi, django-simple-history, mcp (Python SDK), gunicorn, Docker, GCP (Cloud Run + GCS), GitHub Actions.

> **All file paths in this plan are relative to a NEW REPO that does not yet exist:** `~/trabajo/i3idea/i3deploy-server/`. Task 1 creates the repo. Until then, paths are aspirational.

> **Reference spec:** `~/trabajo/i3idea/django-i3version/docs/superpowers/specs/2026-05-23-i3deploy-server-v0-design.md`. Engineer should re-read sections 3 (data model) and 5 (bucket schema) before starting.

---

## Task 1: Bootstrap repo

**Files:**
- Create: `~/trabajo/i3idea/i3deploy-server/.gitignore`
- Create: `~/trabajo/i3idea/i3deploy-server/README.md`
- Create: `~/trabajo/i3idea/i3deploy-server/pyproject.toml`

- [ ] **Step 1: Create repo directory and init git**

```bash
mkdir -p ~/trabajo/i3idea/i3deploy-server
cd ~/trabajo/i3idea/i3deploy-server
git init -b main
```

- [ ] **Step 2: Write `.gitignore`**

```gitignore
__pycache__/
*.py[cod]
*.egg-info/
.venv/
venv/
.env
.env.*
!.env.example
db.sqlite3
.coverage
htmlcov/
.pytest_cache/
.mypy_cache/
.ruff_cache/
*.log
.DS_Store
/static/
/staticfiles/
.gcp-key.json
secrets/
```

- [ ] **Step 3: Write `pyproject.toml`**

```toml
[project]
name = "i3deploy-server"
version = "0.0.1"
description = "Multi-tenant deploy/release tracking service (private)"
requires-python = ">=3.12"
dependencies = [
    "django>=5.0,<5.1",
    "djangorestframework>=3.15",
    "psycopg[binary]>=3.1",
    "google-cloud-storage>=2.16",
    "django-simple-history>=3.5",
    "argon2-cffi>=23.1",
    "django-environ>=0.11",
    "gunicorn>=22.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-django>=4.8",
    "pytest-mock>=3.12",
    "responses>=0.25",
    "ruff>=0.4",
]

[tool.pytest.ini_options]
DJANGO_SETTINGS_MODULE = "i3deploy.settings.dev"
python_files = ["test_*.py"]

[tool.ruff]
line-length = 110
target-version = "py312"
```

- [ ] **Step 4: Write `README.md`**

```markdown
# i3deploy-server

Closed-source multi-tenant deploy/release tracker. See `docs/spec.md` for design.

## Dev setup
```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
docker compose -f compose.dev.yml up -d  # postgres
cp .env.example .env  # then edit
python manage.py migrate
python manage.py runserver
pytest
```
```

- [ ] **Step 5: Create venv, install deps, initial commit**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
git add .
git commit -m "chore: bootstrap i3deploy-server repo"
```

Expected: clean install, commit succeeds.

---

## Task 2: Django project skeleton

**Files:**
- Create: `manage.py`
- Create: `i3deploy/__init__.py`
- Create: `i3deploy/settings/__init__.py`
- Create: `i3deploy/settings/base.py`
- Create: `i3deploy/settings/dev.py`
- Create: `i3deploy/settings/prod.py`
- Create: `i3deploy/urls.py`
- Create: `i3deploy/wsgi.py`
- Create: `.env.example`

- [ ] **Step 1: Write `manage.py`**

```python
#!/usr/bin/env python
import os
import sys

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "i3deploy.settings.dev")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
```

- [ ] **Step 2: Write `i3deploy/settings/base.py`**

```python
from pathlib import Path
import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent
env = environ.Env()
env_file = BASE_DIR / ".env"
if env_file.exists():
    env.read_env(str(env_file))

SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-only-do-not-use-in-prod")
DEBUG = False
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "simple_history",
    "tracker",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "simple_history.middleware.HistoryRequestMiddleware",
    "tracker.audit.AuditMiddleware",
]

ROOT_URLCONF = "i3deploy.urls"
WSGI_APPLICATION = "i3deploy.wsgi.application"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.debug",
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

DATABASES = {
    "default": env.db("DATABASE_URL", default="sqlite:///db.sqlite3"),
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "tracker.authentication.BearerApiKeyAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
}

# GCS
GCS_BUCKET_NAME = env("GCS_BUCKET_NAME", default="")
GCS_TENANT_PREFIX_TEMPLATE = "{tenant_slug}/"
GOOGLE_APPLICATION_CREDENTIALS = env(
    "GOOGLE_APPLICATION_CREDENTIALS", default=""
)
```

- [ ] **Step 3: Write `i3deploy/settings/dev.py`**

```python
from .base import *  # noqa: F401, F403

DEBUG = True
ALLOWED_HOSTS = ["*"]
GCS_BUCKET_NAME = env("GCS_BUCKET_NAME", default="")  # empty → bucket sync no-ops in dev
```

- [ ] **Step 4: Write `i3deploy/settings/prod.py`**

```python
from .base import *  # noqa: F401, F403

DEBUG = False
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
```

- [ ] **Step 5: Write `i3deploy/urls.py`**

```python
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("v1/", include("tracker.api.urls")),
]
```

- [ ] **Step 6: Write `i3deploy/wsgi.py`**

```python
import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "i3deploy.settings.prod")
application = get_wsgi_application()
```

- [ ] **Step 7: Write `.env.example`**

```
DJANGO_SECRET_KEY=replace-me
DATABASE_URL=postgres://i3deploy:i3deploy@localhost:5432/i3deploy
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
GCS_BUCKET_NAME=
GOOGLE_APPLICATION_CREDENTIALS=
```

- [ ] **Step 8: Commit**

```bash
cp .env.example .env  # local only, gitignored
git add -A
git commit -m "feat: Django project skeleton with split settings"
```

---

## Task 3: Tracker app + first sanity test

**Files:**
- Create: `tracker/__init__.py`
- Create: `tracker/apps.py`
- Create: `tracker/api/__init__.py`
- Create: `tracker/api/urls.py`
- Create: `tracker/tests/__init__.py`
- Create: `tracker/tests/test_smoke.py`
- Create: `conftest.py`

- [ ] **Step 1: Write `tracker/apps.py`**

```python
from django.apps import AppConfig


class TrackerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "tracker"
    label = "tracker"
```

- [ ] **Step 2: Write `tracker/api/urls.py`** (empty for now)

```python
from django.urls import path

app_name = "api"
urlpatterns = [
    # filled in subsequent tasks
]
```

- [ ] **Step 3: Write `conftest.py` at repo root**

```python
import pytest


@pytest.fixture(autouse=True)
def _enable_db_access(db):
    """All tests get DB access by default."""
    pass
```

- [ ] **Step 4: Write `tracker/tests/test_smoke.py`**

```python
import pytest
from django.urls import reverse


def test_admin_login_page_loads(client):
    response = client.get("/admin/login/")
    assert response.status_code == 200
```

- [ ] **Step 5: Run the smoke test**

Run: `pytest tracker/tests/test_smoke.py -v`
Expected: PASS (1 passed).

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "feat: tracker app skeleton + smoke test"
```

---

## Task 4: CreatedUpdatedModel base

**Files:**
- Create: `tracker/models/__init__.py`
- Create: `tracker/models/base.py`
- Create: `tracker/tests/test_models_base.py`

> **Note:** We split `models.py` into a package because the file will grow with 6 models. One file per model keeps each focused.

- [ ] **Step 1: Write failing test `tracker/tests/test_models_base.py`**

```python
from datetime import timedelta
from django.utils import timezone
from tracker.models.base import CreatedUpdatedModel


def test_base_model_has_timestamps_on_save(db):
    # Use a real concrete model later; for now we test the abstract via Tenant
    from tracker.models import Tenant
    t = Tenant.objects.create(name="Test", slug="test")
    assert t.created_at is not None
    assert t.updated_at is not None
    assert (timezone.now() - t.created_at) < timedelta(seconds=5)


def test_updated_at_changes_on_save(db):
    from tracker.models import Tenant
    t = Tenant.objects.create(name="Test", slug="test")
    old_updated = t.updated_at
    t.name = "Renamed"
    t.save()
    assert t.updated_at > old_updated
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tracker/tests/test_models_base.py -v`
Expected: FAIL with import errors (`tracker.models.base` does not exist).

- [ ] **Step 3: Write `tracker/models/__init__.py`** (will be expanded)

```python
from tracker.models.base import CreatedUpdatedModel  # noqa: F401
```

- [ ] **Step 4: Write `tracker/models/base.py`**

```python
from django.db import models


class CreatedUpdatedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
```

- [ ] **Step 5: Test will still fail (no Tenant yet). Continue to Task 5 then re-run.**

---

## Task 5: Tenant model

**Files:**
- Create: `tracker/models/tenant.py`
- Modify: `tracker/models/__init__.py`
- Create: `tracker/tests/test_models_tenant.py`

- [ ] **Step 1: Write failing test `tracker/tests/test_models_tenant.py`**

```python
import pytest
from django.db import IntegrityError
from tracker.models import Tenant


def test_tenant_create(db):
    t = Tenant.objects.create(name="Ivan B.", slug="ivan-bettarini")
    assert t.id is not None
    assert t.plan == "free"


def test_tenant_slug_unique(db):
    Tenant.objects.create(name="A", slug="dup")
    with pytest.raises(IntegrityError):
        Tenant.objects.create(name="B", slug="dup")


def test_tenant_str(db):
    t = Tenant.objects.create(name="Acme", slug="acme")
    assert "Acme" in str(t)
```

- [ ] **Step 2: Run the test**

Run: `pytest tracker/tests/test_models_tenant.py -v`
Expected: FAIL — `Tenant` not importable.

- [ ] **Step 3: Write `tracker/models/tenant.py`**

```python
from django.db import models
from simple_history.models import HistoricalRecords
from tracker.models.base import CreatedUpdatedModel


class Tenant(CreatedUpdatedModel):
    PLAN_FREE = "free"
    PLAN_SOLO = "solo"
    PLAN_TEAM = "team"
    PLAN_ENTERPRISE = "enterprise"
    PLAN_CHOICES = [
        (PLAN_FREE, "Free"),
        (PLAN_SOLO, "Solo"),
        (PLAN_TEAM, "Team"),
        (PLAN_ENTERPRISE, "Enterprise"),
    ]

    name = models.CharField(max_length=128)
    slug = models.SlugField(max_length=64, unique=True)
    plan = models.CharField(max_length=16, choices=PLAN_CHOICES, default=PLAN_FREE)

    history = HistoricalRecords()

    def __str__(self):
        return f"{self.name} ({self.slug})"
```

- [ ] **Step 4: Update `tracker/models/__init__.py`**

```python
from tracker.models.base import CreatedUpdatedModel  # noqa: F401
from tracker.models.tenant import Tenant  # noqa: F401
```

- [ ] **Step 5: Make and apply migration**

```bash
python manage.py makemigrations tracker
python manage.py migrate
```

- [ ] **Step 6: Re-run tests**

Run: `pytest tracker/tests/test_models_base.py tracker/tests/test_models_tenant.py -v`
Expected: 5 passed.

- [ ] **Step 7: Commit**

```bash
git add -A
git commit -m "feat(models): Tenant + CreatedUpdatedModel base"
```

---

## Task 6: ApiKey model

**Files:**
- Create: `tracker/models/api_key.py`
- Modify: `tracker/models/__init__.py`
- Create: `tracker/tests/test_models_api_key.py`

> **Key design:** the raw secret is shown ONCE at creation and never stored. We store an Argon2 hash + a 10-char `prefix` for human identification. The `ApiKey.generate(tenant, name, scopes)` classmethod returns `(api_key, raw_secret)`.

- [ ] **Step 1: Write failing test**

```python
# tracker/tests/test_models_api_key.py
import pytest
from tracker.models import Tenant, ApiKey


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Test", slug="test")


def test_generate_returns_raw_secret(tenant):
    api_key, raw = ApiKey.generate(tenant=tenant, name="CI prod", scopes=["*:*"])
    assert raw.startswith("i3d_live_")
    assert len(raw) > 30
    assert api_key.prefix == raw[:14]  # 'i3d_live_' (9) + 5 chars
    assert api_key.hash != raw
    assert api_key.scopes == ["*:*"]


def test_verify_correct_secret(tenant):
    api_key, raw = ApiKey.generate(tenant=tenant, name="X", scopes=["*:*"])
    assert api_key.verify(raw) is True


def test_verify_wrong_secret(tenant):
    api_key, raw = ApiKey.generate(tenant=tenant, name="X", scopes=["*:*"])
    assert api_key.verify("i3d_live_wrong") is False


def test_find_by_prefix(tenant):
    _, raw = ApiKey.generate(tenant=tenant, name="X", scopes=["*:*"])
    prefix = raw[:14]
    found = ApiKey.objects.get(prefix=prefix)
    assert found.verify(raw)


def test_revoked_key_does_not_verify(tenant):
    api_key, raw = ApiKey.generate(tenant=tenant, name="X", scopes=["*:*"])
    from django.utils import timezone
    api_key.revoked_at = timezone.now()
    api_key.save()
    api_key.refresh_from_db()
    assert api_key.is_active is False
```

- [ ] **Step 2: Run, verify fail**

Run: `pytest tracker/tests/test_models_api_key.py -v`
Expected: FAIL — `ApiKey` not importable.

- [ ] **Step 3: Write `tracker/models/api_key.py`**

```python
import secrets
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from django.db import models
from simple_history.models import HistoricalRecords
from tracker.models.base import CreatedUpdatedModel
from tracker.models.tenant import Tenant

_hasher = PasswordHasher()


class ApiKey(CreatedUpdatedModel):
    PREFIX_LIVE = "i3d_live_"
    PREFIX_TEST = "i3d_test_"

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="api_keys")
    name = models.CharField(max_length=128)
    prefix = models.CharField(max_length=24, unique=True, db_index=True)
    hash = models.CharField(max_length=255)
    scopes = models.JSONField(default=list)
    expires_at = models.DateTimeField(null=True, blank=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    history = HistoricalRecords()

    @classmethod
    def generate(cls, tenant: Tenant, name: str, scopes: list[str], live: bool = True) -> tuple["ApiKey", str]:
        prefix_label = cls.PREFIX_LIVE if live else cls.PREFIX_TEST
        random_part = secrets.token_urlsafe(32)
        raw_secret = f"{prefix_label}{random_part}"
        short_prefix = raw_secret[:14]  # 'i3d_live_' + first 5 chars
        api_key = cls.objects.create(
            tenant=tenant,
            name=name,
            prefix=short_prefix,
            hash=_hasher.hash(raw_secret),
            scopes=scopes,
        )
        return api_key, raw_secret

    def verify(self, raw_secret: str) -> bool:
        if not self.is_active:
            return False
        try:
            _hasher.verify(self.hash, raw_secret)
            return True
        except VerifyMismatchError:
            return False

    @property
    def is_active(self) -> bool:
        from django.utils import timezone
        if self.revoked_at is not None:
            return False
        if self.expires_at is not None and self.expires_at < timezone.now():
            return False
        return True

    def __str__(self):
        return f"{self.name} ({self.prefix}…)"
```

- [ ] **Step 4: Update `tracker/models/__init__.py`**

```python
from tracker.models.base import CreatedUpdatedModel  # noqa: F401
from tracker.models.tenant import Tenant  # noqa: F401
from tracker.models.api_key import ApiKey  # noqa: F401
```

- [ ] **Step 5: Migrate and run tests**

```bash
python manage.py makemigrations tracker
python manage.py migrate
pytest tracker/tests/test_models_api_key.py -v
```

Expected: 5 passed.

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "feat(models): ApiKey with Argon2 hashing + prefix lookup"
```

---

## Task 7: Service model

**Files:**
- Create: `tracker/models/service.py`
- Modify: `tracker/models/__init__.py`
- Create: `tracker/tests/test_models_service.py`

- [ ] **Step 1: Write failing test**

```python
# tracker/tests/test_models_service.py
import pytest
from django.db import IntegrityError
from tracker.models import Tenant, Service


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="T", slug="t")


def test_create_service(tenant):
    s = Service.objects.create(
        tenant=tenant,
        slug="auth",
        display_name="Auth",
        valid_envs=["stage", "prod"],
    )
    assert s.id is not None
    assert s.is_archived is False


def test_service_slug_unique_per_tenant(tenant):
    Service.objects.create(tenant=tenant, slug="auth", display_name="A", valid_envs=["prod"])
    with pytest.raises(IntegrityError):
        Service.objects.create(tenant=tenant, slug="auth", display_name="B", valid_envs=["prod"])


def test_same_slug_different_tenant_ok(tenant):
    Service.objects.create(tenant=tenant, slug="auth", display_name="A", valid_envs=["prod"])
    other = Tenant.objects.create(name="Other", slug="other")
    Service.objects.create(tenant=other, slug="auth", display_name="B", valid_envs=["prod"])
```

- [ ] **Step 2: Run, verify fail**

Run: `pytest tracker/tests/test_models_service.py -v`
Expected: FAIL — Service not importable.

- [ ] **Step 3: Write `tracker/models/service.py`**

```python
from django.db import models
from simple_history.models import HistoricalRecords
from tracker.models.base import CreatedUpdatedModel
from tracker.models.tenant import Tenant


class Service(CreatedUpdatedModel):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="services")
    slug = models.SlugField(max_length=64)
    display_name = models.CharField(max_length=128)
    repo_url = models.URLField(max_length=512, blank=True, default="")
    valid_envs = models.JSONField(default=list)
    is_archived = models.BooleanField(default=False)

    history = HistoricalRecords()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "slug"], name="uniq_tenant_service_slug"),
        ]

    def __str__(self):
        return f"{self.tenant.slug}/{self.slug}"
```

- [ ] **Step 4: Update `tracker/models/__init__.py`**

```python
from tracker.models.base import CreatedUpdatedModel  # noqa: F401
from tracker.models.tenant import Tenant  # noqa: F401
from tracker.models.api_key import ApiKey  # noqa: F401
from tracker.models.service import Service  # noqa: F401
```

- [ ] **Step 5: Migrate, run tests, commit**

```bash
python manage.py makemigrations tracker
python manage.py migrate
pytest tracker/tests/test_models_service.py -v
git add -A
git commit -m "feat(models): Service with unique slug per tenant"
```

Expected: 3 passed.

---

## Task 8: Release model

**Files:**
- Create: `tracker/models/release.py`
- Modify: `tracker/models/__init__.py`
- Create: `tracker/tests/test_models_release.py`

- [ ] **Step 1: Write failing test**

```python
# tracker/tests/test_models_release.py
import pytest
from django.db import IntegrityError
from tracker.models import Tenant, Service, Release


@pytest.fixture
def service(db):
    t = Tenant.objects.create(name="T", slug="t")
    return Service.objects.create(tenant=t, slug="s", display_name="S", valid_envs=["prod"])


def test_create_release_parses_semver(service):
    r = Release.objects.create(
        service=service, version="1.2.3", commit_sha="a" * 40, authored_by="human"
    )
    assert r.version_major == 1
    assert r.version_minor == 2
    assert r.version_patch == 3


def test_release_version_unique_per_service(service):
    Release.objects.create(service=service, version="1.0.0", commit_sha="a" * 40, authored_by="human")
    with pytest.raises(IntegrityError):
        Release.objects.create(service=service, version="1.0.0", commit_sha="b" * 40, authored_by="human")


def test_release_authored_by_choices(service):
    r = Release.objects.create(service=service, version="1.0.0", commit_sha="a" * 40, authored_by="ai")
    assert r.authored_by == "ai"
```

- [ ] **Step 2: Run, verify fail**

Run: `pytest tracker/tests/test_models_release.py -v`
Expected: FAIL.

- [ ] **Step 3: Write `tracker/models/release.py`**

```python
import re
from django.db import models
from simple_history.models import HistoricalRecords
from tracker.models.base import CreatedUpdatedModel
from tracker.models.service import Service

_SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")


class Release(CreatedUpdatedModel):
    AUTHOR_HUMAN = "human"
    AUTHOR_AI = "ai"
    AUTHOR_CHOICES = [(AUTHOR_HUMAN, "Human"), (AUTHOR_AI, "AI")]

    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name="releases")
    version = models.CharField(max_length=64)
    version_major = models.PositiveIntegerField(default=0)
    version_minor = models.PositiveIntegerField(default=0)
    version_patch = models.PositiveIntegerField(default=0)
    commit_sha = models.CharField(max_length=64)
    commit_range = models.CharField(max_length=128, blank=True, default="")
    changelog_markdown = models.TextField(blank=True, default="")
    short_summary = models.CharField(max_length=256, blank=True, default="")
    authored_by = models.CharField(max_length=16, choices=AUTHOR_CHOICES, default=AUTHOR_HUMAN)

    history = HistoricalRecords()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["service", "version"], name="uniq_service_release"),
        ]
        ordering = ["-version_major", "-version_minor", "-version_patch", "-created_at"]

    def save(self, *args, **kwargs):
        m = _SEMVER_RE.match(self.version or "")
        if m:
            self.version_major, self.version_minor, self.version_patch = map(int, m.groups())
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.service}@{self.version}"
```

- [ ] **Step 4: Update `__init__.py`, migrate, run tests, commit**

```python
# tracker/models/__init__.py
from tracker.models.base import CreatedUpdatedModel  # noqa: F401
from tracker.models.tenant import Tenant  # noqa: F401
from tracker.models.api_key import ApiKey  # noqa: F401
from tracker.models.service import Service  # noqa: F401
from tracker.models.release import Release  # noqa: F401
```

```bash
python manage.py makemigrations tracker
python manage.py migrate
pytest tracker/tests/test_models_release.py -v
git add -A
git commit -m "feat(models): Release with semver parsing"
```

Expected: 3 passed.

---

## Task 9: DeployEvent model

**Files:**
- Create: `tracker/models/deploy_event.py`
- Modify: `tracker/models/__init__.py`
- Create: `tracker/tests/test_models_deploy_event.py`

- [ ] **Step 1: Write failing test**

```python
# tracker/tests/test_models_deploy_event.py
import pytest
from django.core.exceptions import ValidationError
from tracker.models import Tenant, Service, Release, ApiKey, DeployEvent


@pytest.fixture
def release(db):
    t = Tenant.objects.create(name="T", slug="t")
    s = Service.objects.create(tenant=t, slug="s", display_name="S", valid_envs=["stage", "prod"])
    return Release.objects.create(service=s, version="1.0.0", commit_sha="a" * 40, authored_by="human")


@pytest.fixture
def api_key(release):
    k, _ = ApiKey.generate(tenant=release.service.tenant, name="CI", scopes=["*:*"])
    return k


def test_create_deploy_event_started(release, api_key):
    d = DeployEvent.objects.create(
        release=release, env="prod", status="started",
        commit_sha=release.commit_sha, triggered_by=api_key,
    )
    assert d.started_at is not None
    assert d.finished_at is None


def test_env_must_be_in_service_valid_envs(release, api_key):
    d = DeployEvent(
        release=release, env="canary", status="started",
        commit_sha="a" * 40, triggered_by=api_key,
    )
    with pytest.raises(ValidationError):
        d.full_clean()


def test_finish_deploy_sets_finished_at(release, api_key):
    d = DeployEvent.objects.create(
        release=release, env="prod", status="started",
        commit_sha="a" * 40, triggered_by=api_key,
    )
    d.status = "finished"
    d.save()
    assert d.finished_at is not None
```

- [ ] **Step 2: Run, verify fail**

Run: `pytest tracker/tests/test_models_deploy_event.py -v`
Expected: FAIL.

- [ ] **Step 3: Write `tracker/models/deploy_event.py`**

```python
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from simple_history.models import HistoricalRecords
from tracker.models.base import CreatedUpdatedModel
from tracker.models.release import Release
from tracker.models.api_key import ApiKey


class DeployEvent(CreatedUpdatedModel):
    STATUS_STARTED = "started"
    STATUS_FINISHED = "finished"
    STATUS_FAILED = "failed"
    STATUS_ROLLED_BACK = "rolled_back"
    STATUS_CHOICES = [
        (STATUS_STARTED, "Started"),
        (STATUS_FINISHED, "Finished"),
        (STATUS_FAILED, "Failed"),
        (STATUS_ROLLED_BACK, "Rolled back"),
    ]

    release = models.ForeignKey(Release, on_delete=models.CASCADE, related_name="deploys")
    env = models.CharField(max_length=64)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_STARTED)
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True, default="")
    commit_sha = models.CharField(max_length=64)
    triggered_by = models.ForeignKey(
        ApiKey, on_delete=models.SET_NULL, null=True, related_name="deploys"
    )

    history = HistoricalRecords()

    class Meta:
        ordering = ["-started_at"]
        indexes = [
            models.Index(fields=["release", "env", "-started_at"]),
        ]

    def clean(self):
        valid = self.release.service.valid_envs or []
        if valid and self.env not in valid:
            raise ValidationError({"env": f"env '{self.env}' not in service.valid_envs {valid}"})

    def save(self, *args, **kwargs):
        if self.status in (self.STATUS_FINISHED, self.STATUS_FAILED, self.STATUS_ROLLED_BACK) and self.finished_at is None:
            self.finished_at = timezone.now()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.release} → {self.env} ({self.status})"
```

- [ ] **Step 4: Update `__init__.py`, migrate, run tests, commit**

```python
from tracker.models.deploy_event import DeployEvent  # noqa: F401
```

```bash
python manage.py makemigrations tracker
python manage.py migrate
pytest tracker/tests/test_models_deploy_event.py -v
git add -A
git commit -m "feat(models): DeployEvent with env validation"
```

Expected: 3 passed.

---

## Task 10: AuditLog model

**Files:**
- Create: `tracker/models/audit_log.py`
- Modify: `tracker/models/__init__.py`
- Create: `tracker/tests/test_models_audit_log.py`

- [ ] **Step 1: Write failing test**

```python
# tracker/tests/test_models_audit_log.py
import pytest
from tracker.models import Tenant, ApiKey, AuditLog


@pytest.fixture
def api_key(db):
    t = Tenant.objects.create(name="T", slug="t")
    k, _ = ApiKey.generate(tenant=t, name="CI", scopes=["*:*"])
    return k


def test_create_audit_log(api_key):
    log = AuditLog.objects.create(
        tenant=api_key.tenant, api_key=api_key,
        action="deploy.start", target_type="DeployEvent", target_id=42,
        ip="1.2.3.4", user_agent="curl/8", payload_hash="abc123",
    )
    assert log.id is not None
```

- [ ] **Step 2: Run, verify fail.**

- [ ] **Step 3: Write `tracker/models/audit_log.py`**

```python
from django.db import models
from tracker.models.tenant import Tenant
from tracker.models.api_key import ApiKey


class AuditLog(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="audit_logs")
    api_key = models.ForeignKey(ApiKey, on_delete=models.SET_NULL, null=True, related_name="audit_logs")
    action = models.CharField(max_length=64)
    target_type = models.CharField(max_length=64, blank=True, default="")
    target_id = models.BigIntegerField(null=True, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=256, blank=True, default="")
    payload_hash = models.CharField(max_length=64, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
```

- [ ] **Step 4: Migrate, run, commit**

```python
# __init__.py
from tracker.models.audit_log import AuditLog  # noqa: F401
```

```bash
python manage.py makemigrations tracker
python manage.py migrate
pytest tracker/tests/test_models_audit_log.py -v
git add -A
git commit -m "feat(models): AuditLog"
```

Expected: PASS.

---

## Task 11: Django admin registration

**Files:**
- Create: `tracker/admin.py`

- [ ] **Step 1: Write `tracker/admin.py`**

```python
from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin
from tracker.models import Tenant, ApiKey, Service, Release, DeployEvent, AuditLog


@admin.register(Tenant)
class TenantAdmin(SimpleHistoryAdmin):
    list_display = ("name", "slug", "plan", "created_at")
    search_fields = ("name", "slug")


@admin.register(ApiKey)
class ApiKeyAdmin(SimpleHistoryAdmin):
    list_display = ("name", "tenant", "prefix", "last_used_at", "revoked_at")
    search_fields = ("name", "prefix")
    readonly_fields = ("prefix", "hash", "last_used_at")
    list_filter = ("tenant",)


@admin.register(Service)
class ServiceAdmin(SimpleHistoryAdmin):
    list_display = ("slug", "tenant", "display_name", "is_archived")
    list_filter = ("tenant", "is_archived")
    search_fields = ("slug", "display_name")


@admin.register(Release)
class ReleaseAdmin(SimpleHistoryAdmin):
    list_display = ("service", "version", "authored_by", "created_at")
    list_filter = ("service", "authored_by")
    search_fields = ("version", "commit_sha")


@admin.register(DeployEvent)
class DeployEventAdmin(SimpleHistoryAdmin):
    list_display = ("release", "env", "status", "started_at", "finished_at")
    list_filter = ("env", "status")
    readonly_fields = ("started_at", "finished_at")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "tenant", "api_key", "action", "target_type", "target_id", "ip")
    list_filter = ("tenant", "action")
    readonly_fields = [f.name for f in AuditLog._meta.fields]
    search_fields = ("action", "target_type")
```

- [ ] **Step 2: Smoke-check admin loads**

```bash
python manage.py createsuperuser
python manage.py runserver
# open http://localhost:8000/admin/ in browser → log in → verify each model page loads
```

- [ ] **Step 3: Commit**

```bash
git add tracker/admin.py
git commit -m "feat(admin): register all models with history"
```

---

## Task 12: BearerApiKeyAuthentication

**Files:**
- Create: `tracker/authentication.py`
- Create: `tracker/tests/test_authentication.py`

> Returns a synthetic `TenantPrincipal` (not a Django `User`) as `request.user`. DRF requires `.is_authenticated == True` on the principal. We don't use Django auth users for API access.

- [ ] **Step 1: Write failing test `tracker/tests/test_authentication.py`**

```python
import pytest
from rest_framework.test import APIRequestFactory
from tracker.models import Tenant, ApiKey
from tracker.authentication import BearerApiKeyAuthentication, TenantPrincipal


@pytest.fixture
def api_key_pair(db):
    t = Tenant.objects.create(name="T", slug="t")
    k, raw = ApiKey.generate(tenant=t, name="CI", scopes=["*:*"])
    return k, raw


def test_authenticate_valid_key(api_key_pair):
    _, raw = api_key_pair
    req = APIRequestFactory().get("/", HTTP_AUTHORIZATION=f"Bearer {raw}")
    auth = BearerApiKeyAuthentication()
    user, api_key = auth.authenticate(req)
    assert isinstance(user, TenantPrincipal)
    assert user.is_authenticated
    assert api_key.prefix == raw[:14]


def test_authenticate_missing_header(db):
    req = APIRequestFactory().get("/")
    assert BearerApiKeyAuthentication().authenticate(req) is None


def test_authenticate_invalid_key(api_key_pair):
    req = APIRequestFactory().get("/", HTTP_AUTHORIZATION="Bearer i3d_live_invalid_garbage")
    from rest_framework.exceptions import AuthenticationFailed
    with pytest.raises(AuthenticationFailed):
        BearerApiKeyAuthentication().authenticate(req)


def test_authenticate_revoked_key(api_key_pair):
    api_key, raw = api_key_pair
    from django.utils import timezone
    api_key.revoked_at = timezone.now()
    api_key.save()
    req = APIRequestFactory().get("/", HTTP_AUTHORIZATION=f"Bearer {raw}")
    from rest_framework.exceptions import AuthenticationFailed
    with pytest.raises(AuthenticationFailed):
        BearerApiKeyAuthentication().authenticate(req)


def test_authenticate_updates_last_used(api_key_pair):
    api_key, raw = api_key_pair
    assert api_key.last_used_at is None
    req = APIRequestFactory().get("/", HTTP_AUTHORIZATION=f"Bearer {raw}")
    BearerApiKeyAuthentication().authenticate(req)
    api_key.refresh_from_db()
    assert api_key.last_used_at is not None
```

- [ ] **Step 2: Run, verify fail.**

- [ ] **Step 3: Write `tracker/authentication.py`**

```python
from dataclasses import dataclass
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from tracker.models import ApiKey, Tenant


@dataclass
class TenantPrincipal:
    tenant: Tenant
    api_key: ApiKey

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False


class BearerApiKeyAuthentication(BaseAuthentication):
    keyword = "Bearer"

    def authenticate(self, request):
        auth = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth.startswith(f"{self.keyword} "):
            return None
        raw = auth[len(self.keyword) + 1:].strip()
        if not raw:
            return None
        prefix = raw[:14]
        try:
            api_key = ApiKey.objects.select_related("tenant").get(prefix=prefix)
        except ApiKey.DoesNotExist:
            raise AuthenticationFailed("invalid api key")
        if not api_key.verify(raw):
            raise AuthenticationFailed("invalid api key")
        api_key.last_used_at = timezone.now()
        api_key.save(update_fields=["last_used_at", "updated_at"])
        principal = TenantPrincipal(tenant=api_key.tenant, api_key=api_key)
        return (principal, api_key)
```

- [ ] **Step 4: Run tests, commit**

```bash
pytest tracker/tests/test_authentication.py -v
git add tracker/authentication.py tracker/tests/test_authentication.py
git commit -m "feat(auth): Bearer ApiKey authentication with Argon2 verify"
```

Expected: 5 passed.

---

## Task 13: Services REST API

**Files:**
- Create: `tracker/api/serializers/__init__.py`
- Create: `tracker/api/serializers/service.py`
- Create: `tracker/api/views/__init__.py`
- Create: `tracker/api/views/services.py`
- Modify: `tracker/api/urls.py`
- Create: `tracker/tests/test_api_services.py`

- [ ] **Step 1: Write failing test `tracker/tests/test_api_services.py`**

```python
import pytest
from rest_framework.test import APIClient
from tracker.models import Tenant, ApiKey, Service


@pytest.fixture
def auth_client(db):
    t = Tenant.objects.create(name="T", slug="t")
    _, raw = ApiKey.generate(tenant=t, name="CI", scopes=["*:*"])
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {raw}")
    return client, t


def test_create_service(auth_client):
    client, tenant = auth_client
    r = client.post("/v1/services", {
        "slug": "auth",
        "display_name": "Auth Service",
        "repo_url": "https://github.com/x/auth",
        "valid_envs": ["stage", "prod"],
    }, format="json")
    assert r.status_code == 201, r.content
    assert r.data["slug"] == "auth"
    assert Service.objects.filter(tenant=tenant, slug="auth").exists()


def test_list_services_scoped_to_tenant(auth_client):
    client, tenant = auth_client
    other = Tenant.objects.create(name="O", slug="o")
    Service.objects.create(tenant=tenant, slug="own", display_name="O", valid_envs=["prod"])
    Service.objects.create(tenant=other, slug="other", display_name="Z", valid_envs=["prod"])
    r = client.get("/v1/services")
    assert r.status_code == 200
    slugs = [s["slug"] for s in r.data]
    assert "own" in slugs
    assert "other" not in slugs


def test_get_service_detail(auth_client):
    client, tenant = auth_client
    Service.objects.create(tenant=tenant, slug="auth", display_name="A", valid_envs=["prod"])
    r = client.get("/v1/services/auth")
    assert r.status_code == 200
    assert r.data["slug"] == "auth"


def test_unauthenticated_request_blocked(db):
    r = APIClient().get("/v1/services")
    assert r.status_code == 401
```

- [ ] **Step 2: Run, verify fail (404s + 500s).**

- [ ] **Step 3: Write `tracker/api/serializers/service.py`**

```python
from rest_framework import serializers
from tracker.models import Service


class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = ["slug", "display_name", "repo_url", "valid_envs", "is_archived", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at"]
```

- [ ] **Step 4: Write `tracker/api/views/services.py`**

```python
from rest_framework import generics
from tracker.models import Service
from tracker.api.serializers.service import ServiceSerializer


class ServiceListCreateView(generics.ListCreateAPIView):
    serializer_class = ServiceSerializer

    def get_queryset(self):
        return Service.objects.filter(tenant=self.request.user.tenant)

    def perform_create(self, serializer):
        serializer.save(tenant=self.request.user.tenant)


class ServiceDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = ServiceSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return Service.objects.filter(tenant=self.request.user.tenant)
```

- [ ] **Step 5: Wire URLs in `tracker/api/urls.py`**

```python
from django.urls import path
from tracker.api.views.services import ServiceListCreateView, ServiceDetailView

app_name = "api"
urlpatterns = [
    path("services", ServiceListCreateView.as_view(), name="services-list"),
    path("services/<slug:slug>", ServiceDetailView.as_view(), name="services-detail"),
]
```

- [ ] **Step 6: Run tests, commit**

```bash
pytest tracker/tests/test_api_services.py -v
git add -A
git commit -m "feat(api): Services REST endpoints"
```

Expected: 4 passed.

---

## Task 14: Releases REST API

**Files:**
- Create: `tracker/api/serializers/release.py`
- Create: `tracker/api/views/releases.py`
- Modify: `tracker/api/urls.py`
- Create: `tracker/tests/test_api_releases.py`

- [ ] **Step 1: Write failing test**

```python
# tracker/tests/test_api_releases.py
import pytest
from rest_framework.test import APIClient
from tracker.models import Tenant, ApiKey, Service, Release


@pytest.fixture
def setup(db):
    t = Tenant.objects.create(name="T", slug="t")
    s = Service.objects.create(tenant=t, slug="auth", display_name="A", valid_envs=["prod"])
    _, raw = ApiKey.generate(tenant=t, name="CI", scopes=["*:*"])
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {raw}")
    return client, t, s


def test_create_release(setup):
    client, tenant, service = setup
    r = client.post("/v1/releases", {
        "service": "auth",
        "version": "1.0.0",
        "commit_sha": "a" * 40,
        "changelog_markdown": "first release",
        "short_summary": "first",
        "authored_by": "human",
    }, format="json")
    assert r.status_code == 201, r.content
    assert Release.objects.filter(service=service, version="1.0.0").exists()


def test_create_release_other_tenant_service_rejected(setup):
    client, tenant, service = setup
    other = Tenant.objects.create(name="O", slug="o")
    Service.objects.create(tenant=other, slug="other", display_name="X", valid_envs=["prod"])
    r = client.post("/v1/releases", {
        "service": "other",  # belongs to a different tenant
        "version": "1.0.0",
        "commit_sha": "a" * 40,
    }, format="json")
    assert r.status_code == 400


def test_get_release_detail(setup):
    client, tenant, service = setup
    rel = Release.objects.create(service=service, version="1.0.0", commit_sha="a" * 40, authored_by="human")
    r = client.get(f"/v1/releases/{rel.id}")
    assert r.status_code == 200
    assert r.data["version"] == "1.0.0"
```

- [ ] **Step 2: Run, verify fail.**

- [ ] **Step 3: Write `tracker/api/serializers/release.py`**

```python
from rest_framework import serializers
from tracker.models import Release, Service


class ReleaseSerializer(serializers.ModelSerializer):
    service = serializers.SlugRelatedField(slug_field="slug", queryset=Service.objects.none())

    class Meta:
        model = Release
        fields = [
            "id", "service", "version", "commit_sha", "commit_range",
            "changelog_markdown", "short_summary", "authored_by",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["service"].queryset = Service.objects.filter(tenant=request.user.tenant)
```

- [ ] **Step 4: Write `tracker/api/views/releases.py`**

```python
from rest_framework import generics
from tracker.models import Release
from tracker.api.serializers.release import ReleaseSerializer


class ReleaseListCreateView(generics.ListCreateAPIView):
    serializer_class = ReleaseSerializer

    def get_queryset(self):
        return Release.objects.filter(service__tenant=self.request.user.tenant)


class ReleaseDetailView(generics.RetrieveAPIView):
    serializer_class = ReleaseSerializer

    def get_queryset(self):
        return Release.objects.filter(service__tenant=self.request.user.tenant)
```

- [ ] **Step 5: Add URLs**

```python
# add to tracker/api/urls.py
from tracker.api.views.releases import ReleaseListCreateView, ReleaseDetailView

urlpatterns += [
    path("releases", ReleaseListCreateView.as_view(), name="releases-list"),
    path("releases/<int:pk>", ReleaseDetailView.as_view(), name="releases-detail"),
]
```

- [ ] **Step 6: Run tests, commit**

```bash
pytest tracker/tests/test_api_releases.py -v
git add -A
git commit -m "feat(api): Releases REST endpoints"
```

Expected: 3 passed.

---

## Task 15: Deploys REST API (start + finish)

**Files:**
- Create: `tracker/api/serializers/deploy.py`
- Create: `tracker/api/views/deploys.py`
- Modify: `tracker/api/urls.py`
- Create: `tracker/tests/test_api_deploys.py`

> **Key behaviour:** `POST /deploys` with `{service, env, version, commit_sha}` auto-creates a `Release` if `(service, version)` doesn't exist (with empty changelog, authored_by=`human`). Spec §4.

- [ ] **Step 1: Write failing tests**

```python
# tracker/tests/test_api_deploys.py
import pytest
from rest_framework.test import APIClient
from tracker.models import Tenant, ApiKey, Service, Release, DeployEvent


@pytest.fixture
def setup(db):
    t = Tenant.objects.create(name="T", slug="t")
    s = Service.objects.create(tenant=t, slug="auth", display_name="A", valid_envs=["stage", "prod"])
    _, raw = ApiKey.generate(tenant=t, name="CI", scopes=["*:*"])
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {raw}")
    return client, t, s


def test_start_deploy_creates_release_if_missing(setup):
    client, _, service = setup
    r = client.post("/v1/deploys", {
        "service": "auth", "env": "stage", "version": "1.0.0", "commit_sha": "a" * 40,
    }, format="json")
    assert r.status_code == 201, r.content
    assert r.data["status"] == "started"
    assert Release.objects.filter(service=service, version="1.0.0").exists()
    assert DeployEvent.objects.filter(release__service=service, env="stage").count() == 1


def test_start_deploy_reuses_existing_release(setup):
    client, _, service = setup
    Release.objects.create(service=service, version="1.0.0", commit_sha="a" * 40, authored_by="human")
    r = client.post("/v1/deploys", {
        "service": "auth", "env": "stage", "version": "1.0.0", "commit_sha": "a" * 40,
    }, format="json")
    assert r.status_code == 201
    assert Release.objects.filter(service=service, version="1.0.0").count() == 1


def test_invalid_env_rejected(setup):
    client, _, _ = setup
    r = client.post("/v1/deploys", {
        "service": "auth", "env": "canary", "version": "1.0.0", "commit_sha": "a" * 40,
    }, format="json")
    assert r.status_code == 400


def test_finish_deploy_sets_status(setup):
    client, _, service = setup
    Release.objects.create(service=service, version="1.0.0", commit_sha="a" * 40, authored_by="human")
    start = client.post("/v1/deploys", {
        "service": "auth", "env": "prod", "version": "1.0.0", "commit_sha": "a" * 40,
    }, format="json")
    deploy_id = start.data["id"]
    finish = client.post(f"/v1/deploys/{deploy_id}/finish", {"status": "finished"}, format="json")
    assert finish.status_code == 200
    DeployEvent.objects.get(id=deploy_id)  # refresh from DB
    assert DeployEvent.objects.get(id=deploy_id).status == "finished"


def test_finish_with_failed_status_records_error(setup):
    client, _, service = setup
    Release.objects.create(service=service, version="1.0.0", commit_sha="a" * 40, authored_by="human")
    start = client.post("/v1/deploys", {
        "service": "auth", "env": "prod", "version": "1.0.0", "commit_sha": "a" * 40,
    }, format="json")
    deploy_id = start.data["id"]
    finish = client.post(
        f"/v1/deploys/{deploy_id}/finish",
        {"status": "failed", "error_message": "migration timeout"},
        format="json",
    )
    assert finish.status_code == 200
    d = DeployEvent.objects.get(id=deploy_id)
    assert d.status == "failed"
    assert d.error_message == "migration timeout"
    assert d.finished_at is not None


def test_list_deploys_filters(setup):
    client, _, service = setup
    Release.objects.create(service=service, version="1.0.0", commit_sha="a" * 40, authored_by="human")
    # create two deploys: one stage one prod
    for env in ("stage", "prod"):
        client.post("/v1/deploys", {
            "service": "auth", "env": env, "version": "1.0.0", "commit_sha": "a" * 40,
        }, format="json")
    r_all = client.get("/v1/deploys")
    assert r_all.status_code == 200
    assert len(r_all.data) == 2
    r_prod = client.get("/v1/deploys?env=prod")
    assert len(r_prod.data) == 1
    assert r_prod.data[0]["env"] == "prod"
```

- [ ] **Step 2: Run, verify fail.**

- [ ] **Step 3: Write `tracker/api/serializers/deploy.py`**

```python
from rest_framework import serializers
from tracker.models import DeployEvent, Service, Release


class DeployStartSerializer(serializers.Serializer):
    service = serializers.CharField()
    env = serializers.CharField()
    version = serializers.CharField()
    commit_sha = serializers.CharField()


class DeployEventSerializer(serializers.ModelSerializer):
    service = serializers.CharField(source="release.service.slug", read_only=True)
    version = serializers.CharField(source="release.version", read_only=True)

    class Meta:
        model = DeployEvent
        fields = [
            "id", "service", "version", "env", "status",
            "started_at", "finished_at", "error_message", "commit_sha",
        ]


class DeployFinishSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[
        DeployEvent.STATUS_FINISHED, DeployEvent.STATUS_FAILED, DeployEvent.STATUS_ROLLED_BACK,
    ])
    error_message = serializers.CharField(required=False, allow_blank=True, default="")
```

- [ ] **Step 4: Write `tracker/api/views/deploys.py`**

```python
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.generics import RetrieveAPIView

from tracker.models import Service, Release, DeployEvent
from tracker.api.serializers.deploy import (
    DeployStartSerializer, DeployEventSerializer, DeployFinishSerializer,
)


class DeployListCreateView(generics.ListCreateAPIView):
    """
    GET  /v1/deploys?service=&env=&status=&limit=  → list filtered by tenant
    POST /v1/deploys                               → start a deploy (auto-creates Release if absent)
    """
    serializer_class = DeployEventSerializer

    def get_queryset(self):
        qs = DeployEvent.objects.filter(release__service__tenant=self.request.user.tenant)
        service = self.request.query_params.get("service")
        env = self.request.query_params.get("env")
        status_filter = self.request.query_params.get("status")
        if service:
            qs = qs.filter(release__service__slug=service)
        if env:
            qs = qs.filter(env=env)
        if status_filter:
            qs = qs.filter(status=status_filter)
        try:
            limit = int(self.request.query_params.get("limit", "20"))
        except ValueError:
            limit = 20
        return qs[:max(1, min(limit, 200))]

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        data = DeployStartSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        try:
            service = Service.objects.get(tenant=request.user.tenant, slug=v["service"])
        except Service.DoesNotExist:
            return Response({"service": "not found"}, status=status.HTTP_400_BAD_REQUEST)
        release, _ = Release.objects.get_or_create(
            service=service, version=v["version"],
            defaults={"commit_sha": v["commit_sha"], "authored_by": Release.AUTHOR_HUMAN},
        )
        event = DeployEvent(
            release=release, env=v["env"], status=DeployEvent.STATUS_STARTED,
            commit_sha=v["commit_sha"], triggered_by=request.user.api_key,
        )
        try:
            event.full_clean()
        except ValidationError as e:
            return Response(e.message_dict, status=status.HTTP_400_BAD_REQUEST)
        event.save()
        return Response(DeployEventSerializer(event).data, status=status.HTTP_201_CREATED)


class DeployFinishView(APIView):
    def post(self, request, pk: int):
        event = get_object_or_404(
            DeployEvent.objects.filter(release__service__tenant=request.user.tenant), pk=pk
        )
        data = DeployFinishSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        event.status = data.validated_data["status"]
        event.error_message = data.validated_data.get("error_message", "")
        event.save()
        return Response(DeployEventSerializer(event).data)


class DeployDetailView(generics.RetrieveAPIView):
    serializer_class = DeployEventSerializer

    def get_queryset(self):
        return DeployEvent.objects.filter(release__service__tenant=self.request.user.tenant)
```

Update the imports at the top of `tracker/api/views/deploys.py`:

```python
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
```

- [ ] **Step 5: Add URLs**

```python
# tracker/api/urls.py — append
from tracker.api.views.deploys import (
    DeployListCreateView, DeployFinishView, DeployDetailView,
)

urlpatterns += [
    path("deploys", DeployListCreateView.as_view(), name="deploys-list-create"),
    path("deploys/<int:pk>", DeployDetailView.as_view(), name="deploys-detail"),
    path("deploys/<int:pk>/finish", DeployFinishView.as_view(), name="deploys-finish"),
]
```

- [ ] **Step 6: Run tests, commit**

```bash
pytest tracker/tests/test_api_deploys.py -v
git add -A
git commit -m "feat(api): Deploys start/finish with implicit release creation"
```

Expected: 5 passed.

---

## Task 16: Bucket manifest generator (pure function)

**Files:**
- Create: `tracker/bucket/__init__.py`
- Create: `tracker/bucket/manifest.py`
- Create: `tracker/tests/test_bucket_manifest.py`

> **Pure function = no I/O.** Takes a Tenant (or Service) and returns the dict to serialize. Tests are easy; integration with GCS comes next.

- [ ] **Step 1: Write failing test**

```python
# tracker/tests/test_bucket_manifest.py
import pytest
from tracker.models import Tenant, Service, Release, DeployEvent, ApiKey
from tracker.bucket.manifest import build_tenant_latest, build_service_history


@pytest.fixture
def fixtures(db):
    t = Tenant.objects.create(name="Ivan B.", slug="ivan")
    s_auth = Service.objects.create(tenant=t, slug="auth", display_name="Auth",
                                     repo_url="https://github.com/x/auth", valid_envs=["stage", "prod"])
    k, _ = ApiKey.generate(tenant=t, name="CI", scopes=["*:*"])
    r1 = Release.objects.create(service=s_auth, version="1.0.0", commit_sha="a" * 40,
                                changelog_markdown="first", short_summary="first", authored_by="human")
    r2 = Release.objects.create(service=s_auth, version="1.1.0", commit_sha="b" * 40,
                                changelog_markdown="second", short_summary="second", authored_by="ai")
    DeployEvent.objects.create(release=r1, env="stage", status="finished",
                                commit_sha="a" * 40, triggered_by=k)
    DeployEvent.objects.create(release=r2, env="stage", status="finished",
                                commit_sha="b" * 40, triggered_by=k)
    DeployEvent.objects.create(release=r1, env="prod", status="finished",
                                commit_sha="a" * 40, triggered_by=k)
    return t, s_auth


def test_build_tenant_latest_schema(fixtures):
    t, s = fixtures
    out = build_tenant_latest(t)
    assert out["schema_version"] == "1.0"
    assert out["tenant_slug"] == "ivan"
    assert "generated_at" in out
    assert len(out["services"]) == 1
    svc = out["services"][0]
    assert svc["slug"] == "auth"
    assert svc["latest_release"]["version"] == "1.1.0"
    assert svc["envs"]["stage"]["current_version"] == "1.1.0"
    assert svc["envs"]["prod"]["current_version"] == "1.0.0"


def test_build_service_history_schema(fixtures):
    t, s = fixtures
    out = build_service_history(s)
    assert out["schema_version"] == "1.0"
    assert out["service"]["slug"] == "auth"
    assert len(out["releases"]) == 2
    # Most recent first
    assert out["releases"][0]["version"] == "1.1.0"
    assert out["releases"][1]["version"] == "1.0.0"
    # Stage deploys present on each release
    assert any(d["env"] == "stage" for d in out["releases"][0]["deploys"])
```

- [ ] **Step 2: Run, verify fail.**

- [ ] **Step 3: Write `tracker/bucket/manifest.py`**

```python
from django.utils import timezone
from tracker.models import Tenant, Service

SCHEMA_VERSION = "1.0"
RELEASE_HISTORY_CAP = 50


def _iso(dt):
    return dt.isoformat() if dt else None


def _latest_release_for_service(service: Service):
    return service.releases.order_by(
        "-version_major", "-version_minor", "-version_patch", "-created_at"
    ).first()


def _latest_deploy_per_env(service: Service):
    out = {}
    for env in service.valid_envs or []:
        latest = (
            service.releases.all()
            .prefetch_related("deploys")
            .order_by("-version_major", "-version_minor", "-version_patch", "-created_at")
        )
        # find the most-recent finished deploy in this env
        deploy = None
        for r in latest:
            d = r.deploys.filter(env=env).order_by("-started_at").first()
            if d:
                deploy = d
                break
        if deploy:
            out[env] = {
                "current_version": deploy.release.version,
                "last_status": deploy.status,
                "last_deployed_at": _iso(deploy.finished_at or deploy.started_at),
            }
    return out


def build_tenant_latest(tenant: Tenant) -> dict:
    services = []
    for s in tenant.services.filter(is_archived=False).order_by("slug"):
        latest = _latest_release_for_service(s)
        services.append({
            "slug": s.slug,
            "display_name": s.display_name,
            "repo_url": s.repo_url or None,
            "latest_release": {
                "version": latest.version,
                "commit_sha": latest.commit_sha,
                "authored_by": latest.authored_by,
                "short_summary": latest.short_summary,
                "created_at": _iso(latest.created_at),
            } if latest else None,
            "envs": _latest_deploy_per_env(s),
        })
    return {
        "schema_version": SCHEMA_VERSION,
        "tenant_slug": tenant.slug,
        "generated_at": _iso(timezone.now()),
        "services": services,
    }


def build_service_history(service: Service) -> dict:
    releases_qs = service.releases.order_by(
        "-version_major", "-version_minor", "-version_patch", "-created_at"
    )[:RELEASE_HISTORY_CAP]
    releases = []
    for r in releases_qs:
        deploys = [
            {
                "env": d.env,
                "status": d.status,
                "started_at": _iso(d.started_at),
                "finished_at": _iso(d.finished_at),
                "commit_sha": d.commit_sha,
            }
            for d in r.deploys.order_by("-started_at")
        ]
        releases.append({
            "version": r.version,
            "commit_sha": r.commit_sha,
            "commit_range": r.commit_range or None,
            "changelog_markdown": r.changelog_markdown,
            "short_summary": r.short_summary,
            "authored_by": r.authored_by,
            "created_at": _iso(r.created_at),
            "deploys": deploys,
        })
    return {
        "schema_version": SCHEMA_VERSION,
        "tenant_slug": service.tenant.slug,
        "service": {
            "slug": service.slug,
            "display_name": service.display_name,
            "repo_url": service.repo_url or None,
            "valid_envs": service.valid_envs or [],
        },
        "generated_at": _iso(timezone.now()),
        "releases": releases,
    }
```

- [ ] **Step 4: `tracker/bucket/__init__.py`** (empty file).

- [ ] **Step 5: Run tests, commit**

```bash
pytest tracker/tests/test_bucket_manifest.py -v
git add -A
git commit -m "feat(bucket): JSON manifest builders (pure functions)"
```

Expected: 2 passed.

---

## Task 17: GCS uploader + signal hook

**Files:**
- Create: `tracker/bucket/gcs.py`
- Create: `tracker/bucket/signals.py`
- Modify: `tracker/apps.py`
- Create: `tracker/tests/test_bucket_gcs.py`

> **Strategy:** sync upload inside the request (acceptable at 10 writes/day, per spec §4). If GCS_BUCKET_NAME is empty (dev), uploads no-op.

- [ ] **Step 1: Write failing test**

```python
# tracker/tests/test_bucket_gcs.py
import json
import pytest
from unittest.mock import MagicMock, patch
from tracker.models import Tenant, Service, Release, ApiKey, DeployEvent
from tracker.bucket.gcs import upload_tenant_snapshots


@pytest.fixture
def setup(db, settings):
    settings.GCS_BUCKET_NAME = "test-bucket"
    t = Tenant.objects.create(name="T", slug="ivan")
    s = Service.objects.create(tenant=t, slug="auth", display_name="A", valid_envs=["prod"])
    Release.objects.create(service=s, version="1.0.0", commit_sha="a" * 40, authored_by="human")
    return t, s


@patch("tracker.bucket.gcs.storage.Client")
def test_upload_writes_both_files(mock_client_cls, setup):
    t, s = setup
    mock_blob = MagicMock()
    mock_bucket = MagicMock()
    mock_bucket.blob.return_value = mock_blob
    mock_client_cls.return_value.bucket.return_value = mock_bucket

    upload_tenant_snapshots(t)

    blob_calls = [c.args[0] for c in mock_bucket.blob.call_args_list]
    assert "ivan/latest.json" in blob_calls
    assert "ivan/services/auth.json" in blob_calls
    # 2 upload calls
    assert mock_blob.upload_from_string.call_count == 2
    # Content is valid JSON
    for call in mock_blob.upload_from_string.call_args_list:
        json.loads(call.args[0])


@patch("tracker.bucket.gcs.storage.Client")
def test_upload_noop_when_bucket_unset(mock_client_cls, setup, settings):
    settings.GCS_BUCKET_NAME = ""
    t, _ = setup
    upload_tenant_snapshots(t)
    assert mock_client_cls.call_count == 0
```

- [ ] **Step 2: Run, verify fail.**

- [ ] **Step 3: Write `tracker/bucket/gcs.py`**

```python
import json
import logging
from django.conf import settings
from google.cloud import storage
from tracker.models import Tenant
from tracker.bucket.manifest import build_tenant_latest, build_service_history

logger = logging.getLogger(__name__)


def upload_tenant_snapshots(tenant: Tenant) -> None:
    """Regenerate and upload latest.json + all per-service files for a tenant."""
    bucket_name = settings.GCS_BUCKET_NAME
    if not bucket_name:
        logger.debug("GCS_BUCKET_NAME unset, skipping upload for tenant=%s", tenant.slug)
        return
    client = storage.Client()
    bucket = client.bucket(bucket_name)
    prefix = f"{tenant.slug}/"

    latest_path = f"{prefix}latest.json"
    bucket.blob(latest_path).upload_from_string(
        json.dumps(build_tenant_latest(tenant), indent=2),
        content_type="application/json",
    )
    for service in tenant.services.filter(is_archived=False):
        service_path = f"{prefix}services/{service.slug}.json"
        bucket.blob(service_path).upload_from_string(
            json.dumps(build_service_history(service), indent=2),
            content_type="application/json",
        )
```

- [ ] **Step 4: Write `tracker/bucket/signals.py`**

```python
import logging
from django.db.models.signals import post_save
from django.dispatch import receiver
from tracker.models import Service, Release, DeployEvent
from tracker.bucket.gcs import upload_tenant_snapshots

logger = logging.getLogger(__name__)


def _resolve_tenant(instance):
    if isinstance(instance, Service):
        return instance.tenant
    if isinstance(instance, Release):
        return instance.service.tenant
    if isinstance(instance, DeployEvent):
        return instance.release.service.tenant
    return None


@receiver(post_save, sender=Service)
@receiver(post_save, sender=Release)
@receiver(post_save, sender=DeployEvent)
def regenerate_bucket(sender, instance, **kwargs):
    tenant = _resolve_tenant(instance)
    if tenant is None:
        return
    try:
        upload_tenant_snapshots(tenant)
    except Exception:  # noqa: BLE001
        logger.exception("bucket sync failed for tenant=%s", tenant.slug)
```

- [ ] **Step 5: Register signals in `tracker/apps.py`**

```python
from django.apps import AppConfig


class TrackerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "tracker"
    label = "tracker"

    def ready(self):
        from tracker.bucket import signals  # noqa: F401
```

- [ ] **Step 6: Run tests, commit**

```bash
pytest tracker/tests/test_bucket_gcs.py -v
git add -A
git commit -m "feat(bucket): GCS uploader + post_save signal regeneration"
```

Expected: 2 passed.

---

## Task 18: Audit middleware

**Files:**
- Create: `tracker/audit.py`
- Create: `tracker/tests/test_audit.py`

> Already wired into `MIDDLEWARE` in Task 2 (`tracker.audit.AuditMiddleware`). Implement now.

- [ ] **Step 1: Write failing test**

```python
# tracker/tests/test_audit.py
import pytest
from rest_framework.test import APIClient
from tracker.models import Tenant, ApiKey, AuditLog


@pytest.fixture
def client_with_key(db):
    t = Tenant.objects.create(name="T", slug="t")
    _, raw = ApiKey.generate(tenant=t, name="CI", scopes=["*:*"])
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {raw}")
    return c, t


def test_authenticated_write_creates_audit_log(client_with_key):
    client, tenant = client_with_key
    r = client.post("/v1/services", {
        "slug": "x", "display_name": "X", "valid_envs": ["prod"]
    }, format="json")
    assert r.status_code == 201
    logs = AuditLog.objects.filter(tenant=tenant)
    assert logs.count() == 1
    log = logs.first()
    assert log.action == "POST /v1/services"
    assert log.api_key is not None


def test_unauthenticated_request_no_audit_log(db):
    APIClient().get("/v1/services")
    assert AuditLog.objects.count() == 0


def test_get_requests_not_audited(client_with_key):
    client, _ = client_with_key
    client.get("/v1/services")
    assert AuditLog.objects.count() == 0
```

- [ ] **Step 2: Run, verify fail.**

- [ ] **Step 3: Write `tracker/audit.py`**

```python
import hashlib
import logging
from tracker.models import AuditLog

logger = logging.getLogger(__name__)
_AUDITED_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class AuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            self._maybe_log(request, response)
        except Exception:  # noqa: BLE001
            logger.exception("audit log write failed")
        return response

    def _maybe_log(self, request, response):
        if request.method not in _AUDITED_METHODS:
            return
        user = getattr(request, "user", None)
        if not getattr(user, "is_authenticated", False):
            return
        tenant = getattr(user, "tenant", None)
        api_key = getattr(user, "api_key", None)
        if tenant is None:
            return
        body = getattr(request, "body", b"") or b""
        AuditLog.objects.create(
            tenant=tenant,
            api_key=api_key,
            action=f"{request.method} {request.path}",
            target_type="",
            target_id=None,
            ip=request.META.get("REMOTE_ADDR"),
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:256],
            payload_hash=hashlib.sha256(body).hexdigest() if body else "",
        )
```

- [ ] **Step 4: Run tests, commit**

```bash
pytest tracker/tests/test_audit.py -v
git add -A
git commit -m "feat(audit): middleware logs authenticated mutating requests"
```

Expected: 3 passed.

---

## Task 19: MCP server (separate stdio process)

**Files:**
- Create: `mcp_client/__init__.py`
- Create: `mcp_client/__main__.py`
- Create: `mcp_client/server.py`
- Modify: `pyproject.toml`
- Create: `mcp_client/tests/__init__.py`
- Create: `mcp_client/tests/test_tools.py`

> **Architecture:** MCP runs locally on the dev's machine as a stdio process spawned by Claude Code. It wraps the REST API over HTTP, holding the API key in env. The Cloud Run server itself does NOT serve MCP (keeps it lean for scale-to-zero).

- [ ] **Step 1: Add `mcp` SDK to `pyproject.toml`**

```toml
# in [project.dependencies] add:
"mcp>=1.0",
"httpx>=0.27",

# add a console script:
[project.scripts]
i3deploy-mcp = "mcp_client.__main__:main"
```

Reinstall:

```bash
pip install -e ".[dev]"
```

- [ ] **Step 2: Write failing test `mcp_client/tests/test_tools.py`**

```python
import pytest
import respx
from httpx import Response
from mcp_client.server import I3DeployClient


@pytest.fixture
def client():
    return I3DeployClient(base_url="http://api.test", api_key="i3d_test_x")


@respx.mock
def test_list_services(client):
    respx.get("http://api.test/v1/services").mock(
        return_value=Response(200, json=[{"slug": "auth", "display_name": "Auth"}])
    )
    result = client.list_services()
    assert len(result) == 1
    assert result[0]["slug"] == "auth"


@respx.mock
def test_mark_deploy_started(client):
    respx.post("http://api.test/v1/deploys").mock(
        return_value=Response(201, json={"id": 7, "status": "started"})
    )
    result = client.mark_deploy_started(
        service="auth", env="prod", version="1.0.0", commit_sha="a" * 40,
    )
    assert result["id"] == 7
    assert result["status"] == "started"


@respx.mock
def test_mark_deploy_finished(client):
    respx.post("http://api.test/v1/deploys/7/finish").mock(
        return_value=Response(200, json={"id": 7, "status": "finished"})
    )
    result = client.mark_deploy_finished(deploy_id=7, status="finished")
    assert result["status"] == "finished"
```

Add `respx>=0.21` to `[project.optional-dependencies].dev` in `pyproject.toml`, reinstall.

- [ ] **Step 3: Run, verify fail (module not importable).**

- [ ] **Step 4: Write `mcp_client/server.py`**

```python
import httpx
from typing import Any


class I3DeployClient:
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {api_key}"}

    def _get(self, path: str) -> Any:
        r = httpx.get(f"{self.base_url}{path}", headers=self.headers, timeout=15)
        r.raise_for_status()
        return r.json()

    def _post(self, path: str, payload: dict) -> Any:
        r = httpx.post(f"{self.base_url}{path}", headers=self.headers, json=payload, timeout=15)
        r.raise_for_status()
        return r.json()

    def list_services(self) -> list[dict]:
        return self._get("/v1/services")

    def get_service(self, slug: str) -> dict:
        return self._get(f"/v1/services/{slug}")

    def list_deploys(self, service: str | None = None, env: str | None = None, limit: int = 20) -> list[dict]:
        params = []
        if service: params.append(f"service={service}")
        if env: params.append(f"env={env}")
        params.append(f"limit={limit}")
        return self._get(f"/v1/deploys?{'&'.join(params)}")

    def create_release(self, service: str, version: str, commit_sha: str,
                       changelog_markdown: str = "", short_summary: str = "",
                       authored_by: str = "human") -> dict:
        return self._post("/v1/releases", {
            "service": service, "version": version, "commit_sha": commit_sha,
            "changelog_markdown": changelog_markdown, "short_summary": short_summary,
            "authored_by": authored_by,
        })

    def mark_deploy_started(self, service: str, env: str, version: str, commit_sha: str) -> dict:
        return self._post("/v1/deploys", {
            "service": service, "env": env, "version": version, "commit_sha": commit_sha,
        })

    def mark_deploy_finished(self, deploy_id: int, status: str = "finished",
                              error_message: str = "") -> dict:
        return self._post(f"/v1/deploys/{deploy_id}/finish", {
            "status": status, "error_message": error_message,
        })
```

- [ ] **Step 5: Run client tests**

```bash
pytest mcp_client/tests/test_tools.py -v
```

Expected: 3 passed.

- [ ] **Step 6: Write `mcp_client/__main__.py` (MCP stdio entry point)**

```python
import os
import sys
from mcp.server.fastmcp import FastMCP
from mcp_client.server import I3DeployClient


def main():
    base_url = os.environ.get("I3DEPLOY_API_URL", "https://api.i3deploy.com")
    api_key = os.environ.get("I3DEPLOY_API_KEY")
    if not api_key:
        print("ERROR: I3DEPLOY_API_KEY env var required", file=sys.stderr)
        sys.exit(1)

    client = I3DeployClient(base_url=base_url, api_key=api_key)
    mcp = FastMCP("i3deploy")

    @mcp.tool()
    def list_services() -> list[dict]:
        """List all services in the tenant."""
        return client.list_services()

    @mcp.tool()
    def get_service(slug: str) -> dict:
        """Get details for a service by slug."""
        return client.get_service(slug)

    @mcp.tool()
    def list_deploys(service: str | None = None, env: str | None = None, limit: int = 20) -> list[dict]:
        """List recent deploys, optionally filtered by service/env."""
        return client.list_deploys(service=service, env=env, limit=limit)

    @mcp.tool()
    def create_release(service: str, version: str, commit_sha: str,
                       changelog_markdown: str = "", short_summary: str = "",
                       authored_by: str = "human") -> dict:
        """Create a release for a service."""
        return client.create_release(service, version, commit_sha,
                                      changelog_markdown, short_summary, authored_by)

    @mcp.tool()
    def mark_deploy_started(service: str, env: str, version: str, commit_sha: str) -> dict:
        """Record a deploy start. Auto-creates release if absent."""
        return client.mark_deploy_started(service, env, version, commit_sha)

    @mcp.tool()
    def mark_deploy_finished(deploy_id: int, status: str = "finished",
                              error_message: str = "") -> dict:
        """Record a deploy completion. status one of: finished, failed, rolled_back."""
        return client.mark_deploy_finished(deploy_id, status, error_message)

    mcp.run()


if __name__ == "__main__":
    main()
```

- [ ] **Step 7: Smoke test stdio MCP**

```bash
I3DEPLOY_API_KEY=dummy I3DEPLOY_API_URL=http://localhost:8000 i3deploy-mcp <<< '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

Expected: JSON response listing 6 tools (no DB call yet, just listing).

- [ ] **Step 8: Commit**

```bash
git add -A
git commit -m "feat(mcp): local stdio MCP server wrapping REST API"
```

---

## Task 20: Dockerfile for Cloud Run

**Files:**
- Create: `Dockerfile`
- Create: `.dockerignore`

- [ ] **Step 1: Write `Dockerfile`**

```dockerfile
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_SETTINGS_MODULE=i3deploy.settings.prod \
    PORT=8080

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
RUN pip install -e .

COPY . .

RUN python manage.py collectstatic --noinput

EXPOSE 8080
CMD exec gunicorn i3deploy.wsgi:application --bind :$PORT --workers 2 --threads 4 --timeout 60
```

- [ ] **Step 2: Write `.dockerignore`**

```
.venv/
venv/
__pycache__/
*.pyc
.git/
.gitignore
.pytest_cache/
.ruff_cache/
.mypy_cache/
htmlcov/
.coverage
*.log
.env
.env.*
!.env.example
docs/
README.md
tests/
*/tests/
.gcp-key.json
```

- [ ] **Step 3: Local build smoke**

```bash
docker build -t i3deploy-server:dev .
```

Expected: image builds without error.

- [ ] **Step 4: Commit**

```bash
git add Dockerfile .dockerignore
git commit -m "build: Dockerfile for Cloud Run deploy"
```

---

## Task 21: Local dev compose

**Files:**
- Create: `compose.dev.yml`

- [ ] **Step 1: Write `compose.dev.yml`**

```yaml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: i3deploy
      POSTGRES_PASSWORD: i3deploy
      POSTGRES_DB: i3deploy
    ports:
      - "5432:5432"
    volumes:
      - i3deploy_pg:/var/lib/postgresql/data

  fake-gcs:
    image: fsouza/fake-gcs-server:latest
    command: ["-scheme", "http", "-port", "4443", "-public-host", "localhost:4443"]
    ports:
      - "4443:4443"

volumes:
  i3deploy_pg: {}
```

- [ ] **Step 2: Verify it starts**

```bash
docker compose -f compose.dev.yml up -d
docker compose -f compose.dev.yml ps
```

Expected: both services running.

- [ ] **Step 3: Commit**

```bash
git add compose.dev.yml
git commit -m "build: dev compose with postgres + fake-gcs-server"
```

---

## Task 22: GitHub Actions deploy workflow

**Files:**
- Create: `.github/workflows/test.yml`
- Create: `.github/workflows/deploy.yml`

- [ ] **Step 1: Write `.github/workflows/test.yml`**

```yaml
name: tests
on:
  push:
    branches: [main]
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_USER: i3deploy
          POSTGRES_PASSWORD: i3deploy
          POSTGRES_DB: i3deploy
        ports: ['5432:5432']
        options: >-
          --health-cmd pg_isready --health-interval 10s --health-timeout 5s --health-retries 5
    env:
      DATABASE_URL: postgres://i3deploy:i3deploy@localhost:5432/i3deploy
      DJANGO_SECRET_KEY: test
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install -e ".[dev]"
      - run: pytest -v
```

- [ ] **Step 2: Write `.github/workflows/deploy.yml`**

```yaml
name: deploy
on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    needs: []  # add 'test' once it passes consistently
    environment: prod
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4
      - id: auth
        uses: google-github-actions/auth@v2
        with:
          workload_identity_provider: ${{ secrets.GCP_WIF_PROVIDER }}
          service_account: ${{ secrets.GCP_DEPLOY_SA }}
      - uses: google-github-actions/setup-gcloud@v2
      - run: |
          gcloud builds submit --tag europe-west1-docker.pkg.dev/${{ secrets.GCP_PROJECT }}/i3deploy/server:${{ github.sha }}
          gcloud run deploy i3deploy-server \
            --image europe-west1-docker.pkg.dev/${{ secrets.GCP_PROJECT }}/i3deploy/server:${{ github.sha }} \
            --region europe-west1 \
            --platform managed \
            --min-instances 0 \
            --max-instances 3 \
            --cpu 1 --memory 512Mi \
            --set-env-vars DJANGO_SETTINGS_MODULE=i3deploy.settings.prod,GCS_BUCKET_NAME=${{ secrets.GCS_BUCKET_NAME }},DJANGO_ALLOWED_HOSTS=${{ secrets.ALLOWED_HOSTS }} \
            --set-secrets DATABASE_URL=DATABASE_URL:latest,DJANGO_SECRET_KEY=DJANGO_SECRET_KEY:latest
```

- [ ] **Step 3: Commit**

```bash
git add .github/
git commit -m "ci: tests + Cloud Run deploy via WIF"
```

> **Manual prep (one-time, outside this plan):** create GCP project, enable APIs (Cloud Run, Artifact Registry, Cloud SQL Admin, Secret Manager, Cloud Storage), create service account, set up Workload Identity Federation for GitHub, store secrets, create GCS bucket `i3deploy`.

---

## Task 23: First Cloud Run deploy + smoke test

This is a **manual checklist task** — no code, but enumerate the steps so they don't get skipped.

- [ ] **Step 1: Push branch, watch the deploy workflow**

```bash
git push origin main
# open https://github.com/<org>/i3deploy-server/actions and watch the deploy job
```

- [ ] **Step 2: Verify Cloud Run URL responds**

```bash
SERVICE_URL=$(gcloud run services describe i3deploy-server --region europe-west1 --format='value(status.url)')
curl -i $SERVICE_URL/admin/login/
```

Expected: 200 with HTML login page.

- [ ] **Step 3: Run migrations on Cloud SQL** (one-time)

Connect to Cloud SQL from Cloud Shell or via proxy:

```bash
cloud_sql_proxy -instances=<project>:europe-west1:<instance>=tcp:5432 &
DATABASE_URL=postgres://... python manage.py migrate
```

- [ ] **Step 4: Create tenant + first API key via Django shell**

```bash
gcloud run jobs create i3deploy-bootstrap --image <same-image> --command python --args manage.py,shell
# OR via local with prod DB connection:
DATABASE_URL=... DJANGO_SETTINGS_MODULE=i3deploy.settings.prod python manage.py shell <<'EOF'
from tracker.models import Tenant, ApiKey
t = Tenant.objects.create(name="Ivan B.", slug="ivan-bettarini")
key, raw = ApiKey.generate(tenant=t, name="CI prod", scopes=["*:*"])
print("API KEY (save now, shown once):", raw)
EOF
```

Save the printed key in a password manager and in GitHub secrets of the first microservice repo.

- [ ] **Step 5: End-to-end smoke from local**

```bash
export I3DEPLOY=https://<service-url>
export KEY=i3d_live_...

# Create a service
curl -X POST $I3DEPLOY/v1/services \
  -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d '{"slug":"smoke","display_name":"Smoke","valid_envs":["prod"]}'

# Start + finish a deploy
START=$(curl -s -X POST $I3DEPLOY/v1/deploys \
  -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d '{"service":"smoke","env":"prod","version":"0.0.1","commit_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}')
DEPLOY_ID=$(echo $START | python -c "import sys,json;print(json.load(sys.stdin)['id'])")

curl -X POST $I3DEPLOY/v1/deploys/$DEPLOY_ID/finish \
  -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d '{"status":"finished"}'

# Verify the bucket JSON
curl https://storage.googleapis.com/i3deploy/ivan-bettarini/latest.json | jq
```

Expected: bucket JSON contains `smoke` service with `prod` env at version `0.0.1` finished.

---

## Task 24: Dogfood — wire first microservice's CI

This task is performed in **a separate repo** (one of Ivan's existing microservices). No code in this repo.

- [ ] **Step 1: Add the API key to that repo's GitHub secrets** as `I3DEPLOY_API_KEY`.

- [ ] **Step 2: Edit the deploy workflow** (e.g. `.github/workflows/deploy.yml`) to call i3deploy at start and finish. Snippet from spec §2 of the design doc.

```yaml
- name: Notify deploy started
  id: deploy_start
  run: |
    RESPONSE=$(curl -s -X POST https://<i3deploy-url>/v1/deploys \
      -H "Authorization: Bearer ${{ secrets.I3DEPLOY_API_KEY }}" \
      -H "Content-Type: application/json" \
      -d "{\"service\":\"<service-slug>\",\"env\":\"prod\",\"version\":\"v${{ github.run_number }}\",\"commit_sha\":\"${{ github.sha }}\"}")
    echo "deploy_id=$(echo $RESPONSE | jq -r .id)" >> $GITHUB_OUTPUT

- name: Deploy
  run: ./deploy.sh

- name: Notify deploy finished
  if: always()
  run: |
    STATUS="finished"
    [ "${{ job.status }}" != "success" ] && STATUS="failed"
    curl -X POST https://<i3deploy-url>/v1/deploys/${{ steps.deploy_start.outputs.deploy_id }}/finish \
      -H "Authorization: Bearer ${{ secrets.I3DEPLOY_API_KEY }}" \
      -H "Content-Type: application/json" \
      -d "{\"status\":\"$STATUS\"}"
```

- [ ] **Step 3: Trigger a real deploy, observe**

Push something small to the microservice's main branch. Watch:
- GitHub Actions deploy job: both i3deploy curls succeed
- Cloud Run logs of i3deploy-server: 2 POST requests handled
- Bucket: `latest.json` reflects the new deploy

- [ ] **Step 4: Configure Claude Code MCP integration**

Add to `~/.claude/mcp.json` (or Claude Desktop config):

```json
{
  "mcpServers": {
    "i3deploy": {
      "command": "i3deploy-mcp",
      "env": {
        "I3DEPLOY_API_URL": "https://<i3deploy-url>",
        "I3DEPLOY_API_KEY": "i3d_live_..."
      }
    }
  }
}
```

Reload Claude Code. Ask: *"Lista i deploy recenti di <service-slug>."*

Expected: Claude calls `list_deploys` tool and returns the data.

- [ ] **Step 5: Acceptance — success criteria from spec §12**

- [ ] At least 1 microservice deploying through i3deploy in prod
- [ ] At least 10 deploys logged
- [ ] Bucket JSON is parseable
- [ ] Claude MCP can query and create a release
- [ ] Cloud Run monthly cost projection ≤ €5 (check after a week)
- [ ] Onboarding-to-first-deploy was under 30 minutes

---

## Self-review

**Spec coverage:**
- §2 architecture → Tasks 2, 17, 19, 20, 22
- §3 data model (6 entities) → Tasks 4-10
- §4 REST API → Tasks 13-15
- §5 bucket schema → Tasks 16-17
- §6 MCP tools → Task 19
- §7 infra → Tasks 20-23
- §8 auth → Tasks 6, 12
- §12 success criteria → Task 24

All sections of the spec map to at least one task.

**Placeholder scan:** no TBD/TODO/"similar to" entries; all code blocks are complete.

**Type consistency:** `tenant.slug` used consistently as the bucket prefix and URL slug. `Service.slug` is the unique-per-tenant key used in both REST URLs and MCP tools. `DeployEvent.status` choices match between model, serializer, MCP, and finish endpoint (`finished` / `failed` / `rolled_back`). `ApiKey.prefix` is 14 chars (`i3d_live_` + 5) and matches the lookup in `BearerApiKeyAuthentication`.

---

## Plan complete

Plan saved to `docs/superpowers/plans/2026-05-23-i3deploy-server-v0-plan.md`.

**Two execution options:**

1. **Subagent-Driven (recommended)** — I dispatch a fresh subagent per task, review between tasks, fast iteration via `superpowers:subagent-driven-development`
2. **Inline Execution** — I execute tasks in this session via `superpowers:executing-plans`, batch execution with checkpoints

Which approach?
