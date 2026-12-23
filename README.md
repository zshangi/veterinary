# Petora

Petora is a Persian, RTL, mobile-first pet-care platform foundation. Phase 0 provides a Dockerized Next.js frontend, FastAPI backend, PostgreSQL, a public responsive shell, placeholder auth/dashboard routes, and a minimal user foundation.

## Prerequisites

- Docker Desktop with Docker Compose v2
- Node.js 20+ and Python 3.11+ for optional local checks

## Run with Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

Open http://localhost:3000. The backend is available internally to the frontend through `/api/v1`; its docs and health endpoints can be checked with `docker compose exec backend` or from another service on the Compose network.

فرانت‌اند در محیط توسعه با `next dev` اجرا می‌شود و پوشه‌ی `frontend` مستقیماً داخل کانتینر mount شده است؛ بنابراین تغییرات کد و استایل بدون rebuild شدن image به‌صورت خودکار اعمال می‌شوند. فقط بعد از تغییر `package.json` یا `package-lock.json` یک‌بار `up --build` اجرا کنید تا وابستگی‌ها به‌روز شوند.

The backend container applies all pending migrations before starting the API. To apply migrations manually (for example after changing the database connection), run:

```bash
docker compose exec backend alembic upgrade head
```

PostgreSQL data is stored in the named `petora_postgres_data` volume. Normal restarts do not reset it. Do not use volume removal commands unless intentionally deleting local data.

## Architecture

The frontend, backend, and database are separate services. Next.js App Router owns presentation and route-group layouts. FastAPI owns versioned APIs and authorization boundaries. SQLAlchemy 2.x provides typed persistence and Alembic manages explicit migrations. Docker Compose provides repeatable local networking and health checks; the backend connects to the `postgres` service, never to localhost.

See [docs/architecture-decision-record.md](docs/architecture-decision-record.md) and [docs/smoke-test-checklist.md](docs/smoke-test-checklist.md).

## Environment

`.env.example` contains safe local placeholders. Frontend uses `NEXT_PUBLIC_API_BASE_URL`; backend uses `DATABASE_URL`, `APP_ENV`, and `LOG_LEVEL`. No paid or external API is called in Phase 0.

## Authentication (Phase 1)

Customer and veterinarian registration, login, logout, and current-user sessions are available through the FastAPI `/api/v1/auth` routes. Sessions use opaque HttpOnly cookies backed by hashed tokens in PostgreSQL. Veterinarian accounts are active immediately so they can complete onboarding; their professional application starts in `draft` and requires admin review. Admin and pet-shop-manager accounts cannot self-register. Authentication is not stored in localStorage.

To create a local development administrator, run `docker compose exec backend python -m scripts.create_dev_admin`. The command is interactive, never supplies default credentials, and refuses to run unless `APP_ENV=development`. Existing accounts are reported without changing their role, password, or status.

Configure `CORS_ORIGINS` as a comma-separated explicit origin list. The included rate limiter is process-local for development; production deployments with multiple backend instances must move auth throttling to shared Redis or an equivalent centralized store.

## Customer profiles and pets (Phase 2)

Customer-only endpoints require the authenticated customer session:

- `GET /api/v1/customers/me` returns `404` until a profile exists.
- `PUT /api/v1/customers/me` explicitly creates or updates the profile.
- `GET /api/v1/pets` lists the current customer's pets.
- `POST /api/v1/pets` creates a pet owned by the authenticated customer.
- `GET/PATCH/DELETE /api/v1/pets/{pet_id}` manage only that customer's pet.

Ownership is derived from the authenticated session; client-supplied owner IDs are ignored. The migration is additive and can be applied with `docker compose exec backend alembic upgrade head`.

Pet images may be selected from a phone gallery using multipart `POST /api/v1/pets/upload`, or uploaded to `POST /api/v1/pets/{pet_id}/photo` when editing. Images are stored in the persistent `petora_uploads` Docker volume, not as base64 in PostgreSQL. Supported formats are JPG, PNG, and WebP up to 5 MB. `photo_url: ""` is treated as no image.

## Checks

```bash
cd backend && python3 -m pytest
cd frontend && npm ci && npm run lint && npm run typecheck && npm run build
```

The Docker Compose health checks are the integration smoke check. Phase 0 does not implement registration, login, real authorization flows, appointments, chat, triage rules, commerce, or medical advice.

## Assets

Place approved assets under `frontend/public/assets/`: `logo.svg`, `hero-1.webp`, `hero-2.webp`, and service-specific icons. Missing assets currently render clean placeholders.
