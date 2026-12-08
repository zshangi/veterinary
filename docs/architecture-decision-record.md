# Architecture decision record

## Context

Petora needs a maintainable Persian web product with public content, role-specific dashboards, protected APIs, and a relational foundation.

## Decisions

- **Next.js App Router + TypeScript:** one frontend project keeps public, auth, and dashboard experiences consistent while route groups provide separate layouts and navigation.
- **FastAPI + Pydantic:** a typed, documented Python API with a natural path to modular services and explicit request validation.
- **PostgreSQL:** durable relational storage for users, pets, appointments, orders, and permissions as those modules are added.
- **SQLAlchemy 2.x + Alembic:** typed database access and reviewable, explicit schema evolution.
- **Docker Compose:** predictable local orchestration of frontend, backend, and PostgreSQL with service networking, health checks, and persistent storage.

## Security boundary

Frontend route separation is a UX concern only. Every protected API will verify identity, role, and resource ownership in backend dependencies/services. Phase 0 defines roles and a user model but intentionally does not claim completed authentication.
