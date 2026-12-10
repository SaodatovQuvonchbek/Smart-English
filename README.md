# Smart English — IELTS / CEFR platform

Smart English is being built against the supplied technical assignment. The repository now contains a learner-facing PWA prototype and a Django REST backend foundation for an institution-hosted deployment. Target decisions recorded for the build: Uzbekistan Multilevel/CEFR, both recorded and live Speaking mock formats, AI scoring through institution-approved private/local services, school-LAN hosting, and institution-owned course/question content.

## Current capabilities

### Learner-facing prototype
- Responsive student dashboard, learning plan, course catalogue, analytics, vocabulary, mock-practice and live-class screens.
- Uzbek, Russian and English interface selector.
- Demo learner interactions remain available when signed out; authenticated accounts use institution-issued login and server-side roles rather than the demo role switcher.
- Authenticated dashboard, course catalogue and lesson outline, unfinished-lesson learning plan, course gradebook, analytics, timed mock start/resume, autosave, Writing/Speaking submissions, teacher grading, admin learner enrollment/course/question provisioning, live-session attendance and personal vocabulary spaced review call the API. Course grades are scoped to learners, assigned teacher groups or administrators; reports include objective test points/percentage, manually graded Writing/Speaking results and feedback, IELTS band and CEFR where available. Assessment publishing requires approved questions; course publishing requires a published lesson or assessment.
- Django debug mode serves the PWA and API from one origin for local end-to-end testing; production uses the same-origin Caddy route.

### Backend foundation (`backend/`)
- Django 5.2 + DRF API, OpenAPI schema, Django admin, PostgreSQL configuration, Redis/Celery configuration and optional private MinIO object storage.
- Institution-provisioned user accounts; no public registration endpoint.
- Argon2-first password hashing, JWT access/refresh, revoked-device tracking and a two-active-device limit.
- Roles: learner, teacher, admin and super-admin; serializers and API permissions enforce server-side boundaries.
- Data models for tracks/enrolments, groups, courses/modules/lessons/materials, question bank, assessments/attempts/answers, Writing/Speaking submissions, skill profiles/recommendations, live sessions/attendance, notifications, payments, audit logs, translations and content versions.
- Assessment attempt start, 10-second-capable answer-save API, objective scoring, configured IELTS/CEFR cut-score conversion and weakness recommendation rules.
- Teacher rubric grading endpoint; AI scoring/STT hooks are advisory-only and disabled until a school-managed endpoint is configured.
- Local-LAN Compose blueprint with Caddy internal TLS, PostgreSQL, Redis, MinIO, Celery and daily database backups (30-day retention).

## Local development

The static PWA can still be previewed independently:

```bash
python3 -m http.server 4173 --bind 0.0.0.0
```

For the API, from the repository root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cd backend
DJANGO_DEBUG=1 ../.venv/bin/python manage.py migrate
DJANGO_DEBUG=1 ../.venv/bin/python manage.py runserver 0.0.0.0:8000
```

The debug server serves the PWA at `http://localhost:8000/` and proxies its relative API calls on the same origin. API root: `/api/`; health: `/health/`; OpenAPI: `/api/schema/`; Swagger UI: `/api/docs/`. The local SQLite database and runtime files are ignored by Git.

Run checks/tests:

```bash
cd backend
DJANGO_DEBUG=1 ../.venv/bin/python manage.py check
DJANGO_DEBUG=1 ../.venv/bin/python manage.py test core
DJANGO_DEBUG=1 ../.venv/bin/python manage.py spectacular --validate --file openapi.yaml
```

## School-LAN deployment blueprint

1. Use a school-owned Linux host in Uzbekistan; configure internal DNS for `smartenglish.lan` and `media.smartenglish.lan`, and restrict ports 80/443 to the institution LAN.
2. Copy `.env.example` to `.env`, set file permissions to `600`, generate a unique `DJANGO_SECRET_KEY`, database/MinIO credentials, trusted origins, an independent 50+ character `BACKUP_ENCRYPTION_PASSPHRASE`, and bootstrap-superadmin credentials. Do not leave example values. Keep the backup key in a separate, access-controlled secret store; without it encrypted database dumps cannot be restored.
3. Confirm the S3 endpoint is `https://media.smartenglish.lan`, and that internal DNS routes both hostnames to this server.
4. Start with `docker compose up -d --build`. Caddy uses its internal CA; install its root certificate on managed learner devices before use. Do not expose PostgreSQL/Redis/MinIO console to the public internet.
5. After the initial superadmin has been provisioned, remove the bootstrap password from `.env`; retain encrypted, access-controlled backups and test restoration. Dumps are encrypted with OpenSSL AES-256-CBC/PBKDF2; restore by decrypting an approved `*.dump.enc` with the separate backup passphrase into a temporary file, then run `pg_restore` against a protected database. A restore has not yet been validated in this repository.

Example key generation: `python3 -c 'import secrets; print(secrets.token_urlsafe(64))'`.

## Important completion boundary

This is **not yet a production-complete implementation of every item in the technical assignment**. The authenticated dashboard, course lessons and progress, course gradebook, assessment attempts, vocabulary review, live attendance, teacher grading and selected admin workflows are API-backed. The plan is generated from unfinished enrolled lessons and recommendations; a calendar-based weekly scheduler and full lesson/video player are not yet implemented. The signed-out demo remains sample-only and is not authentication. Still required before accepting real students include: resilient offline exam synchronization and recovery testing; comprehensive multimedia question authoring/import, moderation and version restore; official Uzbekistan Multilevel blueprint and verified cut scores; full live video/examiner integration; complete translation, analytics and export coverage; SMS/email/Telegram and payment integrations; an institution-approved AI/STT service with privacy review and evaluation; penetration, load and accessibility tests; verified data residency; and an exercised encrypted-backup restore runbook.
