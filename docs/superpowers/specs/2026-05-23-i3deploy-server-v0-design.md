# i3deploy — Server v0 Design

**Status:** draft for review
**Date:** 2026-05-23
**Author:** brainstorm Ivan Bettarini + Claude
**Scope:** v0 — single-tenant, dogfood by Ivan as first customer

> This spec describes a **new private repo** (`i3deploy-server`) to be created. The doc lives here in `django-i3version/docs/` because the brainstorm happened in this repo; will be copied to the new repo at creation time. `django-i3version` (this package) is referenced as one of the future open-source **clients**, not as the host of the new code.

---

## 1. Context & goal

Build a deploy/release tracker that:

- Records when a deploy starts/finishes/fails for any microservice
- Supports multiple repos / microservices per tenant
- Exposes the canonical state via a JSON manifest in a public bucket (so consumers never wake the server)
- Provides an MCP interface so AI agents can read deploy state and create releases

**Why a separate service** (not a Django app inside the microservices being tracked): a tracker living inside the same repo it's tracking is unavailable during the very deploys it should be recording (migration in flight, restart, etc.). The tracker must be a stand-alone service with its own lifecycle.

**Strategic frame:** open-core. The server is **closed and paid**. Multiple open-source **client packages** consume the bucket JSON. The bucket JSON schema is the public stable contract.

---

## 2. Architecture

```
┌───────────────────────────────────────────────────────────────────┐
│  Customer side                                                    │
│  ┌──────────────┐   ┌───────────────┐   ┌───────────────────────┐ │
│  │ CI/CD        │   │ Claude Code   │   │ Customer apps         │ │
│  │ pipelines    │   │ (dev local)   │   │ (read changelog)      │ │
│  └──────┬───────┘   └───────┬───────┘   └───────────┬───────────┘ │
└─────────┼───────────────────┼───────────────────────┼─────────────┘
          │ HTTPS API         │ MCP tools             │ HTTPS GET
          │ Bearer key        │ Bearer key            │ public/signed
          ▼                   ▼                       │
┌──────────────────────────────────────────┐          │
│  i3deploy-server (CLOSED, PAID)          │          │
│                                          │          │
│  Cloud Run scale-to-zero (GCP)           │          │
│  Django + DRF + django-mcp               │          │
│                                          │          │
│  - REST API (auth: Bearer ApiKey)        │          │
│  - MCP server (auth: Bearer ApiKey)      │          │
│  - Bucket sync on every write            │          │
│  - Django admin (operator UI v0)         │          │
└────┬──────────────────────────┬──────────┘          │
     │                          │ writes              │
     ▼                          ▼                     │
┌──────────────────┐   ┌──────────────────────────────┴────────┐
│ Postgres         │   │ GCS bucket  gs://i3deploy/<tenant>/   │
│ (shared          │   │  - latest.json (global manifest)      │
│  instance,       │   │  - services/<slug>.json (per service) │
│  separate DB)    │   └───────────────────────────────────────┘
└──────────────────┘
```

**Reads** (clients, customer apps, third parties, dashboards) → **bucket only**, never hit the server. Scale-to-zero stays intact.

**Writes** (CI pipelines, Claude MCP) → server → DB → regenerate bucket JSON.

---

## 3. Data model

Django models, label `i3deploy`. All inherit a `CreatedUpdatedModel` with `created_at`/`updated_at` + `simple_history` history.

### Tenant
- `id`, `name`, `slug` (used in bucket prefix and URLs)
- `plan` (`free|solo|team|enterprise`) — placeholder for v1
- v0: a single row with slug `ivan-bettarini`

### ApiKey
- `tenant` FK
- `name` (human label, e.g. `"CI prod"`, `"Claude MCP"`)
- `prefix` (10 chars, visible, e.g. `i3d_live_a1b2c3d4e5`)
- `hash` (full key hashed with Argon2 or sha256+secret; only displayed once at creation)
- `scopes` (text array, e.g. `["service:*:write", "release:create", "deploy:write"]`)
- `expires_at` (nullable), `last_used_at`, `revoked_at`

### Service
- `tenant` FK
- `slug` (unique per tenant, e.g. `"auth-service"`)
- `display_name`
- `repo_url` (nullable)
- `valid_envs` (text array, e.g. `["stage", "prod"]`; validated at deploy creation)
- `is_archived` (bool, default false)
- Unique: `(tenant, slug)`

### Release
- `service` FK
- `version` (semver string, e.g. `"1.3.0"`)
- `version_major`, `version_minor`, `version_patch` (int, for ordering)
- `commit_sha` (40 chars)
- `commit_range` (nullable, e.g. `"v1.2.5..v1.3.0"`)
- `changelog_markdown` (text)
- `short_summary` (text, 256 chars)
- `authored_by` (`"human"|"ai"`)
- Unique: `(service, version)`

### DeployEvent
- `release` FK
- `env` (string; validated against `service.valid_envs`)
- `status` (`"started"|"finished"|"failed"|"rolled_back"`)
- `started_at`, `finished_at` (nullable until status moves out of started)
- `error_message` (nullable)
- `commit_sha` (actual SHA deployed, can differ from release.commit_sha for hotfixes)
- `triggered_by` FK → ApiKey (which key initiated)

### AuditLog
- `tenant` FK
- `api_key` FK (nullable for admin actions)
- `action` (string, e.g. `"deploy.start"`, `"release.create"`)
- `target_type`, `target_id`
- `ip`, `user_agent`
- `payload_hash` (sha256 of request body, for tamper-evidence without storing PII)
- `created_at`

---

## 4. REST API surface (v0)

Base URL: `https://api.i3deploy.com/v1` (dev: `http://localhost:8000/v1`)
Auth: `Authorization: Bearer i3d_live_<key>`

### Services
- `POST /services` — create/update. Body: `{slug, display_name, repo_url?, valid_envs}`
- `GET /services` — list
- `GET /services/{slug}` — detail with embedded latest releases & deploys

### Releases
- `POST /releases` — manual create. Body: `{service, version, commit_sha, commit_range?, changelog_markdown, short_summary, authored_by?}`
- `GET /releases/{id}`

### Deploys
- `POST /deploys` — start. Body: `{service, env, version, commit_sha}`. **Side effect:** auto-creates Release if `(service, version)` doesn't exist (with empty changelog). Returns `{id, status: "started", ...}`.
- `POST /deploys/{id}/finish` — finalize. Body: `{status: "finished"|"failed", error_message?}`. Sets `finished_at`.
- `GET /deploys/{id}`

### Bucket sync trigger
- Every successful write to a Service / Release / DeployEvent triggers an async regeneration of `latest.json` + the affected `services/<slug>.json`.
- v0: synchronous within the request (acceptable at 10 writes/day).
- v1: Celery + `django-i3tasks`-based async job for resilience.

---

## 5. Bucket JSON schema (the public contract)

This is the **most important section**: it's the public API. Breaking changes require `schema_version` bump and parallel publishing during transition.

### `gs://i3deploy/<tenant-slug>/latest.json`

```json
{
  "schema_version": "1.0",
  "tenant_slug": "ivan-bettarini",
  "generated_at": "2026-05-23T10:00:00Z",
  "services": [
    {
      "slug": "auth-service",
      "display_name": "Auth Service",
      "repo_url": "https://github.com/i3idea/auth-service",
      "latest_release": {
        "version": "1.3.0",
        "commit_sha": "abc123def...",
        "authored_by": "ai",
        "short_summary": "Added OAuth2 PKCE flow",
        "created_at": "2026-05-23T08:00:00Z"
      },
      "envs": {
        "stage": {
          "current_version": "1.3.0",
          "last_status": "finished",
          "last_deployed_at": "2026-05-23T08:30:00Z"
        },
        "prod": {
          "current_version": "1.2.5",
          "last_status": "finished",
          "last_deployed_at": "2026-05-22T16:00:00Z"
        }
      }
    }
  ]
}
```

### `gs://i3deploy/<tenant-slug>/services/<service-slug>.json`

Full history (capped at N most-recent releases, e.g. last 50):

```json
{
  "schema_version": "1.0",
  "tenant_slug": "ivan-bettarini",
  "service": {
    "slug": "auth-service",
    "display_name": "Auth Service",
    "repo_url": "https://github.com/i3idea/auth-service",
    "valid_envs": ["stage", "prod"]
  },
  "generated_at": "2026-05-23T10:00:00Z",
  "releases": [
    {
      "version": "1.3.0",
      "commit_sha": "abc123...",
      "commit_range": "v1.2.5..v1.3.0",
      "changelog_markdown": "...full markdown...",
      "short_summary": "Added OAuth2 PKCE flow",
      "authored_by": "ai",
      "created_at": "2026-05-23T08:00:00Z",
      "deploys": [
        {
          "env": "stage",
          "status": "finished",
          "started_at": "2026-05-23T08:20:00Z",
          "finished_at": "2026-05-23T08:30:00Z",
          "commit_sha": "abc123..."
        }
      ]
    }
  ]
}
```

**Versioning rule:** `schema_version` follows semver. Additive fields → minor bump, breaking → major bump. Clients pin to a major.

**Access:** v0 → public read (no auth). v1 → opt-in signed URLs per tenant for private deploys.

---

## 6. MCP server (v0)

Same HTTP service exposes both REST and MCP. Auth via Bearer ApiKey.

**Read tools (no auth required at v0 since bucket is public — they just fetch and parse):**
- `list_services()` — list all tenant services with current state
- `get_service(slug)` — detail incl. last releases & deploys
- `list_deploys(service?, env?, status?, limit?)` — filter recent deploys

**Write tools (require Bearer ApiKey with appropriate scope):**
- `create_release(service, version, commit_sha, changelog_markdown, short_summary, authored_by="human")` — manual release authoring
- `mark_deploy_started(service, env, version, commit_sha)` — wraps `POST /deploys`
- `mark_deploy_finished(deploy_id, status="finished", error_message?)` — wraps `POST /deploys/{id}/finish`

**Deferred to v1:**
- `ai_author_release(service, commit_range)` — the paid AI feature
- `trigger_ci_deploy(service, env, version)` — GitHub Actions / GitLab integration
- `compare_releases(service, version_a, version_b)` — diff/summary

---

## 7. Infrastructure

- **Compute:** Cloud Run, region `europe-west1`, min-instances `0`, max-instances `3`, cpu-throttling on
- **Database:** Postgres on existing always-on instance, separate DB `i3deploy`. Connection via Cloud SQL proxy or direct VPC.
- **Bucket:** GCS `gs://i3deploy` in `europe-west1`, public read on `<tenant-slug>/` prefix at v0, signed URLs in v1
- **Secrets:** Google Secret Manager (DB url, GCS service account)
- **CI/CD for this service:** GitHub Actions → `gcloud run deploy`. This service **does not track itself** (chicken-and-egg). Self-deploys are infra, not product events.
- **Logging:** stdout → Cloud Logging
- **Observability:** start with structured logs only. Sentry in v1.

**Cost target v0:** under €5/month total (Postgres reuse free, Cloud Run scale-to-zero ~€0–2, GCS storage trivial).

---

## 8. Authentication & permissions

- API keys: prefix `i3d_live_` (prod) / `i3d_test_` (sandbox in v1)
- Generated server-side, shown once at creation, hashed in DB
- Scopes: text array, e.g. `service:auth-service:write`, `service:*:write`, `release:create`, `deploy:write`. v0: wildcard `*:*` only.
- v1 introduces granular scope enforcement (becomes important for selling to teams: "this key can only deploy to stage")

Hard rule: **never log the full key.** Audit log stores `api_key_id` (FK), not the secret.

---

## 9. Out of scope (explicit non-goals, v0)

- AI release authoring (defer to v1; this is the paid wedge)
- Webhook outbound notifications
- Customer signup / billing
- Multi-tenant beyond Ivan (the model supports it, but no UI/flow)
- GitHub App
- Custom dashboard frontend (Django admin sufficient)
- DORA metrics (lead time, MTTR, change failure rate)
- Approval workflows
- Slack integration
- Rollback automation
- Realtime event stream / WebSocket
- Health metrics post-deploy
- Multiple bucket providers (S3, R2)

---

## 10. Relationship to `django-i3version`

`django-i3version` (this repo) is **not modified by this v0**. It continues to live independently as a per-user notification system inside host Django projects.

In a later phase, `django-i3version` will become **one of the open-source clients**: a Django app that polls `gs://i3deploy/<tenant>/latest.json` and, on production-finished deploys, creates a local `Version` row (which triggers the existing per-user fan-out). This is **strictly future work**, not in v0.

---

## 11. Open questions / decisions deferred

1. **Bucket regeneration timing:** sync in request (v0) vs async via task queue (v1)? — agreed sync at v0 given 10 writes/day.
2. **Public read vs signed URLs:** v0 public, v1 signed opt-in. Confirmed.
3. **Release history cap in per-service JSON:** 50 releases reasonable? Configurable per tenant later.
4. **MCP server hosting model:** same Cloud Run service serving both REST and MCP, or split? v0 → single service.
5. **Naming of the package/repo:** `i3deploy-server` proposed. Open to bikeshed.
6. **Domain:** `i3deploy.com` placeholder. Real domain TBD.
7. **AI authoring (v1) Claude API cost ownership:** customer-provided key vs Ivan's key with markup? Decide at v1.

---

## 12. Success criteria for v0

- Ivan deploys at least 1 microservice through this system in production
- CI/CD reports `started` + `finished` for that service over at least 10 deploys
- Bucket JSON is reachable and machine-parseable
- Claude (via MCP) can query last deploys and manually create a release
- Total monthly cost ≤ €5
- Time-to-first-deploy from clean Cloud Run env: under 30 minutes (init API key → first deploy logged)

---

## 13. Next step after this spec is approved

Invoke `writing-plans` skill to break v0 down into ordered implementation tasks: bootstrap Cloud Run project, models + migrations, REST endpoints, bucket sync, MCP server, Django admin polish, deploy to prod, dogfood on first microservice.
