# Phase 0 smoke-test checklist

- [ ] `docker compose -f infra/docker-compose.yml up --build` starts all three services.
- [ ] `http://localhost:3000` renders Persian RTL home page.
- [ ] Home carousel supports previous/next controls, indicators, and touch pointer gestures.
- [ ] `GET /api/v1/health` returns application health.
- [ ] `GET /api/v1/health/db` returns database connectivity without credentials.
- [ ] `docker compose ... exec backend alembic upgrade head` succeeds on a clean volume.
- [ ] Dashboard placeholders clearly state they are not authenticated/business features.
- [ ] `docker compose ... down` followed by `up` preserves PostgreSQL volume.
